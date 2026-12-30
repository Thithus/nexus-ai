import base64
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings
from nexus.study import analyze,Query
from pypdf import PdfWriter

def docx(xml):
    data=BytesIO()
    with ZipFile(data,"w") as z:
        z.writestr("word/document.xml",xml.encode())
    return data.getvalue()

class StudyTests(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        app=create_app(Settings(data=Path(d.name)))
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)

    def upload(self,data,name="test.pdf"):
        return self.c.post("/api/import-file",json=dict(title=name,data=base64.b64encode(data).decode()))

    def test_pdf(self):
        with patch("nexus.providers.complete") as provider:
            r=self.upload((Path(__file__).resolve().parents[1]/"Networking-practice.pdf").read_bytes())
            self.assertEqual(r.status_code,201,r.text)
            path="/api/documents/%s"%r.json()["id"]
            summary=self.c.post(path+"/study",json={}).json()
            self.assertIn("Page 1",[row["ref"] for row in summary])
            question=self.c.post(path+"/study",json=dict(mode="ask",question="What does DHCP do?")).json()
            self.assertEqual(question[0]["ref"],"Page 2")
            self.assertIn("assign",question[0]["text"])
            self.assertIn("DHCP",self.c.get(path).json()["content"].splitlines()[question[0]["line"]-1])
            self.c.delete(path)
            self.assertEqual(self.c.post(path+"/study",json={}).status_code,404)
            provider.assert_not_called()

    def test_word(self):
        xml='<w:document xmlns:w="urn:word"><w:body><w:p><w:r><w:t>Notes</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>தமிழ் கணினி தகவல்</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>'
        r=self.upload(docx(xml),"notes.docx")
        self.assertEqual(r.status_code,201)
        result=self.c.post("/api/documents/1/study",json=dict(mode="ask",question="கணினி")).json()
        self.assertEqual(result[0]["ref"],"Paragraph 2")

    def test_blank_locked(self):
        writer=PdfWriter()
        writer.add_blank_page(width=100,height=100)
        b=BytesIO()
        writer.write(b)
        self.assertIn("OCR",self.upload(b.getvalue()).text)
        writer.encrypt("demo")
        b=BytesIO()
        writer.write(b)
        self.assertIn("unlocked",self.upload(b.getvalue()).text)

    def test_reject(self):
        self.assertEqual(self.upload(b"bad","demo.doc").status_code,422)
        self.assertEqual(self.upload(b"bad").status_code,422)
        self.assertEqual(self.upload(docx('<!DOCTYPE root><root/>'),"demo.docx").status_code,422)
        self.assertFalse(self.c.get("/api/documents").json())

    def test_cards(self):
        text="DNS resolves domain names into IP addresses."
        card=analyze(text,Query(mode="cards"))[0]
        self.assertEqual(card["answer"],"DNS")
        self.assertIn("____",card["prompt"])
        self.assertFalse(analyze(text,Query(mode="ask",question="DHCP")))

    def test_auth(self):
        self.assertEqual(self.c.post("/api/import-file",headers={"x-nexus-token":"bad"},json={}).status_code,403)
        self.assertEqual(self.c.post("/api/documents",json={"content":"x"*70000,"title":"test.txt"}).status_code,413)
