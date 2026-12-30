from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus import proactive as pa

class ProactiveTests(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.app=create_app(Settings(data=Path(d.name)))
        self.db=self.app.state.db
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.addCleanup(self.c.close)
        self.clock=datetime(2026,12,29,8,30).astimezone()
        mock=patch("nexus.personal.local_now",return_value=self.clock)
        self.time=mock.start()
        self.addCleanup(mock.stop)
        self.rule=dict(title="Study DNS",at="09:00",repeat="weekdays")

    def pulse(self):
        return self.c.get("/api/pulse").json()

    def tasks(self):
        return self.db.rows("SELECT * FROM tasks")

    def test_daily(self):
        self.assertEqual(self.c.post("/api/schedules",json=self.rule).status_code,201)
        self.assertEqual(self.c.post("/api/schedules",json=self.rule).status_code,409)
        self.assertEqual(len(self.tasks()),1)
        self.assertEqual(datetime.fromisoformat(self.tasks()[0]["due"]).astimezone().hour,9)
        pa.tick(self.db,self.clock+timedelta(days=4))
        self.assertEqual(len(self.tasks()),1)
        pa.tick(self.db,self.clock+timedelta(days=6))
        self.assertEqual(len(self.tasks()),2)

    def test_race(self):
        self.db.run("INSERT INTO task_rules(title,at,repeat) VALUES('Study','09:00','daily')")
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _:pa.tick(self.db),range(8)))
        self.assertEqual(len(self.tasks()),1)

    def test_pause(self):
        self.c.post("/api/schedules",json=self.rule)
        self.c.patch("/api/schedules/1",json=dict(enabled=False))
        self.time.return_value+=timedelta(days=1)
        pa.tick(self.db)
        self.assertEqual(len(self.tasks()),1)
        self.c.patch("/api/schedules/1",json=dict(enabled=True))
        self.assertEqual(len(self.tasks()),2)
        self.c.delete("/api/schedules/1")
        self.assertFalse(self.pulse()["rules"])
        self.assertEqual(len(self.tasks()),2)

    def test_alerts(self):
        self.c.post("/api/schedules",json=self.rule)
        self.assertFalse(self.pulse()["alerts"])
        self.c.put("/api/pulse",json=dict(lead=30))
        a=self.pulse()["alerts"][0]
        self.assertEqual(a["kind"],"Due soon")
        self.c.post("/api/pulse",json=dict(key=a["key"],action="snooze"))
        self.assertFalse(self.pulse()["alerts"])
        self.time.return_value+=timedelta(minutes=15)
        self.assertEqual(self.pulse()["alerts"][0],a)
        self.c.post("/api/pulse",json=dict(key=a["key"],action="dismiss"))
        self.assertFalse(self.pulse()["alerts"])
        self.time.return_value+=timedelta(minutes=15)
        self.assertEqual(self.pulse()["alerts"][0]["kind"],"Overdue")
        self.c.patch("/api/tasks/1",json=dict(done=True))
        self.assertFalse(self.pulse()["alerts"])

    def test_quiet(self):
        self.c.put("/api/pulse",json=dict(quiet=True,briefing=True,start="22:00",end="09:00"))
        self.assertTrue(self.pulse()["quiet"])
        self.assertFalse(self.pulse()["alerts"])
        self.time.return_value+=timedelta(minutes=30)
        self.assertEqual(self.pulse()["alerts"][0]["kind"],"Daily briefing")
        self.c.put("/api/preferences",json=dict(reminders=False))
        self.assertFalse(self.pulse()["alerts"])

    def test_routine(self):
        self.c.post("/api/routines",json=dict(self.rule,at="08:00"))
        self.assertEqual(self.pulse()["alerts"][0]["kind"],"Routine")
        self.c.patch("/api/routines/1",json=dict(day="2026-12-29",enabled=True))
        self.assertFalse(self.pulse()["alerts"])

    def test_validation(self):
        self.assertEqual(self.c.put("/api/pulse",json=dict(at="25:00")).status_code,422)
        self.assertEqual(self.c.post("/api/schedules",json=dict(self.rule,command="x")).status_code,422)
        self.assertEqual(self.c.post("/api/pulse",json=dict(key="0"*64,action="dismiss")).status_code,409)

    def test_startup(self):
        import time
        self.db.run("INSERT INTO task_rules(title,at,repeat) VALUES('Study','09:00','daily')")
        with self.c:
            for _ in range(100):
                if self.tasks():
                    break
                time.sleep(.01)
        self.assertEqual(len(self.tasks()),1)
