"""Local report schedules. No model, shell or interactive workflow invocation."""
from datetime import datetime, timedelta, timezone
from typing import Literal
import logging
from fastapi import HTTPException
from pydantic import Field
from . import personal, tools, automation
from .schemas import Strict
from .proactive import Clock
from .db import now

class Rule(Strict):
    name:str=Field(min_length=1,max_length=60)
    at:Clock
    repeat:Literal["daily","weekdays","weekends","weekly"]
    weekday:int=Field(default=0,ge=0,le=6,strict=True)
    condition:Literal["always","overdue","storage","memory"]
    checks:list[Literal["smart","tasks","pc","battery","network"]]=Field(min_length=1,max_length=4)
    task:str=Field(default="",max_length=160)
    workflow:int|None=Field(default=None,gt=0,le=2147483647,strict=True)

class Switch(Strict):
    enabled:bool=Field(strict=True)

def selected(rule):
    if "smart" in rule.checks:
        return {"always":["tasks","pc","battery"],"overdue":["tasks"],
                "storage":["pc"],"memory":["pc","battery"]}[rule.condition]
    return list(dict.fromkeys(rule.checks))

def eligible(rule,day):
    if rule.repeat=="weekly":
        return day.weekday()==rule.weekday
    return personal.scheduled({"repeat":rule.repeat},day)

def slot(rule,day):
    return datetime.fromisoformat(day.isoformat()+"T"+rule.at)

def due(rule,clock,last):
    local=clock.replace(tzinfo=None)
    for day in (local.date(),local.date()-timedelta(days=1)):
        if day.isoformat()>last and eligible(rule,day) and timedelta(0)<=local-slot(rule,day)<timedelta(minutes=10):
            return day.isoformat()
    return None

def next_slot(rule,clock,last):
    local=clock.replace(tzinfo=None)
    for i in range(8):
        day=local.date()+timedelta(days=i)
        if day.isoformat()>last and eligible(rule,day) and slot(rule,day)>local:
            return slot(rule,day).isoformat(timespec="minutes")
    return None

def evaluate(db,rule,clock):
    checks=selected(rule)
    lines=[]
    metrics=tools.metrics() if "pc" in checks or rule.condition in ("memory","storage") else None
    if "tasks" in checks or rule.condition=="overdue":
        counts=db.rows("""SELECT count(*) n, count(CASE WHEN julianday(due)<=julianday(?) THEN 1 END) late
          FROM tasks WHERE done=0""",(clock.astimezone(timezone.utc).isoformat(),))[0]
        if rule.condition=="overdue" and not counts["late"]:
            return "Skipped","No overdue tasks."
    if rule.condition=="memory" and metrics["ram_percent"]<90:
        return "Skipped","Memory use is below 90%."
    if rule.condition=="storage" and metrics["disk_free"]>=10*2**30:
        return "Skipped","At least 10 GiB of storage is free."
    for check in checks:
        if check=="tasks":
            lines.append(f"{counts['n']} open tasks, {counts['late']} overdue.")
        elif check=="pc":
            lines.append(f"CPU {metrics['cpu_percent']:.0f}% · RAM {metrics['ram_percent']:.0f}% · {metrics['disk_free']/2**30:.1f} GiB free.")
        elif check=="battery":
            lines.append(automation.battery())
        elif check=="network":
            active=sum(1 for r in tools.network() if r["up"] and "loopback" not in r["name"].lower())
            lines.append(f"Active interfaces excluding loopback: {active}.")
    return "Completed","\n".join(lines)

def execute(db,row,clock,day=None):
    rule=Rule.model_validate_json(row["body"])
    try:
        state,report=evaluate(db,rule,clock)
    except Exception:
        state,report="Failed","Local check unavailable. Check the PC and try Run now."
    with db.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        live=c.execute("SELECT * FROM jobs WHERE id=? AND enabled=1",(row["id"],)).fetchone()
        if not live or live["revision"]!=row["revision"] or (day and live["last_day"]>=day):
            return None
        if day:
            c.execute("UPDATE jobs SET last_day=? WHERE id=?",(day,row["id"]))
        if state=="Completed" and rule.task:
            if c.execute("SELECT 1 FROM tasks WHERE done=0 AND title=? COLLATE NOCASE",(rule.task,)).fetchone():
                report+="\nMatching task already open."
            else:
                c.execute("INSERT INTO tasks(title,created) VALUES(?,?)",(rule.task,now()))
                report+="\nFollow-up added to Tasks & reminders."
        source="Scheduled" if day else "Manual"
        c.execute("INSERT INTO job_runs(job_id,stamp,source,state,report) VALUES(?,?,?,?,?)",
                  (row["id"],now(),source,state,report))
        c.execute("DELETE FROM job_runs WHERE id NOT IN (SELECT id FROM job_runs ORDER BY id DESC LIMIT 100)")
        c.execute("INSERT INTO audit(action,outcome,created) VALUES(?,?,?)",("automation."+source.lower(),state,now()))
    return dict(state=state,report=report)

def tick(db,clock=None):
    clock=clock or personal.local_now()
    for row in db.rows("SELECT * FROM jobs WHERE enabled=1"):
        try:
            day=due(Rule.model_validate_json(row["body"]),clock,row["last_day"])
            if day:
                execute(db,row,clock,day)
        except Exception:
            logging.warning("Scheduled report %d could not run",row["id"])

def register(app,db):
    with db.connect() as c:
        c.executescript("""
          CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,body TEXT NOT NULL,
            enabled INTEGER DEFAULT 1,last_day TEXT DEFAULT '',revision INTEGER DEFAULT 1);
          CREATE TABLE IF NOT EXISTS job_runs(id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,stamp TEXT,source TEXT,state TEXT,report TEXT);
        """)
    def validate(rule):
        if len(set(rule.checks))!=len(rule.checks) or ("smart" in rule.checks and len(rule.checks)>1):
            raise HTTPException(422,"Choose Smart or individual checks.")
        if rule.workflow and not db.rows("SELECT id FROM workflows WHERE id=?",(rule.workflow,)):
            raise HTTPException(409,"Select an existing Windows workflow.")

    @app.get("/api/jobs")
    def listing():
        clock=personal.local_now()
        jobs=[]
        for row in db.rows("SELECT * FROM jobs ORDER BY id DESC"):
            rule=Rule.model_validate_json(row["body"])
            eta=None
            if row["enabled"]:
                eta="Due now" if due(rule,clock,row["last_day"]) else next_slot(rule,clock,row["last_day"])
            jobs.append(dict(id=row["id"],enabled=bool(row["enabled"]),rule=rule,steps=selected(rule),eta=eta))
        runs=db.rows("SELECT * FROM job_runs ORDER BY id DESC LIMIT 100")
        return dict(jobs=jobs,runs=runs)

    @app.post("/api/jobs/preview")
    def preview(rule:Rule):
        validate(rule)
        try:
            state,report=evaluate(db,rule,personal.local_now())
        except Exception:
            raise HTTPException(503,"One of the selected checks is unavailable.")
        return dict(state=state,report=report,steps=selected(rule))

    @app.post("/api/jobs",status_code=201)
    def create(rule:Rule):
        validate(rule)
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT count(*) FROM jobs").fetchone()[0]>=20:
                raise HTTPException(409,"Maximum of 20 automations.")
            if c.execute("SELECT 1 FROM jobs WHERE body=?",(rule.model_dump_json(),)).fetchone():
                raise HTTPException(409,"This automation already exists.")
            identity=c.execute("INSERT INTO jobs(body) VALUES(?)",(rule.model_dump_json(),)).lastrowid
        db.audit("automation.create","success")
        return {"id":identity}

    @app.patch("/api/jobs/{identity}")
    def change(identity:int,p:Switch):
        with db.connect() as c:
            if not c.execute("UPDATE jobs SET enabled=?,revision=revision+1 WHERE id=?",(p.enabled,identity)).rowcount:
                raise HTTPException(404,"Automation unavailable.")
        db.audit("automation.resume" if p.enabled else "automation.pause","success")
        return {"ok":True}

    @app.delete("/api/jobs/{identity}")
    def delete(identity:int):
        with db.connect() as c:
            if not c.execute("DELETE FROM jobs WHERE id=?",(identity,)).rowcount:
                raise HTTPException(404,"Automation unavailable.")
        db.audit("automation.delete","success")
        return {"ok":True}

    @app.post("/api/jobs/{identity}/run")
    def manual(identity:int):
        rows=db.rows("SELECT * FROM jobs WHERE id=? AND enabled=1",(identity,))
        result=execute(db,rows[0],personal.local_now()) if rows else None
        if not result:
            raise HTTPException(409,"Automation paused, changed or deleted.")
        return result
