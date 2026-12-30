"""Small, local, user-triggered sequences. No shell or model-generated steps."""
from datetime import datetime,timezone,timedelta
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time

from fastapi import HTTPException
from pydantic import Field,field_validator
import psutil

from . import tools,desktop
from .db import now
from .schemas import Strict

SETTINGS={
    "display settings":"ms-settings:display",
    "sound settings":"ms-settings:sound",
    "bluetooth settings":"ms-settings:bluetooth",
    "wi-fi settings":"ms-settings:network-wifi",
    "storage settings":"ms-settings:storagesense",
    "windows update":"ms-settings:windowsupdate",
    "windows settings":"ms-settings:"
}
FOLDERS={x.lower():x for x in desktop.FOLDERS}
TIMERS={f"{n} minute focus":n for n in (5,15,25,45,60)}
READS=("battery","pc status","open tasks")
GROUPS={"Apps":list(tools.COMMANDS),"Settings":list(SETTINGS),"Folders":list(FOLDERS),
        "Local checks":list(READS),"Focus reminders":list(TIMERS)}
ALLOWED={s for group in GROUPS.values() for s in group}
STARTERS={"Study mode":["notepad","calculator","25 minute focus"],
          "PC review":["pc status","battery","task manager"],
          "Daily check":["battery","pc status","open tasks"]}

class Steps(Strict):
    steps:list[str]=Field(min_length=1,max_length=5)
    @field_validator("steps")
    @classmethod
    def allowed(cls,v):
        if any(x not in ALLOWED for x in v) or len(set(v))!=len(v) or sum(x in TIMERS for x in v)>1:
            raise ValueError("Select distinct approved steps and at most one focus reminder.")
        return v

class Workflow(Steps):
    name:str=Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9 _-]{0,39}$")

class Approval(Strict):
    approval:str=Field(min_length=10,max_length=100)
    confirm:bool=Field(strict=True)

def battery():
    try:
        b=psutil.sensors_battery()
    except (AttributeError,OSError,NotImplementedError):
        b=None
    if not b:
        return "Battery reading unavailable."
    return f"Battery {b.percent:.0f}% · "+("plugged in" if b.power_plugged else "on battery")

def parse_open(text):
    parts=re.split(r"\s+(?:and then|then|and)\s+|\s*,\s*",text)
    out=[]
    for part in parts:
        part=re.sub(r"^(?:open |launch |show |check |start )?(?:my |the )?","",part)
        part=part.removesuffix(" folder")
        part={"wifi settings":"wi-fi settings","settings":"windows settings","explorer":"file explorer",
              "calc":"calculator","tasks":"open tasks","battery status":"battery"}.get(part,part)
        out.append(part)
    return out

class Runner:
    def __init__(self,db,prefs):
        self.db=db
        self.prefs=prefs
        self.pending={}
        self.guard=threading.Lock()
        self.running=threading.Lock()

    def check(self,steps):
        p=self.prefs()
        for step in steps:
            if step in tools.COMMANDS and not p.launch:
                raise HTTPException(403,"Enable approved Windows apps in Profile & settings and save permissions.")
            if step in SETTINGS or step in FOLDERS:
                if not p.shortcuts:
                    raise HTTPException(403,"Enable Windows shortcuts in Profile & settings and save permissions.")
            if step in FOLDERS:
                if FOLDERS[step] not in p.folders:
                    raise HTTPException(403,"Approve "+FOLDERS[step]+" in Profile & settings first.")
                path=Path.home()/FOLDERS[step]
                if not desktop.safe_entry(path) or not path.is_dir():
                    raise HTTPException(409,"Home folder unavailable or redirected. Open it manually in Explorer.")

    def preview(self,steps,scope="panel"):
        steps=Steps(steps=steps).steps
        try:
            self.check(steps)
        except HTTPException:
            self.db.audit("workflow.preview","denied")
            raise
        token=secrets.token_urlsafe(24)
        with self.guard:
            t=time.monotonic()
            self.pending={k:v for k,v in self.pending.items() if v[0]>t}
            if len(self.pending)>=32:
                self.pending.pop(next(iter(self.pending)))
            self.pending[token]=(t+90,scope,steps)
        names=[f"{i}. "+("Set reminder · " if x in TIMERS else "Read · " if x in READS else "Open · ")+x for i,x in enumerate(steps,1)]
        return {"approval":token,"confirm":"Run these steps locally?\n\n"+"\n".join(names)+"\n\nStops on the first error. Earlier steps remain in effect."}

    def perform(self,step):
        if step in tools.COMMANDS:
            return tools.launch_app(step,self.prefs().launch,True)
        if step in SETTINGS or step in FOLDERS:
            if os.name!="nt":
                raise RuntimeError("Windows only")
            target=SETTINGS[step] if step in SETTINGS else str(Path.home()/FOLDERS[step])
            os.startfile(target)
            return "Open request submitted."
        if step in TIMERS:
            due=datetime.now(timezone.utc)+timedelta(minutes=TIMERS[step])
            self.db.run("INSERT INTO tasks(title,due,created) VALUES(?,?,?)",
                        ("Focus session complete · "+step,due.isoformat(),now()))
            return "Reminder added for "+due.astimezone().strftime("%H:%M")+" in Tasks & reminders."
        if step=="battery":
            return battery()
        if step=="pc status":
            m=tools.metrics()
            return f"CPU {m['cpu_percent']}% · RAM {m['ram_percent']}% · free disk {m['disk_free']/2**30:.1f} GiB"
        if step=="open tasks":
            return desktop.briefing(self.db)
        raise ValueError("Invalid step")

    def execute(self,token,scope="panel"):
        with self.guard:
            item=self.pending.pop(token,None)
        if not item or item[0]<=time.monotonic() or item[1]!=scope:
            self.db.audit("workflow.run","denied")
            raise HTTPException(409,"Approval missing, expired or used. Preview again.")
        if not self.running.acquire(False):
            raise HTTPException(409,"Another workflow is running. Preview again later.")
        try:
            steps=item[2]
            try:
                self.check(steps)
            except HTTPException:
                self.db.audit("workflow.run","denied")
                raise
            log=[]
            for step in steps:
                try:
                    self.check([step])
                    message=self.perform(step)
                except (RuntimeError,ValueError,HTTPException,OSError,psutil.Error):
                    self.db.audit("workflow."+step,"failed")
                    log.append("Stopped at "+step+". Check Windows availability and permissions. Remaining steps skipped.")
                    break
                self.db.audit("workflow."+step,"success")
                log.append(step+" · "+message)
            return "\n".join(log)
        finally:
            self.running.release()

    def saved(self):
        return [dict(id=r["id"],name=r["name"],steps=json.loads(r["steps"])) for r in
                self.db.rows("SELECT * FROM workflows ORDER BY name")]

    def chat(self,cid,p):
        scope=(cid,p.message)
        if p.approval:
            if not p.confirm_action:
                raise HTTPException(403,"Confirmation required.")
            return self.execute(p.approval,scope)
        key=re.sub(r"^(?:please |could you |can you )+",""," ".join(p.message.lower().split())).rstrip("?.!")
        if key in ("/battery","battery status","check my battery","how much battery do i have","show my battery status"):
            return battery()
        if key in ("/workflows","list my workflows","show my workflows"):
            return "\n".join(name+" · "+", ".join(steps) for name,steps in
                            [*STARTERS.items(),*((r["name"],r["steps"]) for r in self.saved())])
        if key.startswith(("open ","launch ","/open ")):
            steps=parse_open(key.removeprefix("/"))
            if len(steps)==1 and steps[0] in tools.COMMANDS and desktop.propose(p.message):
                return None
        elif key.startswith(("run ","/run ","start ")):
            name=key.split(" ",1)[1].removeprefix("workflow ")
            choices={k.lower():v for k,v in STARTERS.items()}
            choices.update({r["name"].lower():r["steps"] for r in self.saved()})
            steps=choices.get(name,[name] if name in TIMERS else [])
        else:
            return None
        if (not steps or len(steps)>5 or len(steps)!=len(set(steps)) or
            any(x not in ALLOWED for x in steps) or sum(x in TIMERS for x in steps)>1):
            return "No steps ran. Choose an approved shortcut in Windows control or type /workflows."
        if p.confirm_action:
            raise HTTPException(409,"Preview this workflow again before running it.")
        return self.preview(steps,scope)

def install(app,db,prefs):
    db.run("CREATE TABLE IF NOT EXISTS workflows(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT UNIQUE COLLATE NOCASE,steps TEXT)")
    runner=Runner(db,prefs)
    @app.get("/api/control")
    def catalog():
        return dict(groups=GROUPS,starters=STARTERS,saved=runner.saved())
    @app.post("/api/control/save",status_code=201)
    def save(p:Workflow):
        if p.name.lower() in {k.lower() for k in STARTERS}|set(TIMERS) or p.name.lower().startswith("workflow "):
            raise HTTPException(409,"Choose another name.")
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT count(*) FROM workflows").fetchone()[0]>=40:
                raise HTTPException(409,"Limit of 40 saved workflows reached.")
            result=c.execute("INSERT OR IGNORE INTO workflows(name,steps) VALUES(?,?)",(p.name,json.dumps(p.steps)))
            if not result.rowcount:
                raise HTTPException(409,"Name already used.")
        db.audit("workflow.save","success")
        return {"ok":True}
    @app.delete("/api/control/saved/{wid}")
    def remove(wid:int):
        db.run("DELETE FROM workflows WHERE id=?",(wid,))
        db.audit("workflow.delete","success")
        return {"ok":True}
    @app.post("/api/control/preview")
    def preview(p:Steps):
        return runner.preview(p.steps)
    @app.post("/api/control/run")
    def execute(p:Approval):
        if not p.confirm:
            raise HTTPException(403,"Confirmation required.")
        return {"result":runner.execute(p.approval)}
    return runner
