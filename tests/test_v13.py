import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings

class MemoryReview(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        app=create_app(Settings(data=Path(d.name),cloud=True,groq_key="dummy",groq_free_confirmed=True))
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)
        self.c.put("/api/profile",json=dict(name="EXCLUDED",goals="Goal",interests="Networks"))
        self.note=self.c.post("/api/memories",json=dict(label="Practice",content="DNS SAMPLE")).json()["id"]
        self.path="/api/conversations/%s/chat"%self.c.post("/api/conversations",json={}).json()["id"]
        self.q="Explain DNS simply"
        self.key=self.rows()[0]["key"]
        fake=patch("nexus.providers.complete",return_value="ok")
        self.model=fake.start()
        self.addCleanup(fake.stop)

    def rows(self):
        return self.c.post("/api/recall",json=dict(message=self.q)).json()

    def ask(self,**kw):
        return self.c.post(self.path,json=dict(message=self.q,reviewed=[self.key],**kw))

    def test_review_only(self):
        self.assertEqual(self.ask().status_code,200)
        self.assertEqual(self.ask().status_code,200)
        args=self.model.call_args.args
        self.assertIn("SAMPLE",args[2])
        self.assertNotIn("EXCLUDED",args[2])
        self.assertEqual(len(args[3]),1)
        self.c.post(self.path,json=dict(message=self.q))
        self.assertNotIn("SAMPLE",self.model.call_args.args[2])

    def test_cloud(self):
        self.assertEqual(self.ask(provider="groq").status_code,403)
        self.assertEqual(self.ask(provider="groq",cloud_consent=True,cloud_history=True).status_code,400)
        self.model.assert_not_called()
        self.assertEqual(self.ask(provider="groq",cloud_consent=True).status_code,200)
        self.assertNotIn("EXCLUDED",self.model.call_args.args[2])

    def test_changed(self):
        self.c.put("/api/memories/%s"%self.note,json=dict(label="Practice",content="DNS secret"))
        self.assertEqual(self.ask().status_code,409)
        self.model.assert_not_called()

    def test_changed_question(self):
        self.q="What is DNS?"
        self.assertEqual(self.ask().status_code,409)
        self.model.assert_not_called()

    def test_pinned(self):
        self.c.put("/api/pins/%s"%self.note,json=dict(enabled=True))
        self.assertEqual(self.rows()[0]["reason"],"Pinned match")
        self.q="Something unrelated"
        self.assertEqual(self.rows()[0]["reason"],"Pinned")
        self.model.assert_not_called()

    def test_limit(self):
        self.assertEqual(self.c.post(self.path,json=dict(message=self.q,reviewed=[self.key]*4)).status_code,422)
        self.assertEqual(self.ask(include_profile=True).status_code,400)
        self.model.assert_not_called()
