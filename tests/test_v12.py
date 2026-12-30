from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus.phone import mobile_app

class Integration(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.app=create_app(Settings(data=Path(d.name),cloud=True,groq_key="dummy",groq_free_confirmed=True))
        self.b=self.app.state.bridge
        self.pc=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.url="https://pc.demo.ts.net:8443"
        self.mobile=TestClient(mobile_app(self.b),base_url=self.url,headers={"Origin":self.url,"X-Nexus-Mobile":"1","Tailscale-User-Login":"test"})
        self.addCleanup(self.pc.close)
        self.addCleanup(self.mobile.close)
        self.batch=dict(key="a"*32,tasks=[dict(title="First"),dict(title="Second",due="2026-12-31T10:00:00+05:30")],confirm=True)

    def pair(self,ai):
        code=self.b.issue(self.url,"test",ai)["code"]
        response=self.mobile.post("/pair",json={"code":code}).json()
        self.mobile.headers["authorization"]="Bearer "+response["token"]
        self.assertEqual(response["ai"],ai)

    def ask(self,text="Hello",**kw):
        return self.mobile.post("/ask",json=dict(message=text,**kw))

    def test_atomic(self):
        self.assertEqual(self.pc.post("/api/plans",json=self.batch).json()["count"],2)
        self.assertEqual(self.pc.post("/api/plans",json=self.batch).status_code,409)
        self.batch["key"]="b"*32
        self.batch["tasks"][0]["title"]="Different"
        self.assertEqual(self.pc.post("/api/plans",json=self.batch).status_code,409)
        saved=self.pc.get("/api/tasks").json()
        self.assertEqual(len(saved),2)
        self.assertIn("04:30",saved[0]["due"])

    def test_review_required(self):
        for change in [dict(confirm=False),dict(tasks=[]),dict(tasks=[{"title":"a"},{"title":"A"}]),dict(tasks=[{"title":"x","due":"2026-12-29T12:00:00"}])]:
            self.assertEqual(self.pc.post("/api/plans",json=self.batch|change).status_code,422)
        self.assertFalse(self.pc.get("/api/tasks").json())

    def test_desktop_modes(self):
        cid=self.pc.post("/api/conversations",json={}).json()["id"]
        with patch("nexus.providers.complete",return_value="example") as call:
            for style,word in [("tutor","beginner"),("plan","numbered"),("troubleshoot","observed")]:
                self.pc.post(f"/api/conversations/{cid}/chat",json=dict(message="Explain DNS",style=style,provider="local"))
                self.assertIn(word,call.call_args.args[2])

    def test_off_and_consent(self):
        with patch("nexus.providers.complete") as call:
            self.pair("off")
            self.assertEqual(self.ask(consent=True).status_code,409)
            self.pair("groq")
            self.assertEqual(self.ask().status_code,422)
            self.assertEqual(self.ask(provider="local").status_code,422)
            call.assert_not_called()

    def test_ephemeral(self):
        self.pair("local")
        with patch("nexus.providers.complete",return_value="Open Notepad") as call,patch("nexus.tools.launch_app") as launch:
            self.ask("Add task: Test")
            self.ask("follow up",history=True)
            self.assertEqual(len(call.call_args.args[3]),3)
            self.mobile.post("/forget",json={})
            self.ask("new",history=True)
            self.assertEqual(len(call.call_args.args[3]),1)
            self.assertFalse(self.pc.get("/api/conversations").json())
            self.assertFalse(self.pc.get("/api/tasks").json())
            launch.assert_not_called()
        self.pc.post("/api/phone/revoke",json={})
        self.assertFalse(self.b.history)

    def test_shared_limit(self):
        self.pair("groq")
        with patch("nexus.providers.complete",return_value="Answer") as call:
            for _ in range(6):
                self.assertEqual(self.ask(consent=True,history=True).status_code,200)
            self.assertEqual(len(call.call_args.args[3]),5)
            self.assertEqual(self.pc.get("/api/usage").json()["attempts"],6)
            self.assertEqual(self.ask(consent=True).status_code,429)

    def test_revoke_during_request(self):
        self.pair("local")
        def revoke(*args):
            self.pc.post("/api/phone/revoke",json={})
            return "private answer"
        with patch("nexus.providers.complete",side_effect=revoke):
            r=self.ask()
            self.assertEqual(r.status_code,403)
            self.assertNotIn("private answer",r.text)
            self.assertFalse(self.b.history)
