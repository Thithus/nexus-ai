"""Local defensive review of a single Windows Security log sample."""
from collections import Counter, defaultdict, deque
import csv
from datetime import datetime, timezone, timedelta
import io
import json
import os
from pathlib import Path
import re
import subprocess
from threading import Lock
from typing import Literal
from fastapi import HTTPException
from pydantic import Field
from .config import ROOT
from .schemas import Strict

NAMES={"4624":"Successful sign-in","4625":"Failed sign-in","4740":"Account lockout","1102":"Audit log cleared"}
HEADER="record,at,event,account,source,type"
CASES={
    "alpha":("Case A · Service desk escalation",["4625","4625","4625","4624"],
        "High","Three failures preceded a successful sign-in in the same group. Verify the session with the account owner. A password typo remains possible."),
    "beta":("Case B · Morning sign-ins",["4625","4624","4625","4624"],
        "Low","The sample shows separate retries. Check context before closing. This small sample cannot establish that activity was safe."),
    "gamma":("Case C · Access issue",["4625","4625","4625","4740"],
        "Medium","The account locked and repeated failures need review. Check saved credentials and confirm the user's account status."),
    "delta":("Case D · Maintenance window",["4624","1102"],
        "High","The audit log was cleared. Check the change record and independent logs. Timing alone cannot identify the actor.")}
LEVELS=["Low","Medium","High"]

class Analyze(Strict):
    mode:Literal["alpha","beta","gamma","delta","csv","windows"]
    data:str=Field(default="",max_length=50000)
    consent:bool=Field(default=False,strict=True)
    priority:Literal["Low","Medium","High"]|None=None

def sample(mode):
    rows=[]
    for i,event in enumerate(CASES[mode][1]):
        key="2" if mode=="beta" and i>=2 else "1"
        rows.append(dict(record=str(901+i),at=f"2026-12-17T03:0{i}:00Z",event=event,
                         account="U"+key if event!="1102" else "-",
                         source="S"+key if event.startswith("46") else "-",
                         type="3" if event.startswith("46") else ""))
    return rows

def read_windows():
    if os.name!="nt":
        raise HTTPException(409,"The live check requires Windows. Try a practice case.")
    exe=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        p=subprocess.run([str(exe),"-NoProfile","-NonInteractive","-File",str(ROOT/"scripts/signins.ps1")],
                         stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=20,
                         creationflags=subprocess.CREATE_NO_WINDOW)
        data=json.loads(p.stdout.decode("utf-8-sig"))
        if isinstance(data,list):
            return data
    except (OSError,ValueError,subprocess.SubprocessError):
        pass
    raise HTTPException(503,"Security log unavailable. Check read permissions and PowerShell policy. Use practice data instead of changing permissions.")

def read_csv(text):
    try:
        reader=csv.DictReader(io.StringIO(text.lstrip("\ufeff")),strict=True)
        if reader.fieldnames!=HEADER.split(","):
            raise HTTPException(422,"Expected CSV header: "+HEADER)
        rows=list(reader)
        if not rows:
            raise HTTPException(422,"CSV has no events.")
        return rows
    except csv.Error:
        raise HTTPException(422,"Cannot parse CSV. Use the included sample format.")

def normalize(rows):
    if len(rows)>200:
        raise HTTPException(422,"Use at most 200 events from one computer.")
    seen=set()
    result=[]
    for i,row in enumerate(rows,1):
        try:
            if not isinstance(row,dict) or set(row)!=set(HEADER.split(",")):
                raise ValueError()
            r={k:v.strip() for k,v in row.items()}
            if (not re.fullmatch("[0-9]{1,19}",r["record"]) or int(r["record"]) in seen
                or r["event"] not in NAMES or not re.fullmatch("U[0-9]{1,6}|-",r["account"])
                or not re.fullmatch("S[0-9]{1,6}|-",r["source"]) or not re.fullmatch("[0-9]{0,3}",r["type"])):
                raise ValueError()
            seen.add(int(r["record"]))
            dt=datetime.fromisoformat(r["at"].replace("Z","+00:00"))
            if dt.tzinfo is None:
                raise ValueError()
            r["at"]=dt.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00","Z")
            r["label"]=NAMES[r["event"]]
            result.append(r)
        except (ValueError,AttributeError,OverflowError):
            raise HTTPException(422,f"Check event row {i}. Use unique record numbers, timezone-aware dates and U1 / S1 aliases or a dash.")
    return sorted(result,key=lambda r:(r["at"],int(r["record"])))

def review(rows):
    timeline=normalize(rows)
    recent=defaultdict(deque)
    findings=[]
    missing=0
    def flag(priority,title,records,step):
        findings.append(dict(priority=priority,title=title,records=[r["record"] for r in records],step=step))
    for r in timeline:
        event=r["event"]
        if event=="1102":
            flag("High","Security audit log cleared",[r],"Confirm authorized maintenance and preserve independent audit records.")
        elif event=="4740":
            flag("Medium","Account lockout",[r],"Verify the account and review stale credentials or repeated retries.")
        elif "-" in (r["account"],r["source"]) or not r["type"]:
            missing+=1
        else:
            group=(r["account"],r["source"],r["type"])
            window=recent[group]
            at=datetime.fromisoformat(r["at"])
            while window and at-datetime.fromisoformat(window[0]["at"])>timedelta(minutes=10):
                window.popleft()
            if event=="4625":
                window.append(r)
                if len(window)==3:
                    flag("Medium","Repeated sign-in failures",window,"Check whether the owner or a saved credential explains these attempts.")
            elif event=="4624":
                if len(window)>=3:
                    flag("High","Success after repeated failures",[*list(window)[-3:],r],"Validate the successful session through a trusted channel. Escalate unexpected access.")
                window.clear()
    findings.sort(key=lambda f:-LEVELS.index(f["priority"]))
    return dict(timeline=timeline,findings=findings,counts=Counter(r["event"] for r in timeline),
                missing=missing,priority=findings[0]["priority"] if findings else ("Low" if timeline and not missing else "Unrated"))

def install(app,db):
    lock=Lock()
    @app.get("/api/soc/cases")
    def cases():
        return [dict(id=k,title=v[0],events=normalize(sample(k))) for k,v in CASES.items()]

    @app.post("/api/soc/review")
    def run(p:Analyze):
        if p.mode=="windows":
            if not p.consent:
                raise HTTPException(403,"Confirm this read-only check first.")
            if not lock.acquire(False):
                raise HTTPException(409,"Another check is running.")
            try:
                rows=read_windows()
            finally:
                lock.release()
            source="Windows Security · last 24 hours · newest 200 matching records"
        elif p.mode=="csv":
            rows=read_csv(p.data)
            source="Imported CSV · supplied sample only"
        else:
            rows=sample(p.mode)
            source="Synthetic practice · "+CASES[p.mode][0]
        result=review(rows)
        result.update(source=source,created=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        if p.mode in CASES:
            if not p.priority:
                raise HTTPException(422,"Choose a priority to compare with the practice key.")
            result.update(feedback=CASES[p.mode][3],choice=p.priority)
        db.audit("soc.review."+p.mode,"success")
        return result
