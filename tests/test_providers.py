import unittest
from unittest.mock import patch
from pathlib import Path
import httpx
from nexus.config import Settings
from nexus.providers import complete,ProviderError

class AdapterTests(unittest.TestCase):
    def call(self,provider,response,check):
        settings=Settings(data=Path("."),cloud=True,openai_key="mock",openai_model="mock",anthropic_key="mock",anthropic_model="mock")
        real=httpx.Client
        def handler(request):
            check(request)
            return httpx.Response(200,json=response)
        with patch("nexus.providers.httpx.Client",side_effect=lambda **kwargs:real(transport=httpx.MockTransport(handler),**kwargs)):
            return complete(settings,provider,"system",[{"role":"user","content":"hi"}])
    def test_ollama(self):
        def check(r):
            import json
            self.assertEqual(str(r.url),"http://127.0.0.1:11434/api/chat")
            body=json.loads(r.content)
            self.assertFalse(body["stream"])
            self.assertEqual(body["keep_alive"],"0s")
        self.assertEqual(self.call("local",{"message":{"content":"local reply"}},check),"local reply")
    def test_openai(self):
        def check(r):
            self.assertEqual(str(r.url),"https://api.openai.com/v1/chat/completions")
            self.assertEqual(r.headers["Authorization"],"Bearer mock")
        self.assertEqual(self.call("openai",{"choices":[{"message":{"content":"cloud reply"}}]},check),"cloud reply")
    def test_anthropic(self):
        def check(r):
            self.assertEqual(str(r.url),"https://api.anthropic.com/v1/messages")
            self.assertEqual(r.headers["x-api-key"],"mock")
        self.assertEqual(self.call("anthropic",{"content":[{"type":"text","text":"cloud reply"}]},check),"cloud reply")
    def test_disabled(self):
        with self.assertRaises(ProviderError):
            complete(Settings(data=Path(".")),"openai","sys",[])
