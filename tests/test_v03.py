import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus import providers

class V03(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.s=Settings(data=Path(self.temp.name),cloud=True,groq_key="mock",groq_free_confirmed=True)
        self.app=create_app(self.s)
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":self.app.state.token})
        self.id=self.c.post("/api/conversations",json={}).json()["id"]
        self.url=f"/api/conversations/{self.id}/chat"
    def tearDown(self):
        self.c.close()
        self.temp.cleanup()
    def ask(self,message,**kwargs):
        return self.c.post(self.url,json={"message":message,"provider":"groq",**kwargs})
    def test_default_denied(self):
        with patch("nexus.providers.complete") as model:
            self.assertEqual(self.ask("Explain DHCP").status_code,403)
            model.assert_not_called()
    def test_free_confirmed(self):
        self.assertFalse(providers.available(Settings(data=self.s.data,cloud=True,groq_key="mock"))["groq"]["configured"])
    def test_offline_routing(self):
        with patch("nexus.providers.complete") as model:
            for message in ["Please show my computer status","Could you check my network adapters?","List my pending tasks"]:
                self.assertEqual(self.ask(message).json()["provider"],"tool")
            self.assertEqual(self.c.post(self.url,json={"message":"Explain DHCP","provider":"offline"}).status_code,400)
            model.assert_not_called()
    def test_context_and_history(self):
        self.c.post("/api/documents",json={"title":"dns.txt","content":"DNS PRIVATE_MARKER"})
        with patch("nexus.providers.complete",return_value="Answer") as model:
            self.ask("Explain DNS",cloud_consent=True)
            args=model.call_args.args
            self.assertNotIn("PRIVATE_MARKER",args[2])
            self.assertEqual(len(args[3]),1)
            self.ask("Explain DNS more",cloud_consent=True,cloud_history=True,cloud_context=True)
            args=model.call_args.args
            self.assertIn("PRIVATE_MARKER",args[2])
            self.assertEqual(len(args[3]),3)
            self.ask("Explain DNS again",cloud_consent=True)
            self.assertNotIn("PRIVATE_MARKER",model.call_args.args[2])
            self.assertEqual(len(model.call_args.args[3]),1)
    def test_attempt_limit(self):
        with patch("nexus.providers.complete",return_value="ok") as model:
            for i in range(6):
                self.assertEqual(self.ask("Explain DHCP",cloud_consent=True).status_code,200)
            self.assertEqual(self.ask("Explain DHCP",cloud_consent=True).status_code,429)
            self.assertEqual(model.call_count,6)
    def test_groq_http_adapter(self):
        real=httpx.Client
        def handler(req):
            self.assertEqual(str(req.url),"https://api.groq.com/openai/v1/chat/completions")
            self.assertEqual(req.headers["authorization"],"Bearer mock")
            payload=json.loads(req.content)
            self.assertEqual(payload["model"],"openai/gpt-oss-20b")
            self.assertNotIn("tools",payload)
            return httpx.Response(200,json={"choices":[{"message":{"content":"hello"}}]})
        with patch("nexus.providers.httpx.Client",side_effect=lambda **kw:real(transport=httpx.MockTransport(handler),**kw)):
            self.assertEqual(providers.complete(self.s,"groq","system",[{"role":"user","content":"hi"}]),"hello")
    def test_rate_limit_error(self):
        real=httpx.Client
        with patch("nexus.providers.httpx.Client",side_effect=lambda **kw:real(transport=httpx.MockTransport(lambda r:httpx.Response(429)),**kw)):
            with self.assertRaisesRegex(providers.ProviderError,"rate limit"):
                providers.complete(self.s,"groq","system",[{"role":"user","content":"hi"}])
    def test_no_cross_provider_history(self):
        with patch("nexus.providers.complete",return_value="local answer") as model:
            self.c.post(self.url,json={"provider":"local","message":"PRIVATE LOCAL"})
            self.ask("Explain DHCP",cloud_consent=True,cloud_history=True)
            self.assertEqual(len(model.call_args.args[3]),1)
