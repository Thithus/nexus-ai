"""Desktop agent. Model output can only propose bounded reads and draft text."""
from typing import Literal
from time import monotonic
from threading import Lock
import re
import secrets
from fastapi import HTTPException
from pydantic import Field,ValidationError
from . import knowledge,workspace,personal,proactive,providers,planning
from .schemas import Strict
from .db import now

class Request(Strict):
    goal:str=Field(min_length=2,max_length=900)
    provider:Literal["offline","local","groq"]="offline"
    consent:bool=Field(default=False,strict=True)

class Run(Strict):
    key:str=Field(pattern="^[0-9a-f]{48}$")
    confirm:bool=Field(strict=True)

class Suggestion(Strict):
    reads:list[Literal["day","tasks","pc","network","tickets","pins"]]=Field(default_factory=list,max_length=5)
    search:str=Field(default="",max_length=80)
    drafts:list[str]=Field(default_factory=list,max_length=8)

LABELS={"day":"Daily priorities","tasks":"Open tasks","pc":"PC status","network":"Network adapters",
        "tickets":"Active support tickets","pins":"Pinned memories","search":"Workspace search",
        "study":"Study outline","draft":"Suggested tasks","task":"Create task","note":"Save note"}
WRITE={"task","note"}
PROMPT="""You plan safe personal productivity requests. Return ONLY one JSON object with reads, search and drafts.
reads is a list of requested local checks chosen from day, tasks, pc, network, tickets, pins.
search is an exact topic phrase from the user's request for local searching, or an empty string.
drafts is a list of up to 8 short practical task titles for the user's goal, or [].
Never claim actions occurred. No OS or cloud changes. No markdown or extra fields."""

def fail(msg):
    raise HTTPException(422,msg)

def offline(goal):
    steps=[]
    for part in re.split(r"\s*(?:[;\n]+|\b(?:and then|then)\b|\band\b(?=\s+(?:check|list|show|find|add|save|plan|review|study|search|remember)\b))\s*",goal,flags=re.I):
        text=re.sub(r"^(?:please |can you |could you )+","",part.strip(),flags=re.I)
        if not text:
            continue
        key=text.casefold().rstrip("?.!,")
        if key in ("start my day","morning briefing","daily briefing","plan my day","my day","what should i do today"):
            steps.extend([("day",""),("tasks","")])
            continue
        if key in ("check my pc and network","check pc and network","pc and network"):
            steps.extend([("pc",""),("network","")])
            continue
        match=re.fullmatch(r"(?:add|create)(?: a)? task[: ]+(.+)",text,re.I)
        note=re.fullmatch(r"(?:remember(?: that)?|save(?: a)? note)[: ]+(.+)",text,re.I)
        search=re.fullmatch(r"(?:find|search|look up)(?: (?:my )?(?:workspace|documents|notes))?(?: for)?[: ]+(.+)",text,re.I)
        study=re.fullmatch(r"(?:(?:help me )?(?:study|revise|learn)|(?:make|create) a study plan for)[: ]+(.+)",text,re.I)
        if match or note:
            steps.append(("task" if match else "note",(match or note)[1].strip()))
        elif search or study:
            topic=(search or study)[1].strip().rstrip("?")
            if not 2<=len(topic)<=80:
                fail("Use a search topic of 2–80 characters.")
            if study:
                steps.extend([("day",""),("search",topic),("study",topic)])
            else:
                steps.append(("search",topic))
        else:
            subject=re.sub(r"^(?:check|show|list|review|get|show me)(?: me)? (?:my |the )?","",key)
            mapping={"pc":"pc","computer":"pc","pc status":"pc","computer status":"pc","system status":"pc",
                "network":"network","network adapters":"network","tasks":"tasks","pending tasks":"tasks","open tasks":"tasks",
                "tickets":"tickets","open tickets":"tickets","support tickets":"tickets","pinned notes":"pins",
                "pins":"pins","pinned memories":"pins","priorities":"day","day":"day"}
            if subject not in mapping:
                fail("I could not safely map every step. Separate requests with 'then', try an example or use Assistant. Nothing ran.")
            steps.append((mapping[subject],""))
    return steps

def model_plan(p,db,s,lock):
    if p.provider=="groq" and (not p.consent or not providers.available(s)["groq"]["configured"]):
        raise HTTPException(403,"Configured Groq and explicit consent are required.")
    if not lock.acquire(False):
        raise HTTPException(409,"Another AI request is running.")
    try:
        if p.provider=="groq":
            planning.reserve(db)
        raw=providers.complete(s,p.provider,PROMPT,[{"role":"user","content":p.goal}])
        data=Suggestion.model_validate_json(raw)
        if any(not t or len(t)>200 or not t.isprintable() for t in data.drafts):
            fail("Model returned invalid draft titles. Try offline mode.")
        steps=[(k,"") for k in data.reads]
        if data.search:
            if len(data.search)<2 or data.search.casefold() not in p.goal.casefold():
                fail("Model proposed an unrelated search. Try offline mode.")
            steps.append(("search",data.search))
        if data.drafts:
            steps.append(("draft","\n".join(data.drafts)))
        return steps
    except providers.ProviderError as exc:
        raise HTTPException(503,str(exc))
    except ValidationError:
        fail("The model returned an unsupported plan. Nothing ran. Try offline mode.")
    finally:
        lock.release()

def perform(db,kind,value,prefs):
    if kind=="day":
        d=proactive.feed(db,prefs().reminders)
        return d["summary"]+"\n"+d["tip"]
    if kind in ("pc","network","tasks"):
        return knowledge.direct(db,{"pc":"/status","network":"/network","tasks":"/tasks"}[kind])
    if kind=="pins":
        return "\n".join(n["label"]+" · "+n["content"] for n in personal.planner(db)["pins"]) or "No pinned notes."
    if kind=="tickets":
        rows=db.rows("SELECT title,status,priority FROM tickets WHERE status!='Resolved' ORDER BY id DESC LIMIT 10")
        return "\n".join(f"{r['priority']} · {r['title']} ({r['status']})" for r in rows) or "No active tickets."
    if kind=="search":
        hits=workspace.search(db,value)
        return "\n\n".join(f"{r['kind']} · {r['title']}\n{r['text']}" for r in hits[:15]) or "No exact matches in the workspace."
    if kind=="study":
        return "\n".join([f"Review the key concepts of {value}",f"Write a practical example for {value}",
                          f"Answer three practice questions on {value}",f"Summarize {value} from memory and check for gaps"])
    if kind=="draft":
        return value
    raise ValueError("Unknown tool")

def install(app,db,s,model_lock,prefs):
    pending={}
    gate=Lock()
    db.run("CREATE TABLE IF NOT EXISTS agent_runs(id INTEGER PRIMARY KEY,created TEXT,provider TEXT,tools TEXT,outcome TEXT)")
    def record(c,provider,steps,status):
        c.execute("INSERT INTO agent_runs(created,provider,tools,outcome) VALUES(?,?,?,?)",
                  (now(),provider,", ".join(LABELS[k] for k,_ in steps),status))
        c.execute("DELETE FROM agent_runs WHERE id NOT IN (SELECT id FROM agent_runs ORDER BY id DESC LIMIT 50)")
        c.execute("INSERT INTO audit(action,outcome,created) VALUES('agent.run',?,?)",(status,now()))

    @app.get("/api/agent/history")
    def history():
        return db.rows("SELECT * FROM agent_runs ORDER BY id DESC LIMIT 20")

    @app.post("/api/agent/preview")
    def preview(p:Request):
        steps=offline(p.goal) if p.provider=="offline" else model_plan(p,db,s,model_lock)
        steps=list(dict.fromkeys(steps))
        if not 1<=len(steps)<=8:
            fail("Use between one and eight distinct steps.")
        for k,v in steps:
            if k in WRITE and (not v or len(v)>300 or not v.isprintable()):
                fail("Use a single line of 1–300 characters per task or note.")
        steps.sort(key=lambda step:step[0] in WRITE)
        key=secrets.token_hex(24)
        with gate:
            pending.clear()
            pending[key]=(monotonic()+180,p.provider,steps)
        return dict(key=key,steps=[dict(kind=k,label=LABELS[k],value=v,write=k in WRITE) for k,v in steps])

    @app.post("/api/agent/cancel")
    def cancel(p:Run):
        with gate:
            pending.pop(p.key,None)
        return {"ok":True}

    @app.post("/api/agent/run")
    def run(p:Run):
        if not p.confirm:
            raise HTTPException(403,"Review the steps and confirm first.")
        with gate:
            plan=pending.pop(p.key,None)
        if not plan or plan[0]<=monotonic():
            raise HTTPException(409,"Plan expired or already used. Preview again.")
        _,provider,steps=plan
        results=[]
        try:
            for k,v in steps:
                if k not in WRITE:
                    text=perform(db,k,v,prefs)
                    results.append(dict(kind=k,label=LABELS[k],text=text[:5000]))
            with db.connect() as c:
                c.execute("BEGIN IMMEDIATE")
                for k,v in steps:
                    if k not in WRITE:
                        continue
                    sql="SELECT title FROM tasks WHERE done=0" if k=="task" else "SELECT content FROM memories"
                    if any(row[0].casefold()==v.casefold() for row in c.execute(sql)):
                        raise HTTPException(409,"Duplicate open task or saved note. No changes saved.")
                    if k=="task":
                        c.execute("INSERT INTO tasks(title,created) VALUES(?,?)",(v,now()))
                    else:
                        c.execute("INSERT INTO memories(label,content,created) VALUES(?,?,?)",(v[:55],v,now()))
                    results.append(dict(kind=k,label=LABELS[k],text="Saved · "+v))
                record(c,provider,steps,"Completed")
        except Exception as exc:
            with db.connect() as c:
                record(c,provider,steps,"Failed")
            if isinstance(exc,HTTPException):
                raise
            raise HTTPException(503,"A local check failed. No tasks or notes were saved.") from None
        return {"results":results}
