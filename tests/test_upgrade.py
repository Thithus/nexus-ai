from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from scripts.migrate import migrate

class Upgrade(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.app=create_app(Settings(data=self.root/"data"))
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.id=self.c.post("/api/conversations",json={}).json()["id"]
        self.url=f"/api/conversations/{self.id}/chat"
    def tearDown(self):
        self.c.close()
        self.temp.cleanup()
    def test_upgrade(self):
        self.c.post("/api/tasks",json={"title":"Keep me"})
        self.app.state.db.run("DROP TABLE documents")
        dest=self.root/"new"
        dest.mkdir()
        migrate(self.root,dest)
        app=create_app(Settings(data=dest/"data"))
        self.assertEqual(app.state.db.rows("SELECT title FROM tasks")[0]["title"],"Keep me")
        self.assertEqual(app.state.db.rows("SELECT * FROM documents"),[])
        with self.assertRaises(FileExistsError): migrate(self.root,dest)
    def test_document_search(self):
        doc=self.c.post("/api/documents",json={"title":"lab.md","content":"\nLab\nDNS resolves names"}).json()
        with patch("nexus.providers.complete") as model:
            answer=self.c.post(self.url,json={"message":"/find dns"}).json()["answer"]
            self.assertIn("lab.md · line 3",answer)
            model.assert_not_called()
        self.c.delete("/api/documents/"+str(doc["id"]))
        self.assertIn("No matching",self.c.post(self.url,json={"message":"/find dns"}).json()["answer"])
    def test_invalid(self):
        self.assertEqual(self.c.post("/api/documents",json={"title":"x.exe","content":"abc"}).status_code,422)
    def test_context(self):
        self.c.post("/api/documents",json={"title":"notes.txt","content":"DNS private marker"})
        with patch("nexus.providers.complete",return_value="OK") as model:
            for include in [False,True]:
                self.c.post(self.url,json={"message":"Explain DNS","include_profile":include})
                self.assertEqual("private marker" in model.call_args.args[2],include)
    def test_note_edit(self):
        self.c.post("/api/memories",json={"label":"lab","content":"before"})
        r=self.c.put("/api/memories/1",json={"label":"lab","content":"after"})
        self.assertEqual(r.json()["content"],"after")
    def test_offline(self):
        with patch("nexus.providers.complete") as model:
            for q in ["Show my tasks","Check my PC","Check my network","/help"]:
                self.assertEqual(self.c.post(self.url,json={"message":q}).json()["provider"],"tool")
            model.assert_not_called()
