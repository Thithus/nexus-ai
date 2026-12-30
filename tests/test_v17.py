import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from fastapi import HTTPException
from nexus.app import create_app
from nexus.config import Settings
from nexus import azure_view as az

SID="12345678-0000-4000-a000-000000000001"
INFO=dict(id=SID,name="Sample private subscription",tenant="00000000-0000-4000-a000-000000000002",state="Enabled",cloud="AzureCloud")

class AzureTests(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.app=create_app(Settings(data=Path(d.name)))
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.addCleanup(self.c.close)
        self.path="/api/azure/review"
        mock=patch("nexus.azure_view.run_cli",return_value=INFO)
        self.cli=mock.start()
        self.addCleanup(mock.stop)

    def send(self,action,**kw):
        return self.c.post(self.path,json=dict(action=action,**kw))

    def check(self):
        result=self.send("account",consent=True)
        self.assertNotIn(SID,result.text)
        return result.json()["approval"]

    def test_demo(self):
        r=self.send("demo").json()
        self.assertTrue(r["demo"])
        self.assertEqual((r["total"],r["groups"],len(r["regions"])),(7,2,2))
        self.cli.assert_not_called()

    def test_boundaries(self):
        self.assertEqual(self.c.post(self.path,headers={"x-nexus-token":"bad"},json={"action":"demo"}).status_code,403)
        self.assertEqual(self.send("account").status_code,403)
        self.assertEqual(self.send("account",consent="true").status_code,422)
        self.assertEqual(self.send("inventory",consent=True,approval="fake").status_code,409)
        self.assertEqual(self.send("account",consent=True,command="custom").status_code,422)
        self.cli.assert_not_called()

    def test_account_switch(self):
        key=self.check()
        self.cli.return_value=dict(INFO,id="12345678-0000-4000-a000-000000000009")
        self.assertEqual(self.send("inventory",consent=True,approval=key).status_code,409)
        self.assertEqual(self.cli.call_count,2)

    def test_expired(self):
        with patch("nexus.azure_view.monotonic",side_effect=[1,122]):
            key=self.check()
            self.assertEqual(self.send("inventory",consent=True,approval=key).status_code,409)
        self.assertEqual(self.cli.call_count,1)

    def test_live(self):
        key=self.check()
        self.cli.side_effect=[INFO,[dict(kind="Microsoft.Compute/disks",group="PrivateGroup",location="eastus",name="SecretName")]]
        r=self.send("inventory",consent=True,approval=key)
        self.assertEqual(r.json()["total"],1)
        self.assertFalse(r.json()["demo"])
        self.cli.assert_called_with(SID)
        audit=str(self.app.state.db.rows("SELECT * FROM audit"))
        for private in [SID,"PrivateGroup","SecretName",INFO["name"],key]:
            self.assertNotIn(private,r.text+audit)
        self.assertEqual(self.send("inventory",consent=True,approval=key).status_code,409)

    def test_disabled(self):
        self.cli.return_value=dict(INFO,state="Disabled")
        self.assertEqual(self.send("account",consent=True).status_code,409)

    def test_empty(self):
        self.assertEqual(az.summarize([],False)["groups"],0)
        with self.assertRaises(HTTPException):
            az.summarize([{}],False)

class CLI(TestCase):
    @patch("nexus.azure_view.locate",return_value=Path("/tmp/az.cmd"))
    @patch("nexus.azure_view.subprocess.run")
    def test_calls(self,run,locate):
        run.return_value.stdout=json.dumps(INFO).encode()
        self.assertEqual(az.account()[0],SID)
        self.assertEqual(run.call_args.args[0][1:3],["account","show"])
        az.run_cli(SID)
        self.assertEqual(run.call_args.args[0][1:5],["resource","list","--subscription",SID])
        self.assertFalse(run.call_args.kwargs.get("shell"))
        self.assertNotIn("NEXUS_GROQ_KEY",run.call_args.kwargs["env"])
        with self.assertRaises(ValueError):
            az.run_cli("invalid")
        self.assertEqual(run.call_count,2)
