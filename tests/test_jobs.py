import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus import jobs
from nexus.app import create_app
from nexus.config import Settings

class Jobs(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=Settings(data=Path(tmp.name))
        app=create_app(self.s)
        self.db=app.state.db
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)
        self.p=dict(name="Study",checks=["tasks"],at="08:00",repeat="daily",condition="always",task="Review")
        self.t=datetime(2026,12,28,8,0,tzinfo=timezone.utc)
        self.url="/api/jobs"
    def save(self,**kw):
        r=self.c.post(self.url,json={**self.p,**kw})
        self.assertEqual(r.status_code,201,r.text)
        return self.url+"/"+str(r.json()["id"])
    def runs(self):
        return self.c.get(self.url).json()["runs"]
    def tasks(self):
        return self.db.rows("SELECT * FROM tasks")
    def test_preview(self):
        r=self.c.post(self.url+"/preview",json=self.p)
        self.assertEqual(r.json()["state"],"Completed")
        self.assertEqual(self.c.get(self.url).json(),{"jobs":[],"runs":[]})
        self.assertFalse(self.tasks())
    def test_atomic_and_restart(self):
        self.save()
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _:jobs.tick(self.db,self.t),range(4)))
        jobs.tick(create_app(self.s).state.db,self.t)
        self.assertEqual(len(self.runs()),1)
        jobs.tick(self.db,self.t+timedelta(days=1))
        self.assertEqual(len(self.runs()),2)
        self.assertEqual(len(self.tasks()),1)
    def test_window(self):
        self.save()
        for minutes in (-1,10,61):
            jobs.tick(self.db,self.t+timedelta(minutes=minutes))
        self.assertFalse(self.runs())
        jobs.tick(self.db,self.t+timedelta(minutes=9))
        self.assertEqual(len(self.runs()),1)
    def test_calendar(self):
        r=jobs.Rule(**dict(self.p,repeat="weekly",weekday=0,at="23:59"))
        self.assertEqual(jobs.due(r,self.t.replace(day=29,hour=0,minute=4),""),"2026-12-28")
        self.assertIsNone(jobs.due(r,self.t.replace(day=30,hour=0,minute=4),""))
        self.assertEqual(jobs.next_slot(r,self.t,""),"2026-12-28T23:59")
        for repeat,expected in [("weekdays",True),("weekends",False)]:
            self.assertEqual(jobs.eligible(jobs.Rule(**dict(self.p,repeat=repeat)),self.t.date()),expected)
    def test_pause_and_delete(self):
        path=self.save()
        row=self.db.rows("SELECT * FROM jobs")[0]
        self.c.patch(path,json={"enabled":False})
        jobs.tick(self.db,self.t)
        self.assertEqual(self.c.post(path+"/run",json={}).status_code,409)
        self.assertFalse(self.runs())
        self.c.patch(path,json={"enabled":True})
        self.assertIsNone(jobs.execute(self.db,row,self.t))
        self.assertEqual(self.c.post(path+"/run",json={}).status_code,200)
        self.assertEqual(self.runs()[0]["source"],"Manual")
        self.c.delete(path)
        self.assertFalse(self.runs())
        self.assertEqual(len(self.tasks()),1)
    def test_condition(self):
        self.save(condition="overdue",checks=["smart"])
        jobs.tick(self.db,self.t)
        self.assertEqual(self.runs()[0]["state"],"Skipped")
        self.assertFalse(self.tasks())
        self.db.run("INSERT INTO tasks(title,created,due) VALUES('Test','2026','2026-12-20T08:00:00+00:00')")
        jobs.tick(self.db,self.t+timedelta(days=1))
        self.assertEqual(self.runs()[0]["state"],"Completed")
        self.assertEqual(len(self.tasks()),2)
    @patch("nexus.tools.metrics")
    def test_thresholds(self,metrics):
        metrics.return_value=dict(ram_percent=90,disk_free=10*2**30,cpu_percent=5)
        self.save(condition="memory",checks=["pc"])
        self.save(condition="storage",checks=["smart"])
        jobs.tick(self.db,self.t)
        self.assertCountEqual([r["state"] for r in self.runs()],["Completed","Skipped"])
        metrics.side_effect=OSError("private")
        jobs.tick(self.db,self.t+timedelta(days=1))
        self.assertEqual(self.runs()[0]["state"],"Failed")
        self.assertNotIn("private",str(self.runs()))
    def test_validation(self):
        for bad in [dict(checks=["notepad"]),dict(checks=["smart","pc"]),dict(at="25:01"),dict(command="test"),dict(weekday=7)]:
            self.assertEqual(self.c.post(self.url,json={**self.p,**bad}).status_code,422)
        self.assertEqual(self.c.get(self.url,headers={"x-nexus-token":"bad"}).status_code,403)
        self.assertEqual(self.c.post(self.url,json=dict(self.p,workflow=123)).status_code,409)
    @patch("nexus.tools.launch_app")
    @patch("nexus.providers.complete")
    def test_link_never_executes(self,model,launch):
        self.c.post("/api/control/save",json=dict(name="School",steps=["notepad"]))
        self.save(workflow=1)
        jobs.tick(self.db,self.t)
        self.assertEqual(len(self.runs()),1)
        model.assert_not_called()
        launch.assert_not_called()
    def test_background_worker(self):
        import time
        self.save()
        app=create_app(self.s)
        with patch("nexus.personal.local_now",return_value=self.t):
            with TestClient(app):
                for _ in range(100):
                    if self.db.rows("SELECT id FROM job_runs"):
                        break
                    time.sleep(.02)
                self.assertEqual(len(self.tasks()),1)
