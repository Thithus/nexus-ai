"""Read-only diagnostic snapshots and a local support queue."""
from collections import Counter
import time
import json
import os
from pathlib import Path
import socket
import subprocess
from threading import Lock
from typing import Literal
import httpx
from fastapi import HTTPException
from pydantic import Field
from . import desktop, tools
from .config import ROOT
from .db import now
from .schemas import Strict

class Request(Strict):
    kind: Literal["health","events","network","online","demo"]
    consent: bool=Field(default=False,strict=True)

class Ticket(Strict):
    title: str=Field(min_length=1,max_length=100)
    priority: Literal["Low","Normal","High"]="Normal"
    evidence: str=Field(default="",max_length=9000)

class Update(Strict):
    status: Literal["Open","Investigating","Resolved"]
    note: str=Field(min_length=1,max_length=1500)
    revision: int=Field(ge=0)

def events(channel):
    if channel not in ("System","Application","Security"):
        raise ValueError("Unknown channel")
    if os.name!="nt":
        return None
    exe=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        proc=subprocess.run([str(exe),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
                            "-File",str(ROOT/"scripts/events.ps1"),channel],
                           stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12,
                           creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        rows=json.loads(proc.stdout.decode("utf-8-sig"))
        if isinstance(rows,list) and all(isinstance(r,dict) and
                isinstance(r.get("id"),int) and {"source","at","record"}<=r.keys() for r in rows):
            return rows[:30]
    except (ValueError,OSError,subprocess.SubprocessError):
        pass
    return None

def review(demo=False):
    lines=["Practice case • synthetic data only" if demo else "Windows events • last 24 hours • times in UTC"]
    channels=("Security",) if demo else ("Security","System","Application")
    for name in channels:
        rows=([dict(id=4625,source="Training",at=f"09:0{i} UTC",record=100+i) for i in range(4)]
              if demo else events(name))
        if rows is None:
            lines.append(f"\n{name} unavailable. Check Event Viewer permissions or PowerShell policy. No conclusion possible.")
            continue
        lines.append(f"\n{name} · {len(rows)} matching records"+(" (limited to newest 30)" if len(rows)==30 else ""))
        if name=="Security":
            counts=Counter(r["id"] for r in rows)
            if counts[4625]:
                lines.append(f"Failed sign-ins (4625) · {counts[4625]}. Check the account, logon type and source in Event Viewer. Compare with expected activity and nearby successful sign-ins. Stale credentials can also cause failures.")
                if counts[4625]>=3:
                    lines.append("Multiple failures in this sample. They may involve different accounts. This alone does not establish an attack.")
            if counts[4740]:
                lines.append(f"Lockouts (4740) · {counts[4740]}. Confirm with the account owner and check saved credentials.")
            if counts[1102]:
                lines.append(f"Audit log cleared (1102) · {counts[1102]}. Verify authorized maintenance and escalate unexpected clearing.")
        elif rows:
            lines.append("Critical or error entries. Compare timestamps with the reported symptom and review the source in Event Viewer.")
        for r in rows[:6]:
            lines.append(f"{str(r['at'])[:24]} · {str(r['source'])[:64]} · ID {r['id']} · record {r['record']}")
        if len(rows)>6:
            lines.append("Showing six records. Review the remaining entries in Event Viewer.")
    return "\n".join(lines)+"\nFiltered sample only. Missing events do not rule out an incident."

def health():
    samples=[]
    for _ in range(3):
        samples.append(tools.metrics())
        time.sleep(0.4)
    lines=["Three short samples • CPU / RAM"]
    for m in samples:
        lines.append(f"{m['cpu_percent']}% / {m['ram_percent']}%")
    if all(m["ram_percent"]>=85 for m in samples):
        lines.append("Memory stayed above the 85% threshold. Compare Task Manager before and after closing an unused app. Do not end system processes.")
    if all(m["cpu_percent"]>=85 for m in samples):
        lines.append("CPU stayed high across this short window. Sort Task Manager by CPU and compare again after a minute.")
    return "\n".join(lines)+"\n\n"+desktop.report()

def network(online):
    adapters=tools.network()
    lines=["Network adapters • reported link speeds"]
    for a in adapters[:18]:
        speed=f"{a['speed_mbps']} Mbps" if a["speed_mbps"]>0 else "speed unknown"
        lines.append(f"{a['name'][:60]} · "+("up · "+speed if a["up"] else "down"))
    lines.append("Virtual adapters can be up without internet access. Check Wi-Fi or Ethernet in Windows settings.")
    if not online:
        return "\n".join(lines+["External connectivity was not tested."])
    try:
        socket.getaddrinfo("example.com",443,type=socket.SOCK_STREAM)
    except OSError:
        return "\n".join(lines+["Name resolution failed. Check your connection and Windows DNS settings, then retry."])
    lines.append("Name resolution succeeded for example.com (possibly cached).")
    try:
        with httpx.Client(trust_env=False,timeout=6,follow_redirects=False) as client:
            response=client.head("https://example.com/")
        lines.append(f"HTTPS responded with HTTP {response.status_code}. This confirms reachability to one site only.")
    except httpx.HTTPError:
        lines.append("HTTPS failed after resolution. Check your clock, proxy requirements or captive portal. Keep certificate validation enabled.")
    return "\n".join(lines)

def install(app,db):
    gate=Lock()
    db.run("""CREATE TABLE IF NOT EXISTS tickets(
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, priority TEXT, evidence TEXT,
        status TEXT, created TEXT, updated TEXT, revision INTEGER DEFAULT 0)""")
    db.run("""CREATE TABLE IF NOT EXISTS ticket_notes(
        id INTEGER PRIMARY KEY, ticket INTEGER REFERENCES tickets(id) ON DELETE CASCADE,
        status TEXT, note TEXT, created TEXT)""")

    @app.post("/api/diagnose")
    def diagnose(p:Request):
        if p.kind=="online" and not p.consent:
            db.audit("diagnose.online","denied")
            raise HTTPException(403,"Confirm the external connectivity check first.")
        if not gate.acquire(False):
            raise HTTPException(409,"A check is already running.")
        try:
            if p.kind=="health":
                report=health()
            elif p.kind in ("events","demo"):
                report=review(p.kind=="demo")
            else:
                report=network(p.kind=="online")
            db.audit("diagnose."+p.kind,"success")
            return {"report":now()+"\n"+report}
        finally:
            gate.release()

    @app.get("/api/tickets")
    def queue():
        return db.rows("SELECT id,title,priority,status,updated FROM tickets ORDER BY status='Resolved',updated DESC,id DESC")

    @app.get("/api/tickets/{tid}")
    def detail(tid:int):
        rows=db.rows("SELECT * FROM tickets WHERE id=?",(tid,))
        if not rows:
            raise HTTPException(404,"Ticket not found.")
        return dict(rows[0],notes=db.rows("SELECT * FROM ticket_notes WHERE ticket=? ORDER BY id",(tid,)))

    @app.post("/api/tickets",status_code=201)
    def create(p:Ticket):
        stamp=now()
        tid=db.run("INSERT INTO tickets(title,priority,evidence,status,created,updated) VALUES(?,?,?,'Open',?,?)",
                   (p.title,p.priority,p.evidence,stamp,stamp))
        db.audit("ticket.create","success")
        return detail(tid)

    @app.patch("/api/tickets/{tid}")
    def update(tid:int,p:Update):
        stamp=now()
        with db.connect() as c:
            result=c.execute("UPDATE tickets SET status=?,updated=?,revision=revision+1 WHERE id=? AND revision=?",
                             (p.status,stamp,tid,p.revision))
            if not result.rowcount:
                raise HTTPException(409,"Ticket changed. Copy your note and reopen the ticket.")
            c.execute("INSERT INTO ticket_notes(ticket,status,note,created) VALUES(?,?,?,?)",(tid,p.status,p.note,stamp))
        db.audit("ticket.update","success")
        return detail(tid)

    @app.delete("/api/tickets/{tid}")
    def delete(tid:int,revision:int):
        with db.connect() as c:
            if not c.execute("DELETE FROM tickets WHERE id=? AND revision=?",(tid,revision)).rowcount:
                raise HTTPException(409,"Ticket changed. Reopen it first.")
        db.audit("ticket.delete","success")
        return {"ok":True}
