"""Host inventory and manually supplied guest snapshots. No remote execution."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
from typing import Literal
from fastapi import HTTPException
from fastapi.responses import FileResponse
from pydantic import Field,model_validator
from .config import ROOT
from .db import now
from .schemas import Strict
from . import tools

class Snapshot(Strict):
    format: Literal["nexus-linux-1"]
    captured: str=Field(max_length=40)
    uptime_s: int=Field(strict=True,ge=0,le=10**10)
    ram_mib: int=Field(strict=True,ge=1,le=10**9)
    available_mib: int=Field(strict=True,ge=0)
    root_mib: int=Field(strict=True,ge=1,le=10**12)
    free_mib: int=Field(strict=True,ge=0)
    services: dict[Literal["cron","ssh","systemd-journald","systemd-resolved"],
                   Literal["active","inactive","failed","missing","unknown"]]=Field(min_length=4,max_length=4)

    @model_validator(mode="after")
    def validate_snapshot(self):
        dt=datetime.fromisoformat(self.captured)
        if dt.tzinfo is None or dt.year<2000 or dt.year>2100:
            raise ValueError("Expected a timestamp with timezone.")
        self.captured=dt.astimezone(timezone.utc).isoformat(timespec="seconds")
        if self.available_mib>self.ram_mib or self.free_mib>self.root_mib:
            raise ValueError("Free resources exceed totals.")
        return self

class Import(Strict):
    alias:str=Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9 _.-]{0,39}$")
    snapshot:Snapshot

def inventory(exe=None):
    if exe is None:
        if os.name!="nt":
            return [],"Host inventory requires Windows. Guest imports still work."
        exe=Path(os.environ.get("ProgramW6432",r"C:\Program Files"))/"Oracle/VirtualBox/VBoxManage.exe"
    if not exe.is_file():
        return [],"VirtualBox was not found at its default location. Use a guest import or practice case."
    def read(kind):
        raw=subprocess.run([str(exe),"list",kind],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                           check=True,timeout=8,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).stdout
        found={}
        for line in raw.decode("utf-8",errors="replace").splitlines():
            if not line.strip():
                continue
            match=re.fullmatch(r'"(.*)"\s+\{([0-9a-fA-F-]{36})\}',line.strip())
            if not match:
                raise ValueError()
            found[match[2].lower()]=match[1][:100]
        return found
    try:
        registered=read("vms")
        running=read("runningvms")
        return [dict(name=name,running=k in running) for k,name in registered.items()],"Local VirtualBox inventory" if registered else "No registered VMs for this Windows account."
    except (OSError,ValueError,subprocess.SubprocessError):
        return [],"Could not read VirtualBox inventory. Check VirtualBox Manager and retry."

def report(sample,alias,previous=None,demo=False):
    s=sample
    lines=["PRACTICE • synthetic Ubuntu incident" if demo else "Imported Linux snapshot • "+alias,
           "Captured "+s.captured+" · uptime "+str(s.uptime_s//60)+" min",
           f"RAM available {s.available_mib} / {s.ram_mib} MiB",
           f"Root disk free {s.free_mib} / {s.root_mib} MiB"]
    if s.available_mib*100<15*s.ram_mib:
        lines.append("Low available memory (<15%). Compare with free -h before adding workloads.")
    if s.free_mib*10<s.root_mib:
        lines.append("Low root disk space (<10%). Check df -h / and review usage before cleanup.")
    for name,state in sorted(s.services.items()):
        msg=f"{name} · {state}"
        if state=="failed":
            msg+=f" — inspect systemctl status {name}.service locally."
        lines.append(msg)
    lines.append("Missing or inactive services may be intentional. Unknown means no usable reading.")
    if previous:
        lines.extend(["Compared with "+previous.captured,
                      f"Available RAM {s.available_mib-previous.available_mib:+d} MiB · free disk {s.free_mib-previous.free_mib:+d} MiB"])
        for k,v in s.services.items():
            if previous.services[k]!=v:
                lines.append(f"{k} changed from {previous.services[k]} to {v}")
    return "\n".join(lines)

def install(app,db):
    db.run("CREATE TABLE IF NOT EXISTS lab_samples(id INTEGER PRIMARY KEY AUTOINCREMENT,alias TEXT COLLATE NOCASE,captured TEXT,body TEXT,UNIQUE(alias,captured))")

    @app.get("/api/lab/collector")
    def collector():
        return FileResponse(ROOT/"ubuntu/nexus_snapshot.py",filename="nexus_snapshot.py",media_type="text/plain")

    @app.post("/api/lab/host")
    def host():
        vms,message=inventory()
        m=tools.metrics()
        db.audit("lab.inventory","checked")
        return {"vms":vms,"message":message,"available":round(m["ram_available"]/2**30,2),"at":now()}

    @app.get("/api/lab/demo")
    def demo():
        s=Snapshot(format="nexus-linux-1",captured=now(),uptime_s=7500,ram_mib=2048,
                   available_mib=560,root_mib=20480,free_mib=890,
                   services={"cron":"failed","ssh":"missing","systemd-journald":"active","systemd-resolved":"active"})
        return {"report":report(s,"",demo=True)}

    @app.get("/api/lab/history")
    def history():
        return db.rows("SELECT id,alias,captured FROM lab_samples ORDER BY captured DESC,id DESC")

    @app.get("/api/lab/sample/{sid}")
    def detail(sid:int):
        rows=db.rows("SELECT * FROM lab_samples WHERE id=?",(sid,))
        if not rows:
            raise HTTPException(404,"Snapshot no longer available.")
        r=rows[0]
        old=db.rows("SELECT body FROM lab_samples WHERE alias=? AND captured<? ORDER BY captured DESC LIMIT 1",(r["alias"],r["captured"]))
        prev=Snapshot.model_validate_json(old[0]["body"]) if old else None
        return {"id":sid,"report":report(Snapshot.model_validate_json(r["body"]),r["alias"],prev)}

    @app.post("/api/lab/import")
    def save(p:Import):
        s=p.snapshot
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT count(*) FROM lab_samples").fetchone()[0]>=100:
                raise HTTPException(409,"100 snapshots saved. Remove an old snapshot first.")
            q=c.execute("INSERT OR IGNORE INTO lab_samples(alias,captured,body) VALUES(?,?,?)",(p.alias,s.captured,s.model_dump_json()))
            if not q.rowcount:
                raise HTTPException(409,"This alias and timestamp are already saved. Open the snapshot from history.")
            sid=q.lastrowid
        db.audit("lab.import","success")
        return detail(sid)

    @app.delete("/api/lab/sample/{sid}")
    def remove(sid:int):
        db.run("DELETE FROM lab_samples WHERE id=?",(sid,))
        db.audit("lab.delete","success")
        return {"ok":True}
