import re,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings, ROOT

class DesktopTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        app=create_app(Settings(data=self.path))
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)
        self.url="/api/conversations/"+str(self.c.post("/api/conversations",json={}).json()["id"])

    def send(self,msg,confirm=False):
        return self.c.post(self.url+"/chat",json=dict(message=msg,provider="offline",confirm_action=confirm))

    def test_tasks(self):
        msg="Add task: Review DNS"
        self.assertIn("confirm",self.send(msg).json())
        self.assertEqual(self.c.get("/api/tasks").json(),[])
        self.send(msg,True)
        self.assertIn("Review DNS",self.send("/tasks").json()["answer"])
        self.send("Remind me in 10 minutes to study",True)
        self.assertIn("study",self.send("/brief").json()["answer"])
        r=self.c.get("/api/tasks").json()[0]
        self.assertTrue(r["due"] and not r["overdue"])

    def test_notes(self):
        self.send("Remember that I prefer Tamil",True)
        self.assertIn("Tamil",self.send("/find Tamil").json()["answer"])

    def test_actions(self):
        self.assertEqual(self.send("open Paint",True).status_code,403)
        self.c.put("/api/preferences",json={"launch":True})
        with patch("nexus.tools.launch_app",return_value="OK") as launch:
            self.send("open cmd",True)
            self.send("open Paint")
            launch.assert_not_called()
            self.send("open Paint",True)
            launch.assert_called_once_with("paint",True,True)

    def test_search(self):
        url="/api/preferences"
        self.assertEqual(self.c.put(url,json={"folders":[".."]}).status_code,422)
        folder=self.path/"Documents"
        folder.mkdir()
        (folder/"lab.txt").write_text("secret")
        try:
            (folder/"lab-link").symlink_to(folder/"lab.txt")
        except OSError:
            pass
        with patch("nexus.desktop.Path.home",return_value=self.path):
            self.assertNotIn("lab.txt",self.send("/files lab").text)
            self.c.put(url,json={"folders":["Documents"]})
            result=self.send("Find files named lab").json()["answer"]
            self.assertIn("lab.txt",result)
            self.assertNotIn("secret",result)
            self.assertNotIn("lab-link",result)

    def test_report(self):
        self.assertIn("RAM",self.send("/health").json()["answer"])
        self.assertIn("CPU",self.c.get("/api/health-report").json()["report"])
        self.assertEqual(self.c.get("/api/usage").json()["attempts"],0)

    def test_rename(self):
        self.c.patch(self.url,json={"title":"Study"})
        self.send("/brief")
        self.assertEqual(self.c.get("/api/conversations").json()[0]["title"],"Study")

    def test_ids(self):
        ids=re.findall(r'\bid="([^"]+)"',(ROOT/"web/index.html").read_text(encoding="utf8"))
        self.assertEqual(len(ids),len(set(ids)))
        js=(ROOT/"web/assets/app.js").read_text(encoding="utf8")
        self.assertFalse(set(re.findall(r'\$\("([^"]+)"\)',js))-set(ids))
