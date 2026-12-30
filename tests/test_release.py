import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from scripts.migrate import migrate
from nexus import __version__

class Release(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.app=create_app(Settings(data=self.root/"data"))
        self.client=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.addCleanup(self.client.close)
    def test_consistency(self):
        self.assertEqual(self.client.get("/api/status").json()["version"],__version__)
        self.assertEqual(__version__,"3.0.0")
        self.assertIn('id="guide-open"',self.client.get("/").text)
        self.assertEqual(self.client.get("/assets/guide.js").status_code,200)
    def test_dashboard(self):
        with self.app.state.db.connect() as c:
            c.executemany("INSERT INTO tasks(title,created) VALUES(?,?)",[(str(i),"2026") for i in range(1000)])
            c.execute("UPDATE tasks SET done=1 WHERE id<=200")
            c.execute("UPDATE tasks SET due='2020-01-01T01:00:00+00:00' WHERE id=777")
            c.executemany("INSERT INTO conversations(title,created) VALUES(?,?)",[(str(i),"2026") for i in range(8)])
        r=self.client.get("/api/home-summary").json()
        self.assertEqual(r["count"],800)
        self.assertEqual([x["id"] for x in r["tasks"]],[777,1000,999])
        self.assertTrue(r["tasks"][0]["overdue"])
        self.assertEqual([x["id"] for x in r["recent"]],[8,7,6])
        self.assertEqual(len(self.client.get("/api/tasks").json()),1000)
    def test_home_guard(self):
        r=self.client.get("/api/home-summary",headers={"x-nexus-token":"invalid"})
        self.assertEqual(r.status_code,403)
    def test_orphan_journal(self):
        dest=self.root/"dest"
        (dest/"data").mkdir(parents=True)
        (dest/"data/nexus.db-wal").touch()
        with self.assertRaises(FileExistsError):migrate(self.root,dest)
        self.assertFalse((dest/"data/nexus.db").exists())
