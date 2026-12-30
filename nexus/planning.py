"""Plan drafts consist of text only. Only a reviewed batch can create tasks."""
from datetime import datetime,timedelta,timezone
from typing import Literal
from pydantic import Field,field_validator
from fastapi import HTTPException
from .schemas import Strict,Task
from .db import now

STYLES={
    "normal":"Answer directly. For follow-ups use only the supplied context. Ask a short clarification if the reference is ambiguous.",
    "tutor":"Teach a beginner in the user's language. Give an intuitive explanation, a worked example, a common mistake and a short practice question. Adapt to earlier answers when supplied.",
    "plan":"Build a realistic action plan. Return 3 to 8 numbered steps, one per line. Keep each under 180 characters. Each should specify an action and a verifiable outcome. Prefer free tools. Do not claim to schedule anything.",
    "troubleshoot":"Separate observed facts from possible causes. Suggest low-risk diagnostic checks in order. Include expected outcomes and how to interpret them. Do not claim to have inspected or changed a device."
}

def reserve(db):
    """All enabled Groq clients use the same attempt ledger."""
    instant=datetime.now(timezone.utc)
    day=instant.date().isoformat()
    minute=(instant-timedelta(minutes=1)).isoformat(timespec="seconds")
    with db.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        daily=c.execute("SELECT COUNT(*) FROM audit WHERE action='groq.attempt' AND created>=?",(day,)).fetchone()[0]
        recent=c.execute("SELECT COUNT(*) FROM audit WHERE action='groq.attempt' AND created>=?",(minute,)).fetchone()[0]
        if daily>=40 or recent>=6:
            raise HTTPException(429,"NEXUS request limit reached (40/day UTC, 6/minute). Try later or use offline tools.")
        c.execute("INSERT INTO audit(action,outcome,created) VALUES('groq.attempt','submitted',?)",(now(),))

class Batch(Strict):
    key:str=Field(pattern=r"^[a-f0-9]{32}$")
    tasks:list[Task]=Field(min_length=1,max_length=10)
    confirm:bool=Field(strict=True)
    @field_validator("confirm")
    @classmethod
    def confirmed(cls,v):
        if not v:
            raise ValueError("Confirmation required.")
        return v
    @field_validator("tasks")
    @classmethod
    def different(cls,v):
        if len({t.title.casefold() for t in v})!=len(v):
            raise ValueError("Use distinct step names.")
        return v

def install(app,db):
    db.run("CREATE TABLE IF NOT EXISTS plan_batches(batch TEXT PRIMARY KEY,created TEXT)")
    @app.post("/api/plans")
    def save(p:Batch):
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if not c.execute("INSERT OR IGNORE INTO plan_batches VALUES(?,?)",(p.key,now())).rowcount:
                raise HTTPException(409,"This batch was already saved. Review Tasks & reminders.")
            existing={r[0].casefold() for r in c.execute("SELECT title FROM tasks WHERE done=0")}
            if any(t.title.casefold() in existing for t in p.tasks):
                raise HTTPException(409,"A title already exists in open tasks. Rename or remove that step. Nothing saved.")
            c.executemany("INSERT INTO tasks(title,due,created) VALUES(?,?,?)",
                          [(t.title,t.due.isoformat() if t.due else None,now()) for t in p.tasks])
            c.execute("INSERT INTO audit(action,outcome,created) VALUES('plan.save','success',?)",(now(),))
        return {"count":len(p.tasks)}
