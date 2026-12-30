"""Fixed desktop lookups. Never accepts free-form speech or invokes chat."""
from typing import Literal
from pydantic import Field
from . import tools, automation
from .schemas import Strict
from datetime import datetime

class Lookup(Strict):
    topic: Literal["tasks","pc","memory","disk","network","battery","brief"]
    index: int = Field(default=0,ge=0,le=99,strict=True)

def answer(db,request):
    topic=request.topic
    if topic=="battery":
        return automation.battery()
    if topic=="network":
        active=[r["name"] for r in tools.network() if r["up"] and "loopback" not in r["name"].lower()]
        return ("Active interfaces: "+", ".join(active[:4])+".") if active else "No active non-loopback interfaces detected."
    if topic in ("tasks","brief"):
        count=db.rows("SELECT count(*) AS n FROM tasks WHERE done=0")[0]["n"]
        prefix=datetime.now().strftime("Today is %A, %d %B. ") if topic=="brief" else ""
        if not count:
            return prefix+"You have no open tasks."
        index=request.index
        rows=db.rows("SELECT title,due FROM tasks WHERE done=0 ORDER BY COALESCE(due,'9999'),id DESC LIMIT 1 OFFSET ?",(index,))
        if not rows:
            return "No more open tasks."
        row=rows[0]
        due=datetime.fromisoformat(row["due"]).astimezone().strftime(", due %d %B at %H:%M") if row["due"] else ""
        return prefix+f"Open task {index+1} of {count}. "+row["title"]+due+"."
    data=tools.metrics()
    ram=f"Memory is {data['ram_percent']:.0f} percent used, with {data['ram_available']/2**30:.1f} GiB available."
    disk=f"Free storage is {data['disk_free']/2**30:.1f} GiB."
    if topic=="memory":
        return ram
    if topic=="disk":
        return disk
    return f"CPU usage is {data['cpu_percent']:.0f} percent. "+ram+" "+disk

def register(app,db):
    @app.post("/api/voice/lookup")
    def lookup(request:Lookup):
        result=answer(db,request)
        db.audit("voice."+request.topic,"success")
        return {"answer":result}
