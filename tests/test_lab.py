import tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus.lab import inventory
from ubuntu.nexus_snapshot import collect,service

class LabTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        app=create_app(Settings(data=self.root))
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)
        self.s=dict(format="nexus-linux-1",captured="2026-10-04T00:00:00Z",uptime_s=123,
                    ram_mib=2048,available_mib=400,root_mib=20000,free_mib=3050,
                    services={"ssh":"missing","cron":"active","systemd-resolved":"unknown","systemd-journald":"active"})

    def save(self,alias="Linux"):
        return self.c.post("/api/lab/import",json={"alias":alias,"snapshot":self.s})

    def test_workflow(self):
        self.assertEqual(self.save().status_code,200)
        self.assertEqual(self.save("linux").status_code,409)
        self.s.update(captured="2026-10-05T00:00:00Z",free_mib=1050)
        self.s["services"]["cron"]="failed"
        self.assertNotIn("Compared",self.save("Other").text)
        data=self.save().json()
        for phrase in ["-2000 MiB","active to failed","Low root disk","systemctl status cron"]:
            self.assertIn(phrase,data["report"])
        self.assertEqual(self.c.post("/api/tickets",json={"title":"Lab","evidence":data["report"]}).status_code,201)
        path="/api/lab/sample/"+str(data["id"])
        self.assertEqual(self.c.get(path).json(),data)
        self.c.delete(path)
        self.assertEqual(self.c.get(path).status_code,404)
        self.assertEqual(len(self.c.get("/api/lab/history").json()),2)

    def test_validation(self):
        self.assertEqual(self.save("../test").status_code,422)
        orig=self.s.copy()
        for key,val in [("ram_mib",1),("extra","bad"),("services",{}),("free_mib",True),("captured","2025-11-20")]:
            self.s=dict(orig,**{key:val})
            self.assertEqual(self.save().status_code,422)

    def test_practice(self):
        with patch("nexus.lab.subprocess.run") as run:
            self.assertIn("PRACTICE",self.c.get("/api/lab/demo").text)
            self.assertEqual(self.c.get("/api/lab/history").json(),[])
            run.assert_not_called()

    def test_collector(self):
        self.assertIn("def collect",self.c.get("/api/lab/collector").text)
        self.assertEqual(self.c.get("/api/lab/collector",headers={"x-nexus-token":""}).status_code,403)
        if Path("/proc/meminfo").exists():
            self.s=collect()
            self.assertEqual(self.save().status_code,200)

    def test_services(self):
        with patch("ubuntu.nexus_snapshot.subprocess.run",return_value=Mock(stdout="LoadState=not-found\nActiveState=inactive")):
            self.assertEqual(service("ssh"),"missing")
        with patch("ubuntu.nexus_snapshot.subprocess.run",side_effect=OSError):
            self.assertEqual(service("cron"),"unknown")

    def test_inventory(self):
        exe=self.root/"dummy"
        self.assertFalse(inventory(exe)[0])
        exe.touch()
        a=b'"Ubuntu lab" {abcdef01-1234-1234-1234-abcdef012345}\r\n'
        b=b'"Second" {abcdef01-1234-1234-1234-abcdef012346}\r\n'
        with patch("nexus.lab.subprocess.run",side_effect=[Mock(stdout=a+b),Mock(stdout=a)]) as p:
            self.assertEqual(inventory(exe)[0],[dict(name="Ubuntu lab",running=True),dict(name="Second",running=False)])
            self.assertEqual([c.args[0][1:] for c in p.call_args_list],[["list","vms"],["list","runningvms"]])
        with patch("nexus.lab.subprocess.run",side_effect=OSError):
            self.assertIn("Could not",inventory(exe)[1])
