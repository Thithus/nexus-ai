"""Bounded local imports. No external requests or mailbox credentials."""
import base64
from datetime import datetime,timezone
from email import policy
from email.parser import BytesParser
import re
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import HTTPException
from pydantic import Field
from .schemas import Strict,Task
from .db import now

class Upload(Strict):
    kind:Literal["mail","calendar"]
    data:str=Field(min_length=1,max_length=56000)

class Selection(Strict):
    tasks:list[Task]=Field(min_length=1,max_length=50)

def mail(raw):
    msg=BytesParser(policy=policy.default).parsebytes(raw)
    part=msg.get_body(preferencelist=("plain",))
    if not part or part.get_content_type()!="text/plain" or part.is_attachment():
        raise ValueError("No plain-text message")
    body=part.get_content()
    if not isinstance(body,str) or not body.strip():
        raise ValueError("Empty message")
    subject=" ".join(str(msg.get("Subject","")).split())[:180]
    return {"subject":subject,"body":body[:20000],"truncated":len(body)>20000}

def event_start(params,value):
    zone=params.get("TZID")
    if re.fullmatch(r"[0-9]{8}",value):
        if zone or params.get("VALUE","DATE")!="DATE":
            raise ValueError
        start=datetime.strptime(value,"%Y%m%d").replace(hour=9)
        label="All day → 09:00 laptop time"
    else:
        if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z?",value) or params.get("VALUE","DATE-TIME")!="DATE-TIME":
            raise ValueError
        start=datetime.strptime(value.rstrip("Z"),"%Y%m%dT%H%M%S")
        if value.endswith("Z"):
            if zone:
                raise ValueError
            start=start.replace(tzinfo=timezone.utc)
            label="UTC"
        elif zone:
            if not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*",zone):
                raise ValueError
            start=start.replace(tzinfo=ZoneInfo(zone))
            label=zone
        else:
            label="Laptop time"
    if not 1970<=start.year<=2099:
        raise ValueError
    if start.replace(fold=0).timestamp()!=start.replace(fold=1).timestamp():
        raise ValueError
    return start.astimezone(timezone.utc).isoformat(),label

def calendar(raw):
    data=re.sub(r"\r?\n[ \t]","",raw.decode("utf-8-sig")).strip()
    lines=data.splitlines()
    if not lines or lines[0].upper()!="BEGIN:VCALENDAR" or lines[-1].upper()!="END:VCALENDAR":
        raise ValueError
    events=[]
    skipped=0
    stack=[]
    fields=None
    for line in lines:
        head,sep,value=line.partition(":")
        if not sep:
            continue
        name,*options=head.split(";")
        name=name.upper()
        if name=="BEGIN":
            stack.append(value.upper())
            if stack==["VCALENDAR","VEVENT"]:
                fields={}
        elif name=="END":
            if not stack or stack[-1]!=value.upper():
                raise ValueError
            if stack==["VCALENDAR","VEVENT"]:
                try:
                    if any(k in fields for k in ("RRULE","RDATE","RECURRENCE-ID","EXDATE","invalid")) or fields.get("STATUS",({},""))[1].upper()=="CANCELLED":
                        raise ValueError
                    params,title=fields["SUMMARY"]
                    if "ENCODING" in params:
                        raise ValueError
                    title=re.sub(r"\\([nN,;\\])",lambda m:" " if m[1] in "nN" else m[1],title)
                    title=" ".join(title.split())
                    if not title or len(title)>300 or len(events)>=50:
                        raise ValueError
                    due,label=event_start(*fields["DTSTART"])
                    events.append(dict(title=title,due=due,label=label))
                except (ValueError,KeyError,OverflowError,OSError,ZoneInfoNotFoundError):
                    skipped+=1
                fields=None
            stack.pop()
        elif stack==["VCALENDAR"] and name=="METHOD" and value.upper()=="CANCEL":
            raise ValueError
        elif stack==["VCALENDAR","VEVENT"]:
            if name in fields and name in ("DTSTART","SUMMARY","STATUS"):
                fields["invalid"]=True
            params={p.partition("=")[0].upper():p.partition("=")[2].strip('"') for p in options}
            if name=="DTSTART" and set(params)-{"TZID","VALUE"}:
                fields["invalid"]=True
            fields[name]=(params,value)
    if stack:
        raise ValueError
    return {"events":events,"skipped":skipped}

def register(app,db):
    @app.post("/api/integrations/read")
    def read(p:Upload):
        try:
            raw=base64.b64decode(p.data,validate=True)
            if len(raw)>42000:
                raise ValueError
            return mail(raw) if p.kind=="mail" else calendar(raw)
        except Exception:
            raise HTTPException(422,"Cannot preview this file. Try a plain-text email or a UTF-8 calendar with single events.") from None

    @app.post("/api/integrations/tasks")
    def add(p:Selection):
        if any(t.due is None or not 1969<=t.due.year<=2100 for t in p.tasks):
            raise HTTPException(422,"Every event requires a valid start time.")
        count=0
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            for t in p.tasks:
                due=t.due.isoformat()
                if c.execute("SELECT 1 FROM tasks WHERE title=? AND julianday(due)=julianday(?)",(t.title,due)).fetchone():
                    continue
                c.execute("INSERT INTO tasks(title,due,created) VALUES(?,?,?)",(t.title,due,now()))
                count+=1
            c.execute("INSERT INTO audit(action,outcome,created) VALUES('calendar.import',?,?)",(str(count),now()))
        return {"added":count,"duplicates":len(p.tasks)-count}
