import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import socket
import httpx
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus import support

class SupportTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings=Settings(data=Path(tmp.name))
        self.start()

    def start(self):
        self.app=create_app(self.settings)
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.addCleanup(self.c.close)

    def check(self,kind,consent=False):
        return self.c.post("/api/diagnose",json={"kind":kind,"consent":consent})

    def test_demo_offline(self):
        with patch("nexus.support.events") as events,patch("nexus.providers.complete") as ai:
            report=self.check("demo").json()["report"]
            self.assertIn("synthetic",report)
            self.assertIn("4625",report)
            self.assertIn("Multiple failures",report)
            events.assert_not_called()
            ai.assert_not_called()

    def test_privacy(self):
        rows=[dict(id=i,record=i,at="2026",source="Test",message="secret",user="secret") for i in [1102,4740,4625]]
        with patch("nexus.support.events",side_effect=[rows,None,[]]):
            text=self.check("events").json()["report"]
            for key in ["Lockouts","cleared","System unavailable","Application · 0","Failed sign-ins"]:
                self.assertIn(key,text)
            self.assertNotIn("secret",text)

    def test_health(self):
        with patch("nexus.support.time.sleep"),patch("nexus.support.desktop.report",return_value="sample"),patch("nexus.tools.metrics",return_value={"cpu_percent":90,"ram_percent":94}):
            self.assertIn("Memory stayed",self.check("health").text)

    def test_external_permission(self):
        with patch("nexus.support.socket.getaddrinfo") as resolver:
            self.assertEqual(self.check("online").status_code,403)
            self.assertEqual(self.check("network").status_code,200)
            resolver.assert_not_called()

    def test_fixed_destination(self):
        with patch("nexus.support.socket.getaddrinfo"),patch("nexus.support.httpx.Client.head",return_value=httpx.Response(200)) as head:
            self.assertIn("200",self.check("online",True).text)
            head.assert_called_once_with("https://example.com/")
        self.assertEqual(self.c.post("/api/diagnose",json={"kind":"online","consent":True,"url":"invalid"}).status_code,422)
        self.assertEqual(self.check("custom").status_code,422)

    def test_dns_failure(self):
        with patch("nexus.support.socket.getaddrinfo",side_effect=socket.gaierror):
            self.assertIn("resolution failed",self.check("online",True).text)

    def test_https_failure(self):
        with patch("nexus.support.socket.getaddrinfo"),patch("nexus.support.httpx.Client.head",side_effect=httpx.ConnectError("failure")):
            self.assertIn("HTTPS failed",self.check("online",True).text)

    def test_channel_allowlist(self):
        with self.assertRaises(ValueError):
            support.events("Custom")

    def test_queue(self):
        t=self.c.post("/api/tickets",json={"title":"Case","priority":"High","evidence":"private text"}).json()
        url="/api/tickets/"+str(t["id"])
        self.assertEqual(t["status"],"Open")
        for revision,status in enumerate(["Investigating","Resolved","Open"]):
            payload={"status":status,"note":"private text","revision":revision}
            r=self.c.patch(url,json=payload)
            self.assertEqual(r.json()["status"],status)
            self.assertEqual(self.c.patch(url,json=payload).status_code,409)
        self.start()
        self.assertEqual(len(self.c.get(url).json()["notes"]),3)
        self.assertNotIn("private text",self.c.get("/api/tickets").text)
        self.assertNotIn("private text",self.c.get("/api/audit").text)
        self.assertEqual(self.c.delete(url+"?revision=0").status_code,409)
        self.assertEqual(self.c.delete(url+"?revision=3").status_code,200)
        self.assertEqual(self.c.get(url).status_code,404)
        self.assertEqual(self.app.state.db.rows("SELECT * FROM ticket_notes"),[])

    def test_validation(self):
        for body in [{"title":" "},{"title":"Case","priority":"bad"},{"title":"Case","evidence":"x"*9001}]:
            self.assertEqual(self.c.post("/api/tickets",json=body).status_code,422)
        self.assertEqual(self.c.get("/api/tickets",headers={"x-nexus-token":""}).status_code,403)
