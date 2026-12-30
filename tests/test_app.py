import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus.providers import ProviderError
from nexus import tools

class NexusTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)
        self.app=create_app(Settings(data=self.path))
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765")
        self.c.headers["x-nexus-token"]=self.app.state.token
    def tearDown(self):
        self.c.close()
        self.temp.cleanup()
    def conv(self):
        r=self.c.post("/api/conversations",json={"title":"Test"})
        self.assertEqual(r.status_code,201)
        return r.json()["id"]
    def test_dashboard(self):
        r=self.c.get("/")
        self.assertEqual(r.status_code,200)
        self.assertIn(self.app.state.token,r.text)
        self.assertIn("frame-ancestors 'none'",r.headers["content-security-policy"])
        self.assertEqual(self.c.get("/assets/app.js").status_code,200)
    def test_bad_host(self):
        self.assertEqual(self.c.get("/",headers={"host":"evil.example"}).status_code,403)
    def test_no_token(self):
        self.assertEqual(self.c.get("/api/profile",headers={"x-nexus-token":""}).status_code,403)
    def test_cross_origin(self):
        self.assertEqual(self.c.post("/api/tasks",json={"title":"bad"},headers={"origin":"https://evil.example"}).status_code,403)
    def test_disabled_cloud(self):
        id=self.conv()
        with patch("nexus.providers.complete") as call:
            r=self.c.post(f"/api/conversations/{id}/chat",json={"message":"secret","provider":"openai","cloud_consent":True})
            self.assertEqual(r.status_code,403)
            call.assert_not_called()
    def test_cloud_opt_in_only_current_message(self):
        a=create_app(Settings(data=self.path,cloud=True,openai_key="fake",openai_model="fake"))
        c=TestClient(a,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":a.state.token})
        id=c.post("/api/conversations",json={}).json()["id"]
        with patch("nexus.providers.complete",return_value="local response") as call:
            c.post(f"/api/conversations/{id}/chat",json={"message":"private previous"})
            r=c.post(f"/api/conversations/{id}/chat",json={"message":"cloud question","provider":"openai","cloud_consent":True,"include_profile":True})
            self.assertEqual(r.status_code,200)
            args=call.call_args.args
            self.assertEqual(args[3],[{"role":"user","content":"cloud question"}])
            self.assertNotIn("Explorer",args[2])
            self.assertEqual(c.post(f"/api/conversations/{id}/chat",json={"message":"no consent","provider":"openai"}).status_code,403)
        c.close()
    def test_chat_persistence(self):
        id=self.conv()
        with patch("nexus.providers.complete",return_value="Hello!") as call:
            r=self.c.post(f"/api/conversations/{id}/chat",json={"message":"Hi","include_profile":True})
            self.assertEqual(r.json()["answer"],"Hello!")
            self.assertIn("Explorer",call.call_args.args[2])
        a=create_app(Settings(data=self.path))
        with TestClient(a,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":a.state.token}) as c:
            self.assertEqual([m["content"] for m in c.get(f"/api/conversations/{id}/messages").json()],["Hi","Hello!"])
            self.assertEqual(c.delete(f"/api/conversations/{id}").status_code,200)
            self.assertEqual(c.get(f"/api/conversations/{id}/messages").status_code,404)
    def test_provider_failure(self):
        id=self.conv()
        with patch("nexus.providers.complete",side_effect=ProviderError("offline")):
            self.assertEqual(self.c.post(f"/api/conversations/{id}/chat",json={"message":"Hi"}).status_code,503)
        self.assertEqual(self.c.get(f"/api/conversations/{id}/messages").json(),[])
        self.assertEqual(self.c.get("/api/audit").json()[0]["outcome"],"failed")
    def test_real_metrics(self):
        d=self.c.get("/api/system").json()
        self.assertGreater(d["ram_total"],0)
        self.assertGreater(d["disk_total"],0)
        self.assertGreaterEqual(d["cpu_percent"],0)
        self.assertIsInstance(self.c.get("/api/network").json(),list)
    def test_direct_command(self):
        id=self.conv()
        with patch("nexus.providers.complete") as call:
            r=self.c.post(f"/api/conversations/{id}/chat",json={"message":"/status"})
            self.assertEqual(r.json()["provider"],"tool")
            call.assert_not_called()
    def test_tasks_due_complete(self):
        r=self.c.post("/api/tasks",json={"title":"Lab","due":"2020-01-01T00:00:00Z"})
        id=r.json()["id"]
        self.assertTrue(self.c.get("/api/tasks").json()[0]["overdue"])
        self.c.patch(f"/api/tasks/{id}",json={"done":True})
        self.assertFalse(self.c.get("/api/tasks").json()[0]["overdue"])
        self.assertEqual(self.c.delete(f"/api/tasks/{id}").status_code,200)
        self.assertEqual(self.c.get("/api/tasks").json(),[])
    def test_bad_due(self):
        self.assertEqual(self.c.post("/api/tasks",json={"title":"Lab","due":"2026-04-01T10:00:00"}).status_code,422)
    def test_memory(self):
        r=self.c.post("/api/memories",json={"label":"Router","content":"My network"})
        self.assertEqual(r.status_code,201)
        self.assertEqual(len(self.c.get("/api/memories?q=network").json()),1)
        self.assertEqual(self.c.get("/api/memories?q=absent").json(),[])
        self.c.delete("/api/memories/"+str(r.json()["id"]))
        self.assertEqual(self.c.get("/api/memories").json(),[])
    def test_profile(self):
        p={"name":"New","interests":"Networking","goals":"Learn"}
        self.assertEqual(self.c.put("/api/profile",json=p).json(),p)
    def test_action_blocked(self):
        with patch("nexus.tools.subprocess.Popen") as launch:
            self.assertEqual(self.c.post("/api/actions",json={"name":"notepad","confirm":True}).status_code,403)
            self.assertEqual(self.c.post("/api/actions",json={"name":"powershell","confirm":True}).status_code,422)
            launch.assert_not_called()
        with self.assertRaises(PermissionError): tools.launch_app("notepad",True,False)
    def test_sql_injection_is_data(self):
        self.c.post("/api/memories",json={"label":"'; DROP TABLE memories;--","content":"<script>alert(1)</script>"})
        self.assertEqual(len(self.c.get("/api/memories").json()),1)
    def test_body_limit(self):
        self.assertEqual(self.c.post("/api/tasks",json={"title":"a"*70000}).status_code,413)
    def test_invalid_payload(self):
        self.assertEqual(self.c.post("/api/tasks",json={"title":"  "}).status_code,422)
    def test_backup(self):
        dst=self.path/"backup.db"
        self.app.state.db.backup(dst)
        import sqlite3
        with sqlite3.connect(dst) as c:
            self.assertEqual(c.execute("SELECT name FROM profile").fetchone()[0],"Explorer")
if __name__=="__main__": unittest.main()
