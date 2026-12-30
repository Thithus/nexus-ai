import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings

class VoiceAgent(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app=create_app(Settings(data=Path(tmp.name)))
        self.db=app.state.db
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)
        self.path="/api/voice/lookup"

    def query(self,topic,index=0):
        result=self.c.post(self.path,json={"topic":topic,"index":index})
        self.assertEqual(result.status_code,200)
        return result.json()["answer"]

    def test_open_tasks_and_privacy(self):
        self.assertIn("no open tasks",self.query("tasks"))
        for name in ["blue","yellow","red"]:
            self.db.run("INSERT INTO tasks(title,created) VALUES(?,?)",(name,"2026"))
        self.db.run("UPDATE tasks SET done=1 WHERE title='red'")
        self.assertIn("yellow",self.query("brief"))
        self.assertIn("blue",self.query("tasks",1))
        self.assertIn("No more",self.query("tasks",2))
        self.assertNotIn("yellow",str(self.db.rows("SELECT * FROM audit")))
        self.assertEqual(self.db.rows("SELECT * FROM messages"),[])
    @patch("nexus.tools.launch_app")
    @patch("nexus.providers.complete")
    def test_rejects_actions_and_arbitrary_input(self,model,launch):
        for p in [dict(topic="open notepad"),dict(topic="tasks",text="sensitive"),dict(topic="chat"),dict(topic="pc",index=-1),dict(topic="tasks",index=100)]:
            self.assertEqual(self.c.post(self.path,json=p).status_code,422)
        model.assert_not_called()
        launch.assert_not_called()
    def test_session_required(self):
        self.assertEqual(self.c.post(self.path,json={"topic":"pc"},headers={"x-nexus-token":"wrong"}).status_code,403)
    def test_status(self):
        for key in ["battery","network","disk","memory","pc"]:
            self.assertTrue(self.query(key))
