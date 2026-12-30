"""Local recurring tasks and live reminders, with no model or OS actions."""
from datetime import datetime, timezone
from hashlib import sha256
import logging
from typing import Literal, Annotated
from fastapi import HTTPException
from pydantic import Field
from . import personal
from .schemas import Strict
from .db import now

Clock = Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]

class Options(Strict):
    briefing: bool = False
    at: Clock = "08:00"
    lead: Literal[0,15,30,60,120,1440] = 0
    quiet: bool = False
    start: Clock = "22:00"
    end: Clock = "07:00"

class Action(Strict):
    key: str = Field(pattern="^[a-f0-9]{64}$")
    action: Literal["snooze","dismiss"]

def muted(cfg, time):
    if not cfg.quiet or cfg.start == cfg.end:
        return False
    if cfg.start < cfg.end:
        return cfg.start <= time < cfg.end
    return time >= cfg.start or time < cfg.end

def options(db):
    rows=db.rows("SELECT body FROM alert_options WHERE id=1")
    return Options.model_validate_json(rows[0]["body"]) if rows else Options()

def tick(db, clock=None):
    clock=clock or personal.local_now()
    day=clock.date()
    date=day.isoformat()
    rules=db.rows("SELECT * FROM task_rules WHERE enabled=1 AND last_day<?",(date,))
    for rule in rules:
        if not personal.scheduled(rule,day):
            continue
        # Compute each deadline using Windows local time on the scheduled date.
        due=datetime.fromisoformat(date+"T"+rule["at"]).astimezone(timezone.utc).isoformat()
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if not c.execute("UPDATE task_rules SET last_day=? WHERE id=? AND enabled=1 AND last_day<?",
                             (date,rule["id"],date)).rowcount:
                continue
            if c.execute("SELECT 1 FROM tasks WHERE title=? COLLATE NOCASE AND due=?",(rule["title"],due)).fetchone():
                continue
            c.execute("INSERT INTO tasks(title,due,created) VALUES(?,?,?)",(rule["title"],due,now()))
            c.execute("INSERT INTO audit(action,outcome,created) VALUES('schedule.task','success',?)",(now(),))

def worker(db,stop):
    while not stop.is_set():
        try:
            tick(db)
        except Exception:
            logging.exception("Recurring task check failed. Retrying in 30 seconds.")
        try:
            from . import jobs
            jobs.tick(db)
        except Exception:
            logging.exception("Automation check failed.")
        stop.wait(30)

def feed(db, enabled, clock=None):
    clock=clock or personal.local_now()
    day=clock.date().isoformat()
    hm=clock.strftime("%H:%M")
    cfg=options(db)
    quiet=muted(cfg,hm)
    state={r["key"]:r["until_ts"] for r in db.rows("SELECT * FROM alert_state WHERE day=?",(day,))}
    alerts=[]
    def add(identity,kind,title,detail,target):
        key=sha256(f"{day}|{identity}".encode()).hexdigest()
        if enabled and not quiet and state.get(key,0)<=clock.timestamp():
            alerts.append(dict(key=key,kind=kind,title=title,detail=detail,target=target))
    routines=[r for r in db.rows("""SELECT * FROM routines r WHERE NOT EXISTS
        (SELECT 1 FROM routine_checks WHERE rid=r.id AND day=?) ORDER BY at,id""",(day,)) if personal.scheduled(r,clock.date())]
    tasks=db.rows("SELECT * FROM tasks WHERE done=0 ORDER BY due IS NULL,due,id")
    late=today=0
    for t in tasks:
        if not t["due"]:
            continue
        due=datetime.fromisoformat(t["due"]).astimezone()
        seconds=(due-clock).total_seconds()
        if seconds<=0:
            late+=1
        elif due.date()==clock.date():
            today+=1
        if seconds<=cfg.lead*60:
            kind="Overdue" if seconds<=0 else "Due soon"
            add(("task",kind,t["id"],t["created"],t["due"],t["title"]),kind,t["title"],due.strftime("%d %b · %H:%M"),"tasks")
    for r in routines:
        if r["at"]<=hm:
            add(("routine",r["id"]),"Routine",r["title"],r["at"],"day")
    if late:
        tip="Start with the oldest overdue task — "+tasks[0]["title"]
    elif routines and (routines[0]["at"]<=hm or not today):
        tip="Make time at "+routines[0]["at"]+" for "+routines[0]["title"]
    elif tasks:
        tip=("Next deadline — " if today else "Plan a short session for ")+tasks[0]["title"]
    else:
        tip="Your list is clear. Set a study routine or take a break."
    summary=f"{late} overdue · {today} due later today · {len(routines)} routines left"
    if cfg.briefing and hm>=cfg.at:
        add(("brief",cfg.at),"Daily briefing",summary,tip,"day")
    return dict(day=day,time=hm,enabled=enabled,quiet=quiet,alerts=alerts,summary=summary,tip=tip,
                config=cfg.model_dump(),rules=db.rows("SELECT * FROM task_rules ORDER BY at,id"))

def install(app,db,prefs):
    with db.connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS task_rules(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT COLLATE NOCASE,
          at TEXT, repeat TEXT, enabled INTEGER DEFAULT 1,last_day TEXT DEFAULT '', UNIQUE(title,at,repeat));
        CREATE TABLE IF NOT EXISTS alert_options(id INTEGER PRIMARY KEY,body TEXT);
        CREATE TABLE IF NOT EXISTS alert_state(key TEXT PRIMARY KEY,day TEXT,until_ts INTEGER);
        """)
    @app.get("/api/pulse")
    def pulse():
        return feed(db,prefs().reminders)

    @app.put("/api/pulse")
    def save(p:Options):
        if p.quiet and p.start==p.end:
            raise HTTPException(422,"Choose different quiet hours.")
        db.run("INSERT OR REPLACE INTO alert_options VALUES(1,?)",(p.model_dump_json(),))
        db.audit("schedule.settings","saved")
        return {"ok":True}

    @app.post("/api/pulse")
    def handle(p:Action):
        data=pulse()
        if not any(a["key"]==p.key for a in data["alerts"]):
            raise HTTPException(409,"Alert changed. Refresh My day.")
        until=int(personal.local_now().timestamp())+900 if p.action=="snooze" else 2**40
        with db.connect() as c:
            c.execute("DELETE FROM alert_state WHERE day<>?",(data["day"],))
            c.execute("INSERT OR REPLACE INTO alert_state VALUES(?,?,?)",(p.key,data["day"],until))
        return {"ok":True}

    @app.post("/api/schedules",status_code=201)
    def schedule(p:personal.Routine):
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT COUNT(*) FROM task_rules").fetchone()[0]>=30:
                raise HTTPException(409,"Remove a schedule first. Limit 30.")
            if not c.execute("INSERT OR IGNORE INTO task_rules(title,at,repeat) VALUES(?,?,?)",(p.title,p.at,p.repeat)).rowcount:
                raise HTTPException(409,"That schedule already exists.")
        db.audit("schedule.create","success")
        tick(db)
        return {"ok":True}

    @app.patch("/api/schedules/{rid}")
    def toggle(rid:int,p:personal.Flag):
        db.run("UPDATE task_rules SET enabled=? WHERE id=?",(int(p.enabled),rid))
        db.audit("schedule.toggle","enabled" if p.enabled else "paused")
        if p.enabled:
            tick(db)
        return {"ok":True}

    @app.delete("/api/schedules/{rid}")
    def delete(rid:int):
        db.run("DELETE FROM task_rules WHERE id=?",(rid,))
        db.audit("schedule.delete","success")
        return {"ok":True}
