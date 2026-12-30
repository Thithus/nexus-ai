import base64
from email.message import EmailMessage
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus.integrations import calendar

class Integrations(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app=create_app(Settings(data=Path(tmp.name)))
        self.client=TestClient(app,base_url="http://127.0.0.1:8765",headers={"X-Nexus-Token":app.state.token})
        self.addCleanup(self.client.close)
        self.path="/api/integrations/"
    def preview(self,raw,kind="calendar"):
        return self.client.post(self.path+"read",json=dict(kind=kind,data=base64.b64encode(raw).decode()))
    def test_mail(self):
        msg=EmailMessage()
        msg["Subject"]="வணக்கம்"
        msg.set_content("Please confirm attendance.")
        msg.add_alternative("<img src='https://example.org'>",subtype="html")
        msg.add_attachment(b"private",maintype="application",subtype="octet-stream",filename="test.bin")
        result=self.preview(msg.as_bytes(),"mail").json()
        self.assertEqual(result["subject"],"வணக்கம்")
        self.assertIn("confirm",result["body"])
        self.assertNotIn("img",str(result))
        self.assertNotIn("private",str(result))
    def test_malformed(self):
        self.assertEqual(self.preview(b"Content-Type: text/html\n\n<script>unsafe</script>","mail").status_code,422)
        self.assertEqual(self.preview(b"bad").status_code,422)
        self.assertEqual(self.client.post(self.path+"read",json={"kind":"mail","data":"x"*56004}).status_code,422)
        self.assertEqual(self.client.post(self.path+"tasks",headers={"X-Nexus-Token":"invalid"},json={}).status_code,403)
    def test_calendar(self):
        blob=b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:First\\, se\n cond\nDTSTART:20300101T003000Z\nBEGIN:VALARM\nSUMMARY:ignored\nEND:VALARM\nEND:VEVENT\nEND:VCALENDAR"
        result=self.preview(blob).json()
        self.assertEqual(result["events"][0]["title"],"First, second")
        self.assertEqual(result["events"][0]["due"],"2030-01-01T00:30:00+00:00")
        self.assertEqual(self.client.get("/api/tasks").json(),[])
    def test_skips(self):
        event="BEGIN:VEVENT\nSUMMARY:Test\nDTSTART;VALUE=DATE:20300101\n{}\nEND:VEVENT\n"
        data=calendar(("BEGIN:VCALENDAR\n"+"".join(event.format(s) for s in ("","RRULE:FREQ=DAILY","STATUS:CANCELLED","DTSTART:bad"))+"END:VCALENDAR").encode())
        self.assertEqual(data["skipped"],3)
        self.assertIn("09:00",data["events"][0]["label"])
    def test_duplicates(self):
        tasks=[dict(title="Call",due="2030-01-01T08:00:00+05:30"),dict(title="Call",due="2030-01-01T02:30:00Z")]
        self.assertEqual(self.client.post(self.path+"tasks",json=dict(tasks=tasks)).json(),dict(added=1,duplicates=1))
        self.assertEqual(self.client.post(self.path+"tasks",json=dict(tasks=tasks)).json()["added"],0)
        self.assertEqual(len(self.client.get("/api/tasks").json()),1)
    def test_invalid_batch(self):
        tasks=[dict(title="Call",due="2030-01-01T08:00:00Z"),dict(title="Bad")]
        self.assertEqual(self.client.post(self.path+"tasks",json=dict(tasks=tasks)).status_code,422)
        self.assertEqual(self.client.get("/api/tasks").json(),[])
