import tempfile, unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings

class DayTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings=Settings(data=Path(tmp.name))
        self.open()
        self.chaturl="/api/conversations/"+str(self.c.post("/api/conversations",json={}).json()["id"])+"/chat"
        mock=patch("nexus.personal.local_now")
        self.clock=mock.start()
        self.addCleanup(mock.stop)
        self.clock.return_value=datetime(2026,12,27,18,31,tzinfo=timezone.utc)

    def open(self):
        app=create_app(self.settings)
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)

    def day(self):
        return self.c.get("/api/day").json()

    def chat(self,text,confirm=False):
        return self.c.post(self.chaturl,json=dict(message=text,provider="groq",cloud_consent=True,confirm_action=confirm))

    def test_offline(self):
        with patch("nexus.providers.complete") as ai:
            msg="Remind me every day at 18:30 to review DNS"
            self.assertIn("confirm",self.chat(msg).json())
            self.assertFalse(self.day()["routines"])
            self.assertEqual(self.chat(msg,True).json()["provider"],"tool")
            self.assertEqual(self.chat(msg,True).status_code,409)
            for q in ["Plan my day","/today","/routines","What should I do today?"]:
                self.assertIn("review DNS",self.chat(q).text)
            self.assertIn("24-hour",self.chat("Remind me every day at 88:90 to study").text)
            ai.assert_not_called()

    def test_days(self):
        for when in ("weekends","weekdays"):
            self.chat("Remind me "+when+" at 9:00 to read",True)
        sat,mon=self.day()["routines"]
        self.assertTrue(sat["due"])
        self.assertFalse(mon["today"])
        path="/api/routines/"+str(sat["id"])
        body=dict(enabled=True,day=self.day()["day"])
        for _ in range(2):
            self.assertEqual(self.c.patch(path,json=body).status_code,200)
        self.open()
        self.assertEqual(self.day()["routines"][0]["week"],1)
        self.assertFalse(self.day()["routines"][0]["due"])
        self.clock.return_value+=timedelta(days=1)
        self.assertEqual(self.c.patch(path,json=body).status_code,409)
        self.assertTrue(self.day()["routines"][1]["due"])
        self.clock.return_value+=timedelta(days=6)
        self.assertEqual(self.day()["routines"][0]["week"],0)
        self.assertTrue(self.day()["routines"][0]["due"])
        self.c.delete(path)
        self.assertEqual(len(self.day()["routines"]),1)

    def test_recall(self):
        ids=[]
        for i in range(6):
            mid=self.c.post("/api/memories",json=dict(label=str(i),content="Networking study "+str(i))).json()["id"]
            ids.append(mid)
            self.assertEqual(self.c.put("/api/pins/"+str(mid),json={"enabled":True}).status_code,200 if i<5 else 409)
        with patch("nexus.providers.complete") as ai:
            self.assertIn("Networking study 0",self.chat("What do you remember about networking?").text)
            self.assertNotIn("Networking study 5",self.chat("/pins").text)
            ai.assert_not_called()
        self.c.delete("/api/memories/"+str(ids[0]))
        self.assertEqual(len(self.day()["pins"]),4)
        self.c.put("/api/pins/"+str(ids[1]),json={"enabled":False})
        self.assertEqual(len(self.day()["pins"]),3)

    def test_task_filter(self):
        for i,date in enumerate([None,None,None,"2026-12-30","2026-12-26"]):
            self.c.post("/api/tasks",json={"title":"T"+str(i),"due":date+"T12:00:00Z" if date else None})
        self.assertEqual([t["title"] for t in self.day()["focus"]],["T4","T0","T1"])

    def test_validation(self):
        self.assertEqual(self.c.post("/api/routines",json={"at":"25:01","title":"Bad"}).status_code,422)
        self.assertFalse(self.c.get("/api/preferences").json()["show_lab"])
        self.c.put("/api/preferences",json={"show_lab":True})
        self.open()
        self.assertTrue(self.c.get("/api/preferences").json()["show_lab"])
        self.assertEqual(self.c.get("/api/day",headers={"x-nexus-token":""}).status_code,403)
