from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.config import Settings
from nexus.app import create_app

class Agent(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        app=create_app(Settings(data=Path(d.name),cloud=True,groq_key="dummy",groq_free_confirmed=True))
        self.db=app.state.db
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)
        self.url="/api/agent/"
        mock=patch("nexus.providers.complete")
        self.model=mock.start()
        self.addCleanup(mock.stop)

    def preview(self,goal,**kw):
        return self.c.post(self.url+"preview",json=dict(goal=goal,**kw))

    def execute(self,plan,confirm=True):
        return self.c.post(self.url+"run",json=dict(key=plan["key"],confirm=confirm))

    def test_morning(self):
        r=self.preview("Start my day, then check my PC").json()
        self.assertEqual([s["kind"] for s in r["steps"]],["day","tasks","pc"])
        self.assertEqual(len(self.execute(r).json()["results"]),3)
        self.model.assert_not_called()

    def test_atomic(self):
        r=self.preview("add task: first then remember that private lesson").json()
        self.assertFalse(self.db.rows("SELECT * FROM tasks"))
        self.assertEqual(self.execute(r,False).status_code,403)
        self.assertEqual(self.execute(r).status_code,200)
        self.assertEqual(self.execute(r).status_code,409)
        self.assertEqual(len(self.db.rows("SELECT * FROM tasks")),1)
        r=self.preview("add task: second then save note: private lesson").json()
        self.assertEqual(self.execute(r).status_code,409)
        self.assertEqual(len(self.db.rows("SELECT * FROM tasks")),1)
        history=self.c.get(self.url+"history")
        self.assertNotIn("private lesson",history.text)
        self.assertEqual(history.json()[0]["outcome"],"Failed")

    def test_cancel(self):
        r=self.preview("add task: first").json()
        self.c.post(self.url+"cancel",json={"key":r["key"],"confirm":False})
        self.assertEqual(self.execute(r).status_code,409)
        self.assertFalse(self.db.rows("SELECT * FROM tasks"))

    def test_timeout(self):
        with patch("nexus.agent.monotonic",side_effect=[1,182]):
            r=self.preview("show tickets").json()
            self.assertEqual(self.execute(r).status_code,409)

    def test_unknown(self):
        self.assertEqual(self.preview("show my tasks then delete everything").status_code,422)
        self.assertEqual(self.c.post(self.url+"preview",headers={"x-nexus-token":"bad"},json={"goal":"show tasks"}).status_code,403)

    def test_study(self):
        self.c.post("/api/documents",json={"title":"lab.txt","content":"DNS sample evidence"})
        self.c.post("/api/memories",json={"label":"DNS","content":"revision"})
        result=self.execute(self.preview("Study DNS").json())
        self.assertIn("sample evidence",result.text)
        self.assertIn("revision",result.text)
        self.assertIn("study",result.text)
        self.assertFalse(self.db.rows("SELECT * FROM tasks"))

    def test_consent(self):
        self.assertEqual(self.preview("Practice SOC",provider="groq").status_code,403)
        self.model.assert_not_called()
        self.model.return_value='{"reads":["tickets"],"search":"SOC","drafts":["Review a case"]}'
        plan=self.preview("Practice SOC",provider="groq",consent=True).json()
        self.assertEqual(self.model.call_args.args[3],[dict(role="user",content="Practice SOC")])
        self.assertEqual(self.execute(plan).status_code,200)
        self.assertEqual(self.model.call_count,1)
        self.assertFalse(self.db.rows("SELECT * FROM tasks"))

    def test_reject_model_writes(self):
        for raw in ['{"reads":["task"]}','{"command":"other"}','{"search":"unrelated"}','not JSON']:
            self.model.return_value=raw
            self.assertEqual(self.preview("study DNS",provider="local").status_code,422)
        self.assertFalse(self.db.rows("SELECT * FROM tasks"))

    def test_rollback_on_failed_read(self):
        r=self.preview("add task: first then check my pc").json()
        with patch("nexus.agent.perform",side_effect=RuntimeError("private")):
            result=self.execute(r)
        self.assertEqual(result.status_code,503)
        self.assertNotIn("private",result.text)
        self.assertFalse(self.db.rows("SELECT * FROM tasks"))
