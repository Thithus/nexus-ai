"""Short-lived local text extractor. Only the selected bytes arrive on stdin."""
from io import BytesIO
from zipfile import ZipFile
from xml.parsers import expat
import json
import sys

class Rejected(Exception):
    pass

def word(stream):
    with ZipFile(stream) as z:
        files=z.infolist()
        if len(files)>2000 or any(f.filename.lower().endswith("vbaproject.bin") for f in files):
            raise Rejected("Choose a standard DOCX without macros.")
        entry=z.getinfo("word/document.xml")
        if entry.file_size>8*1024**2:
            raise Rejected("Word document body exceeds 8 MiB. Split the document.")
        raw=z.read(entry)
    parser=expat.ParserCreate(namespace_separator="|")
    parts=[]
    lines=[]
    index=0
    def reject(*_):
        raise Rejected("Unsupported XML declaration.")
    def begin(tag,attrs):
        nonlocal index
        name=tag.split("|")[-1]
        if name=="p":
            index+=1
        elif name in ("tab","br","cr"):
            parts.append(" ")
        stack.append(name)
    def end(tag):
        if stack.pop()=="p":
            text=" ".join("".join(parts).split())
            if text:
                lines.append(f"[Paragraph {index}] {text}")
            parts.clear()
    def chars(value):
        if stack and stack[-1]=="t":
            parts.append(value)
    stack=[]
    parser.StartDoctypeDeclHandler=parser.ExternalEntityRefHandler=reject
    parser.StartElementHandler=begin
    parser.EndElementHandler=end
    parser.CharacterDataHandler=chars
    parser.Parse(raw,True)
    return lines,0

def pdf(stream):
    from pypdf import PdfReader
    doc=PdfReader(stream)
    if doc.is_encrypted:
        raise Rejected("Password-protected PDF. Export an unlocked copy first.")
    if len(doc.pages)>150:
        raise Rejected("Split the PDF into sections of 150 pages or fewer.")
    lines=[]
    skipped=size=0
    for number,page in enumerate(doc.pages,1):
        text=page.extract_text() or ""
        if not text.strip():
            skipped+=1
        for line in text.splitlines():
            if line.strip():
                row=f"[Page {number}] {line.strip()}"
                size+=len(row)
                if size>300000:
                    raise Rejected("Too much text. Split this PDF into smaller files.")
                lines.append(row)
    return lines,skipped

def extract(kind,data):
    if kind=="pdf":
        lines,skipped=pdf(BytesIO(data))
    else:
        lines,skipped=word(BytesIO(data))
    text="\n".join(lines).replace("\x00","")
    if not text.strip():
        raise Rejected("No readable text. Scans and images need OCR before import.")
    if len(text)>300000:
        raise Rejected("More than 300,000 characters. Split the document first.")
    return dict(content=text,skipped=skipped)

if __name__=="__main__":
    try:
        result=extract(sys.argv[1],sys.stdin.buffer.read())
    except Rejected as e:
        result={"error":str(e)}
    except Exception:
        result={"error":"Cannot read this document. Try a fresh PDF or DOCX export."}
    print(json.dumps(result,ensure_ascii=True))
