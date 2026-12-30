from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from fastapi import HTTPException
from nexus.app import create_app
from nexus.config import Settings
from nexus import soc

class Grouping(TestCase):
    def test_practice(self):
        for mode,fields in soc.CASES.items():
            self.assertEqual(soc.review(soc.sample(mode)[::-1])["priority"],fields[2])

    def test_time_boundary(self):
        rows=soc.sample("alpha")
        rows[3]["at"]="2026-12-17T08:40:00+05:30"
        self.assertEqual(soc.review(rows)["priority"],"High")
        rows[3]["at"]="2026-12-17T08:40:01+05:30"
        self.assertEqual(soc.review(rows)["priority"],"Medium")

    def test_no_cross_group(self):
        for k,v in [("account","U2"),("source","S2"),("type","10")]:
            rows=soc.sample("alpha")
            rows[1][k]=v
            self.assertEqual(soc.review(rows)["findings"],[])

    def test_missing_data(self):
        rows=soc.sample("alpha")
        for r in rows:
            r["account"]="-"
        result=soc.review(rows)
        self.assertEqual(result["priority"],"Unrated")
        self.assertEqual(result["missing"],4)
        self.assertEqual(soc.review([])["priority"],"Unrated")

    def test_reset(self):
        rows=soc.sample("alpha")
        rows.append(dict(rows[-1],record="905"))
        self.assertEqual(sum(f["priority"]=="High" for f in soc.review(rows)["findings"]),1)

    def test_validation(self):
        for k,v in [("at","2026-12-24T00:00"),("record","902"),("event","2222"),("source","name")]:
            rows=soc.sample("alpha")
            rows[0][k]=v
            with self.assertRaises(HTTPException):
                soc.review(rows)
        with self.assertRaises(HTTPException):
            soc.review(soc.sample("alpha")*51)

class Api(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        app=create_app(Settings(data=Path(d.name)))
        self.db=app.state.db
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)
        self.path="/api/soc/review"

    def test_consent(self):
        with patch("nexus.soc.read_windows",return_value=soc.sample("alpha")) as read:
            self.assertEqual(self.c.post(self.path,json=dict(mode="windows")).status_code,403)
            self.assertEqual(self.c.post(self.path,json=dict(mode="windows",consent="yes")).status_code,422)
            self.assertEqual(self.c.post(self.path,json=dict(mode="windows",consent=True,command="x")).status_code,422)
            read.assert_not_called()
            self.assertEqual(self.c.post(self.path,json=dict(mode="windows",consent=True)).json()["priority"],"High")
            read.assert_called_once()

    def test_csv(self):
        csv=(Path(__file__).resolve().parents[1]/"SOC-practice.csv").read_text()
        with patch("nexus.providers.complete") as provider:
            result=self.c.post(self.path,json=dict(mode="csv",data=csv)).json()
            self.assertEqual(result["findings"][0]["records"],["901","902","903","904"])
            provider.assert_not_called()
        self.assertEqual(self.db.rows("SELECT * FROM tickets"),[])
        self.assertNotIn("901",str(self.db.rows("SELECT * FROM audit")))
        self.assertEqual(self.c.post(self.path,json=dict(mode="csv",data="bad")).status_code,422)

    def test_practice(self):
        self.assertEqual(len(self.c.get("/api/soc/cases").json()),4)
        self.assertEqual(self.c.post(self.path,json=dict(mode="alpha")).status_code,422)
        self.assertEqual(self.c.post(self.path,json=dict(mode="alpha",priority="Low")).json()["choice"],"Low")
        self.assertEqual(self.c.get("/assets/soc.js").status_code,200)
        self.assertEqual(self.c.get("/api/soc/cases",headers={"x-nexus-token":"x"}).status_code,403)
