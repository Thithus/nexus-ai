"""Local day planner. Occurrences are calculated on demand using the host clock."""
from datetime import datetime,timedelta
import re
from typing import Literal
from pydantic import Field
from fastapi import HTTPException
from .schemas import Strict

class Routine(Strict):
    title:str=Field(min_length=1,max_length=160)
    at:str=Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    repeat:Literal["daily","weekdays","weekends"]="daily"

class Flag(Strict):
    enabled:bool=Field(strict=True)

class Check(Flag):
    day:str

def local_now():
    return datetime.now().astimezone()

def scheduled(row,day):
    return row["repeat"] in ("daily","weekdays" if day.weekday()<5 else "weekends")

def planner(db):
    clock=local_now()
    day=clock.date()
    key=day.isoformat()
    rows=db.rows("""SELECT r.*, EXISTS(SELECT 1 FROM routine_checks c WHERE c.rid=r.id AND c.day=?) AS done,
        (SELECT COUNT(*) FROM routine_checks c WHERE c.rid=r.id AND c.day BETWEEN ? AND ?) AS week
        FROM routines r ORDER BY r.at,r.id""",(key,(day-timedelta(days=6)).isoformat(),key))
    for r in rows:
        r["today"]=scheduled(r,day)
        r["due"]=bool(r["today"] and not r["done"] and r["at"]<=clock.strftime("%H:%M"))
    tasks=db.rows("SELECT id,title,due FROM tasks WHERE done=0 ORDER BY COALESCE(due,'9999'),id")
    focus=[]
    for t in tasks:
        due=datetime.fromisoformat(t["due"]).astimezone() if t["due"] else None
        if due and due.date()>day:
            continue
        t["when"]=("Overdue" if due<=clock else due.strftime("%H:%M")) if due else "Unscheduled"
        focus.append(t)
        if len(focus)==3:
            break
    pins=db.rows("SELECT m.id,m.label,substr(m.content,1,260) AS content FROM memories m JOIN pins p ON m.id=p.mid ORDER BY m.id DESC")
    return dict(day=key,routines=rows,focus=focus,pins=pins)

def create(db,p):
    with db.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT count(*) FROM routines").fetchone()[0]>=50:
            raise HTTPException(409,"Remove an old routine first. Limit 50.")
        cur=c.execute("INSERT OR IGNORE INTO routines(title,at,repeat) VALUES(?,?,?)",(p.title,p.at,p.repeat))
        if not cur.rowcount:
            raise HTTPException(409,"This routine already exists.")
        rid=cur.lastrowid
    db.audit("routine.create","success")
    return {"id":rid}

def command(db,text,confirmed):
    text=re.sub(r"^(please |can you )+","",text.strip(),flags=re.I).rstrip("?")
    m=re.fullmatch(r"(?:remind me |/routine )(?:(?:every )?day|daily|weekdays|weekends|every weekday|every weekend) at ((?:[01]?\d|2[0-3]):[0-5]\d) to (.+)",text,re.I|re.ASCII)
    if m:
        title=m[2].strip()
        if not title or len(title)>160:
            raise HTTPException(422,"Use a routine title of 1 to 160 characters.")
        repeat=next((w+"s" for w in ("weekday","weekend") if w in text[:m.start(1)].lower()),"daily")
        at=m[1].zfill(5)
        if not confirmed:
            return {"confirm":f"Create a routine • {repeat} at {at} local time • {title}?"}
        create(db,Routine(title=title,at=at,repeat=repeat))
        return f"Saved to My day • {repeat} at {at}. Alerts appear while NEXUS is open."
    key=text.casefold()
    if key.startswith(("/routine ","remind me every ","remind me daily ","remind me weekdays","remind me weekends")):
        return "Use 24-hour time. Example: Remind me every day at 18:30 to study networking"
    if key in ("/today","/routines","plan my day","what should i do today","show my routines","/pins","show my pinned notes"):
        p=planner(db)
        rows=[r for r in p["routines"] if r["today"]]
        parts=[p["day"]+" · Local plan"]
        if key not in ("/pins","show my pinned notes"):
            parts.append("Today's routines")
            parts.extend([r["at"]+" · "+r["title"]+(" ✓" if r["done"] else "") for r in rows] or ["None scheduled."])
            if key not in ("/routines","show my routines"):
                parts.append("Task priorities")
                parts.extend([t["when"]+" · "+t["title"] for t in p["focus"]] or ["No outstanding tasks for today."])
        if key not in ("/routines","show my routines"):
            parts.append("Pinned notes")
            parts.extend([n["label"]+" · "+n["content"] for n in p["pins"]] or ["Pin notes in Notes & documents."])
        return "\n".join(parts)
    m=re.fullmatch(r"(?:/recall|what do you remember about|what did i tell you about)\s+(.+)",text,re.I)
    if m:
        query=m[1].casefold()
        notes=db.rows("SELECT m.label,m.content FROM memories m LEFT JOIN pins p ON m.id=p.mid ORDER BY p.mid IS NULL,m.id DESC")
        hits=[n["label"]+" · "+n["content"][:420] for n in notes if query in (n["label"]+" "+n["content"]).casefold()]
        return "\n\n".join(hits[:5]) or "No matching saved notes. Try /recall with a shorter phrase."
    if key in ("/recall","what do you remember about"):
        return "Try /recall networking"
    return None

def install(app,db):
    with db.connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS pins(mid INTEGER PRIMARY KEY REFERENCES memories(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS routines(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT COLLATE NOCASE,at TEXT,repeat TEXT,UNIQUE(title,at,repeat));
        CREATE TABLE IF NOT EXISTS routine_checks(rid INTEGER REFERENCES routines(id) ON DELETE CASCADE,day TEXT,PRIMARY KEY(rid,day));
        """)
    @app.get("/api/day")
    def day():
        return planner(db)

    @app.put("/api/pins/{mid}")
    def pin(mid:int,p:Flag):
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if not c.execute("SELECT id FROM memories WHERE id=?",(mid,)).fetchone():
                raise HTTPException(404,"Note no longer exists.")
            if p.enabled:
                if c.execute("SELECT COUNT(*) FROM pins WHERE mid!=?",(mid,)).fetchone()[0]>=5:
                    raise HTTPException(409,"Unpin a note first. My day holds five pins.")
                c.execute("INSERT OR IGNORE INTO pins VALUES(?)",(mid,))
            else:
                c.execute("DELETE FROM pins WHERE mid=?",(mid,))
        db.audit("memory.pin" if p.enabled else "memory.unpin","success")
        return {"ok":True}

    @app.post("/api/routines",status_code=201)
    def routine(p:Routine):
        return create(db,p)

    @app.patch("/api/routines/{rid}")
    def check(rid:int,p:Check):
        today=local_now().date()
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM routines WHERE id=?",(rid,)).fetchone()
            if not row or not scheduled(row,today) or p.day!=today.isoformat():
                raise HTTPException(409,"This routine is not scheduled for this date. Reopen My day.")
            if p.enabled:
                c.execute("INSERT OR IGNORE INTO routine_checks VALUES(?,?)",(rid,p.day))
            else:
                c.execute("DELETE FROM routine_checks WHERE rid=? AND day=?",(rid,p.day))
        db.audit("routine.check","success")
        return {"ok":True}

    @app.delete("/api/routines/{rid}")
    def remove(rid:int):
        db.run("DELETE FROM routines WHERE id=?",(rid,))
        db.audit("routine.delete","success")
        return {"ok":True}
