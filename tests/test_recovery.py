import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import sqlite3
from fastapi.testclient import TestClient
from nexus import recovery as rec
from nexus.app import create_app
from nexus.config import Settings

class Recovery(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"live"
        self.dest=self.root/"clean"
        self.app=create_app(Settings(data=self.folder,cloud=True,groq_key="secret-config-value"))
        self.db=self.app.state.db
        self.manager=self.app.state.maintenance
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"X-Nexus-Token":self.app.state.token})
        self.addCleanup(self.c.close)
        self.url="/api/reliability"
        self.db.run("INSERT INTO tasks(title,created) VALUES('Original','2026')")

    def test_restore_is_separate(self):
        self.c.put("/api/preferences",json={"launch":True,"folders":["Desktop"]})
        self.db.run("INSERT INTO jobs(body) VALUES('{}')")
        path=rec.snapshot(self.db.path)
        self.assertNotIn(b"secret-config-value",path.read_bytes())
        self.db.run("UPDATE tasks SET title='Updated'")
        restored=rec.restore(path,self.dest)
        db=create_app(Settings(data=self.dest)).state.db
        self.assertEqual(db.rows("SELECT title FROM tasks")[0]["title"],"Original")
        self.assertEqual(self.db.rows("SELECT title FROM tasks")[0]["title"],"Updated")
        self.assertEqual(db.rows("SELECT body FROM preferences")[0]["body"],"{}")
        self.assertEqual(db.rows("SELECT enabled FROM jobs")[0]["enabled"],0)
        with self.assertRaises(FileExistsError):
            rec.restore(path,self.dest)
        self.assertTrue(restored.exists())

    def test_refuses_sidecars(self):
        self.dest.mkdir()
        (self.dest/"nexus.db-wal").touch()
        with self.assertRaises(FileExistsError):
            rec.restore(rec.snapshot(self.db.path),self.dest)

    def test_corruption(self):
        file=rec.snapshot(self.db.path)
        file.write_bytes(b"damaged")
        self.assertEqual(self.c.post(self.url+"/check",json={}).status_code,409)
        with self.assertRaises(ValueError):
            rec.restore(file,self.dest)
        self.assertFalse((self.dest/"nexus.db").exists())

    def test_wrong_database(self):
        path=self.root/"nexus-20261229-090000-123456.db"
        c=sqlite3.connect(path)
        c.execute("CREATE TABLE x(a)")
        c.close()
        with self.assertRaises(ValueError):
            rec.restore(path,self.dest)

    def test_legacy(self):
        path=self.root/"nexus-20261229-090000-123456.db"
        self.db.backup(path)
        self.assertTrue(rec.restore(path,self.dest).exists())

    def test_low_space(self):
        with patch("nexus.recovery.shutil.disk_usage",return_value=SimpleNamespace(free=1)):
            self.assertEqual(self.c.post(self.url+"/backup",json={}).status_code,503)
        self.assertEqual(list((self.folder/"backups").iterdir()),[])

    def test_daily_and_retention(self):
        self.manager.daily()
        self.manager.daily()
        create_app(Settings(data=self.folder)).state.maintenance.daily()
        folder=self.folder/"backups"
        self.assertEqual(len(rec.inventory(folder)),1)
        manual=rec.snapshot(self.db.path)
        for _ in range(8):
            rec.snapshot(self.db.path,True)
        self.assertEqual(len(rec.inventory(folder)),8)
        rec.verify(manual)

    def test_pause(self):
        self.c.put(self.url,json={"enabled":False})
        self.manager.daily()
        self.assertFalse(self.c.get(self.url).json()["enabled"])
        self.assertEqual(self.c.get(self.url).json()["count"],0)
        self.assertEqual(self.c.post(self.url+"/backup",json={}).status_code,200)
        self.assertTrue(self.c.post(self.url+"/check",json={}).json()["latest"])

    def test_revoke(self):
        self.app.state.bridge.issue("https://demo","demo")
        self.c.put("/api/preferences",json=dict(launch=True,shortcuts=True,folders=["Documents"],reminders=False))
        self.assertEqual(self.c.post(self.url+"/restrict",json={}).status_code,200)
        r=self.c.get(self.url).json()
        self.assertEqual(r["phone"],"locked")
        self.assertFalse(r["launch"] or r["shortcuts"] or r["folders"])
        self.assertFalse(self.c.get("/api/preferences").json()["reminders"])
        self.assertNotIn("secret-config-value",str(r))

    def test_guard(self):
        self.assertEqual(self.c.get(self.url,headers={"X-Nexus-Token":""}).status_code,403)
        self.assertEqual(self.c.get("/",headers={"Sec-Fetch-Site":"cross-site"}).status_code,403)
        self.assertEqual(self.c.post(self.url+"/backup",content="{}",headers={"Content-Type":"application/json-invalid"}).status_code,415)
        self.assertIn("microphone=(self)",self.c.get("/").headers["permissions-policy"])
