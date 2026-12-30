"""Desktop document import and local passage ranking."""
from collections import Counter
from pathlib import Path
import base64
import json
import re
import subprocess
import sys
import threading
from typing import Literal
import psutil
from fastapi import HTTPException
from pydantic import Field
from .schemas import Strict
from .db import now

class Upload(Strict):
    title:str=Field(min_length=1,max_length=180)
    data:str=Field(min_length=1,max_length=8388608)

class Query(Strict):
    mode:Literal["summary","ask","cards"]="summary"
    question:str=Field(default="",max_length=300)

def parse(kind,data):
    proc=subprocess.Popen([sys.executable,"-I",str(Path(__file__).with_name("extract.py")),kind],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    output=[]
    def exchange():
        try:
            output.append(proc.communicate(data)[0])
        except OSError:
            pass
    reader=threading.Thread(target=exchange,daemon=True)
    try:
        child=psutil.Process(proc.pid)
        reader.start()
        for _ in range(200):
            reader.join(.1)
            if not reader.is_alive():
                if output:
                    return json.loads(output[0])
                break
            try:
                if proc.poll() is None and child.memory_info().rss>320*1024**2:
                    break
            except psutil.NoSuchProcess:
                # The child may exit between poll and memory_info. Drain its reply.
                continue
    except (psutil.Error, ValueError, OSError):
        pass
    finally:
        if proc.poll() is None:
            proc.kill()
        if reader.ident is not None:
            reader.join(2)
        else:
            proc.communicate()
    raise HTTPException(422,"Document processing stopped. Try a smaller section or text export.")

STOP=set("the and from for how does did can you this with which that these what where explain why when who into your are has have about tell please was there their its will would could should more than is it of to on an in a me my do be as by or at".split())

def words(text):
    # Keep Tamil and Sinhala vowel signs attached to their base letters.
    return re.findall(r"[^\W_][\w\u0bbe-\u0bcd\u0bd7\u0dca-\u0ddf\u0df2\u0df3]*",text)

def terms(text):
    return [t for t in words(text.casefold()) if len(t)>1 and t not in STOP]

def analyze(text,q):
    passages=[]
    freq=Counter()
    for line_no,raw in enumerate(text.splitlines(),1):
        tag=re.match(r"^\[(Page|Paragraph) (\d+)\] ",raw)
        ref=tag[0].strip("[] ") if tag else f"Line {line_no}"
        line=raw[tag.end():] if tag else raw
        for sentence in re.split(r"(?<=[.!?。])\s+",line.strip()):
            for i in range(0,len(sentence),480):
                piece=sentence[i:i+480].strip()
                tokens=set(terms(piece))
                if not tokens:
                    continue
                freq.update(tokens)
                passages.append((line_no,ref,piece,tokens))
    query=set(terms(q.question))
    if q.mode=="ask" and not query:
        raise HTTPException(422,"Include a topic keyword such as DNS.")
    repeats=Counter(r[2] for r in passages)
    ranked=[]
    for idx,(line,ref,piece,tokens) in enumerate(passages):
        if q.mode=="ask":
            overlap=tokens & query
            if not overlap:
                continue
            score=sum(1+1/freq[t] for t in overlap)+min(len(piece),80)/200
        else:
            if len(piece)<14 or len(tokens)<3 or (piece.isupper() and len(tokens)>3):
                continue
            score=sum(min(freq[t],15) for t in tokens)/len(tokens)**.65
            score/=repeats[piece]
            score*=min(len(piece)/45,1)*(1.5 if piece.endswith((".","!","?")) else 1)
        ranked.append((-score,idx))
    chosen=[]
    seen=set()
    for _,idx in sorted(ranked):
        line,ref,piece,tokens=passages[idx]
        if piece.casefold() in seen:
            continue
        row=dict(line=line,ref=ref,text=piece)
        if q.mode=="cards":
            candidates=[w for w in words(piece) if w.casefold() in tokens and len(w)>2 and not w.isnumeric()]
            if len(tokens)<3 or not candidates:
                continue
            answer=max(candidates,key=lambda w:(w.isupper(),freq[w.casefold()],len(w)))
            row.update(answer=answer,prompt=re.sub(r"(?<!\w)"+re.escape(answer)+r"(?!\w)","____",piece,flags=re.I))
        chosen.append(row)
        seen.add(piece.casefold())
        if len(chosen)>={"summary":6,"ask":4,"cards":10}[q.mode]:
            break
    if q.mode=="summary":
        chosen.sort(key=lambda r:r["line"])
    return chosen

def install(app,db):
    lock=threading.Lock()
    @app.post("/api/import-file",status_code=201)
    def upload(p:Upload):
        if not p.title.lower().endswith((".pdf",".docx")) or re.search(r"[/\\\x00-\x1f]",p.title):
            raise HTTPException(422,"Select a PDF or DOCX.")
        try:
            data=base64.b64decode(p.data,validate=True)
        except ValueError:
            raise HTTPException(422,"Invalid file data.")
        if not lock.acquire(False):
            raise HTTPException(409,"Another document is importing. Try again shortly.")
        try:
            result=parse(p.title.rsplit(".",1)[1].lower(),data)
            if "error" in result:
                raise HTTPException(422,result["error"])
            did=db.run("INSERT INTO documents(title,content,created) VALUES(?,?,?)",(p.title,result["content"],now()))
            db.audit("document.extract","success")
            return dict(id=did,skipped=result["skipped"])
        finally:
            lock.release()

    @app.post("/api/documents/{did}/study")
    def study(did:int,p:Query):
        rows=db.rows("SELECT content FROM documents WHERE id=?",(did,))
        if not rows:
            raise HTTPException(404,"Document removed. Reopen the library.")
        return analyze(rows[0]["content"],p)
