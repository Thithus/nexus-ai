from unittest import TestCase
from unittest.mock import patch
from datetime import datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings

class Workspace(TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.app=create_app(Settings(data=Path(t.name)))
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.addCleanup(self.c.close)
        self.cid=self.c.post("/api/conversations",json={}).json()["id"]

    def chat(self,msg,**extra):
        return self.c.post(f"/api/conversations/{self.cid}/chat",json=dict(message=msg,provider="groq",cloud_consent=True,**extra))

    def test_search(self):
        self.c.post("/api/tasks",json={"title":"Review DNS"})
        self.c.post("/api/memories",json={"label":"Tamil","content":"DNS தமிழ்"})
        self.c.post("/api/tickets",json={"title":"Ticket","evidence":"DNS failed"})
        self.c.post("/api/control/save",json={"name":"DNS check","steps":["battery"]})
        self.c.post("/api/routines",json={"title":"DNS notes","at":"12:30"})
        self.c.post("/api/documents",json={"title":"DNS.txt","content":"Example text"})
        with patch("nexus.providers.complete") as ai:
            r=self.chat("/search dns")
            self.assertIn("Ticket",r.json()["answer"])
            ai.assert_not_called()
        data=self.c.post("/api/workspace/search",json={"query":"dns"}).json()
        self.assertTrue({"Chat","Task","Note","Workflow","Routine","Document","Ticket"}<={r["kind"] for r in data})
        self.assertEqual(self.c.post("/api/workspace/search",json={"query":"தமிழ்"}).json()[0]["kind"],"Note")

    def test_protected(self):
        path="/api/workspace/search"
        self.assertEqual(self.c.post(path,json={"query":"abc"},headers={"x-nexus-token":""}).status_code,403)
        self.assertEqual(self.c.post(path,json={"query":"a"}).status_code,422)
        self.assertEqual(self.c.post(path,json={"query":"%_"}).json(),[])

    def test_handoff(self):
        self.assertIn("no previous",self.chat("Save that as a note").json()["answer"])
        reply=self.chat("/tasks").json()["answer"]
        with patch("nexus.providers.complete") as ai:
            for k in ("note","task","ticket"):
                self.assertEqual(self.chat("Turn that into a "+k).json(),{"capture":k,"text":reply})
            ai.assert_not_called()
        for name in ("tickets","memories","tasks"):
            self.assertFalse(self.c.get("/api/"+name).json())

    def test_recap(self):
        self.chat("/battery")
        self.assertIn("/battery",self.chat("Where did we leave off?").json()["answer"])
        self.cid=self.c.post("/api/conversations",json={}).json()["id"]
        self.assertNotIn("/battery",self.chat("/recap").json()["answer"])

    def test_reminder(self):
        msg="Remind me tomorrow at 6:30 pm to study networking"
        r=self.chat(msg).json()
        self.assertIn("18:30",r["confirm"])
        self.assertEqual(self.c.get("/api/tasks").json(),[])
        self.assertEqual(self.chat(msg,confirm_action=True,due_check="wrong").status_code,409)
        self.assertIn("saved",self.chat(msg,confirm_action=True,due_check=r["due_check"]).text)
        task=self.c.get("/api/tasks").json()[0]
        self.assertEqual(datetime.fromisoformat(task["due"]).astimezone().date(),datetime.now().date()+timedelta(days=1))
        self.assertEqual(task["title"],"study networking")
        for value in ("25:00","13 am","7:70"):
            self.assertIn("Check the time",self.chat("Remind me tomorrow at "+value+" to learn").text)

    def test_voice_patch_present(self):
        self.assertIn('id="voice-install"',self.c.get("/").text)
        self.assertIn("Recognition.install",self.c.get("/assets/voice.js").text)
