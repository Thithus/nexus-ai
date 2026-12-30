import unittest
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings

class Cards(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=Settings(data=Path(tmp.name),cloud=True,groq_key="dummy",groq_free_confirmed=True)
        self.app=create_app(self.s)
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.addCleanup(self.c.close)
        self.card=dict(title="Study",body="Practice for 30 minutes",tags="soc, triage",category="Goal")
        self.path="/api/cards"
        self.assertEqual(self.c.post(self.path,json=self.card).status_code,201)
        self.chat="/api/conversations/%s/chat"%self.c.post("/api/conversations",json={}).json()["id"]
        self.q="How can I practice SOC triage?"
    def matches(self,q=None):
        return [x for x in self.c.post("/api/recall",json={"message":q or self.q}).json() if "#" in x["title"]]
    def change(self,**kw):
        self.assertEqual(self.c.put(self.path+"/1",json={**self.card,**kw}).status_code,200)
    def test_persistence(self):
        from nexus.context_cards import cards
        self.assertEqual(cards(create_app(self.s).state.db)[0]["body"],self.card["body"])
        self.assertNotIn(self.card["body"],str(self.app.state.db.rows("SELECT * FROM audit")))
    def test_keywords(self):
        self.assertIn("soc",self.matches()[0]["reason"])
        self.assertFalse(self.matches("cooking"))
        self.change(always=True)
        self.assertEqual(len(self.matches("cooking")),1)
        self.change(always=True,paused=True)
        self.assertFalse(self.matches())
    def test_expiry(self):
        self.change(expires=date.today().isoformat())
        self.assertTrue(self.matches())
        self.change(expires=(date.today()-timedelta(days=1)).isoformat())
        self.assertFalse(self.matches())
        self.assertTrue(self.c.get(self.path).json()[0]["expired"])
    def test_delete(self):
        self.assertEqual(self.c.delete(self.path+"/1").status_code,200)
        self.assertFalse(self.matches())
        self.assertEqual(self.c.get(self.path).json(),[])
    def test_validation(self):
        for invalid in [dict(body=" "),dict(body="a"*401),dict(expires="bad"),dict(category="Invalid")]:
            self.assertEqual(self.c.post(self.path,json={**self.card,**invalid}).status_code,422)
        self.assertEqual(self.c.get(self.path,headers={"x-nexus-token":"invalid"}).status_code,403)
    @patch("nexus.providers.complete",return_value="OK")
    def test_consent(self,model):
        payload=dict(message=self.q,provider="groq",reviewed=[self.matches()[0]["key"]])
        self.assertEqual(self.c.post(self.chat,json=payload).status_code,403)
        model.assert_not_called()
        self.assertEqual(self.c.post(self.chat,json=dict(payload,cloud_consent=True)).status_code,200)
        self.assertIn(self.card["body"],model.call_args.args[2])
        self.assertEqual(self.c.post(self.chat,json=dict(message=self.q)).status_code,200)
        self.assertNotIn(self.card["body"],model.call_args.args[2])
    @patch("nexus.providers.complete")
    def test_stale(self,model):
        key=self.matches()[0]["key"]
        self.change(body="Updated")
        self.assertEqual(self.c.post(self.chat,json=dict(message=self.q,reviewed=[key])).status_code,409)
        model.assert_not_called()
