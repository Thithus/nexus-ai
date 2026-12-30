from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus.phone import mobile_app

class PhoneTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app=create_app(Settings(data=Path(tmp.name)))
        self.bridge=self.app.state.bridge
        self.url="https://laptop.lab.ts.net:8443"
        self.owner="test@example.com"
        self.headers={"Tailscale-User-Login":self.owner,"Origin":self.url,"X-Nexus-Mobile":"1"}
        self.c=TestClient(mobile_app(self.bridge),base_url=self.url,headers=self.headers)
        self.pc=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"X-Nexus-Token":self.app.state.token})
        self.addCleanup(self.c.close)
        self.addCleanup(self.pc.close)

    def issue(self):
        return self.bridge.issue(self.url,self.owner)["code"]

    def pair(self):
        code=self.issue()
        r=self.c.post("/pair",json={"code":code})
        self.assertEqual(r.status_code,200,r.text)
        self.c.headers["Authorization"]="Bearer "+r.json()["token"]
        return code

    def test_default_closed(self):
        self.assertIsNone(self.bridge.server)
        self.assertEqual(self.pc.get("/api/phone").json()["state"],"locked")
        self.assertEqual(self.c.get("/").status_code,403)
        self.assertEqual(self.pc.post("/api/phone/issue",headers={"X-Nexus-Token":""},json={}).status_code,403)

    def test_isolation(self):
        self.pc.post("/api/memories",json={"label":"test","content":"hidden-value"})
        self.pair()
        for path in ["/api/profile","/api/actions","/api/phone","/api/control","/api/memories","/api/conversations","/api/audit","/api/phone/issue","/assets/app.js"]:
            self.assertEqual(self.c.get(path).status_code,404)
        for path in ["/","/app.js","/style.css","/manifest.webmanifest","/icon.png"]:
            response=self.c.get(path)
            self.assertEqual(response.status_code,200)
            self.assertNotIn(self.app.state.token.encode(),response.content)
            self.assertEqual(response.headers["cache-control"],"no-store")
        self.assertNotIn("hidden-value",self.c.post("/sync",json={}).text)
        self.assertEqual(self.c.post("/api/actions",json={}).status_code,404)

    def test_pair_one_time(self):
        code=self.pair()
        self.assertEqual(self.c.post("/pair",json={"code":code}).status_code,401)
        self.assertEqual(self.pc.get("/api/phone").json()["state"],"paired")
        self.assertNotIn(code,self.pc.get("/api/phone").text)
        self.assertNotIn(code,self.pc.get("/api/audit").text)
        self.assertNotIn(self.bridge.token,self.pc.get("/api/audit").text)
        self.issue()
        self.assertEqual(self.c.post("/sync",json={}).status_code,401)

    def test_limits(self):
        code=self.issue()
        for _ in range(5):
            self.assertEqual(self.c.post("/pair",json={"code":"invalid"}).status_code,401)
        self.assertEqual(self.c.post("/pair",json={"code":code}).status_code,401)
        code=self.issue()
        self.bridge.deadline=0
        self.assertEqual(self.c.post("/pair",json={"code":code}).status_code,401)
        self.pair()
        self.bridge.expires=0
        self.assertEqual(self.c.post("/sync",json={}).status_code,401)

    def test_identity(self):
        self.pair()
        for field,value in [("Origin","https://another.example"),("Tailscale-User-Login","other"),("X-Nexus-Mobile","")]:
            self.assertEqual(self.c.post("/sync",headers={field:value},json={}).status_code,403)
        self.assertEqual(self.c.post("/sync",headers={"Authorization":"Bearer invalid"},json={}).status_code,401)
        self.assertEqual(self.c.post("/note",json={"label":"N","content":"x"*25000}).status_code,413)

    def test_phone_data(self):
        self.pair()
        self.pc.post("/api/routines",json={"title":"Reading","at":"19:00"})
        self.assertEqual(self.c.post("/task",json={"title":"Read DNS"}).status_code,200)
        data=self.c.post("/sync",json={}).json()
        self.assertEqual(data["routines"][0]["title"],"Reading")
        t=data["tasks"][0]
        self.assertEqual(self.pc.get("/api/tasks").json()[0]["title"],"Read DNS")
        payload=dict(title=t["title"],created=t["created"],done=True)
        path="/done/"+str(t["id"])
        self.assertEqual(self.c.post(path,json=payload).status_code,200)
        self.assertEqual(self.c.post(path,json=payload).status_code,409)
        self.assertEqual(self.pc.get("/api/tasks").json()[0]["done"],1)
        self.assertEqual(self.c.post("/note",json={"label":"note","content":"தமிழ்"}).status_code,200)
        self.assertEqual(self.pc.get("/api/memories").json()[0]["content"],"தமிழ்")

    def test_revoke(self):
        self.pair()
        self.pc.post("/api/phone/revoke",json={})
        self.assertEqual(self.c.post("/task",json={"title":"Test"}).status_code,403)
        self.pair()
        self.assertEqual(self.c.post("/logout",json={}).status_code,200)
        self.assertEqual(self.c.post("/sync",json={}).status_code,403)

    def test_status_mock(self):
        with patch("nexus.phone.identity",return_value=(self.url,self.owner)),patch.object(self.bridge,"start"):
            issue=self.pc.post("/api/phone/issue",json={}).json()
            self.assertEqual(len(issue["code"]),8)
            self.assertEqual(self.pc.get("/api/phone").json()["state"],"waiting")

    def test_calendar_is_local_only(self):
        self.assertEqual(self.c.get("/calendar.js").status_code,403)
        self.pair()
        self.assertIn("calendarFile",self.c.get("/calendar.js").text)
        self.assertEqual(self.c.post("/api/integrations/tasks",json={}).status_code,404)
