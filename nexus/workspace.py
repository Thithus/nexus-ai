"""Local search, conversational handoffs and one-off reminders."""
from datetime import datetime,timedelta,timezone
from fastapi import HTTPException
from pydantic import Field
import re
from .schemas import Strict
from .db import now

class Search(Strict):
    query:str=Field(min_length=2,max_length=80)

# Only internal SQL fragments. User phrases are always bound as parameters.
SOURCES=[
    ("Note","memories","label","content"),
    ("Task","tasks","title","COALESCE(due,'') || CASE WHEN done=1 THEN ' · completed' ELSE ' · open' END"),
    ("Document","documents","title","content"),
    ("Chat","messages m JOIN conversations c ON m.conversation_id=c.id","c.title","m.role||' · '||m.content"),
    ("Ticket","tickets","title","status||' · '||evidence"),
    ("Routine","routines","title","repeat||' · '||at"),
    ("Workflow","workflows","name","steps")
]

def search(db,query):
    results=[]
    with db.connect() as c:
        c.create_function("fold",1,lambda s:(s or "").casefold())
        for kind,table,title,body in SOURCES:
            rid="m.id" if kind=="Chat" else "id"
            expr=body if kind=="Chat" else f"({title})||' '||({body})"
            sql=f"""SELECT {rid} AS rid,{title} AS heading,{body} AS snippet FROM {table}
                WHERE instr(fold({expr}),?)>0 ORDER BY {rid} DESC LIMIT 5"""
            for row in c.execute(sql,(query.casefold(),)):
                content=row["snippet"] or ""
                pos=max(0,content.casefold().find(query.casefold())-60)
                excerpt=("…" if pos else "")+content[pos:pos+220]+("…" if len(content)>pos+220 else "")
                results.append(dict(kind=kind,title=row["heading"],text=excerpt))
        for row in c.execute("SELECT title FROM conversations WHERE instr(fold(title),?)>0 ORDER BY id DESC LIMIT 5",(query.casefold(),)):
            results.append(dict(kind="Conversation",title=row["title"],text="Conversation title"))
    return results

def clock():
    return datetime.now().astimezone()

def route(db,cid,p):
    text=re.sub(r"^(?:please |can you |could you )+","",p.message.strip(),flags=re.I).rstrip("?.!")
    key=text.casefold()
    match=re.fullmatch(r"(?:/search|search everything for|search my workspace for|find everywhere)\s+(.+)",text,re.I)
    if match:
        query=match[1].strip()
        if not 2<=len(query)<=80:
            return "Use 2–80 characters after /search."
        rows=search(db,query)
        return "\n\n".join(f"{r['kind']} · {r['title']}\n{r['text']}" for r in rows[:10]) or "No matches in your workspace."
    if key.startswith(("/search","search everything for","search my workspace for")):
        return "Try /search DNS or press Ctrl+K to search without saving a chat message."
    if key in ("what were we discussing","where did we leave off","/recap","recap this chat"):
        rows=db.rows("SELECT content FROM messages WHERE conversation_id=? AND role='user' ORDER BY id DESC LIMIT 10",(cid,))
        last=[r["content"][:180] for r in rows if r["content"].lower().rstrip("?.!") not in ("/recap","what were we discussing","where did we leave off","recap this chat")][:3]
        return "Recent requests in this conversation\n"+"\n".join("• "+x for x in reversed(last)) if last else "No earlier requests in this chat."
    m=re.fullmatch(r"(?:save|make|turn|create) (?:that|this|the last reply) (?:as |into )?(?:a )?(note|task|ticket)",key)
    if m:
        rows=db.rows("SELECT content FROM messages WHERE conversation_id=? AND role='assistant' ORDER BY id DESC LIMIT 1",(cid,))
        if not rows:
            return "There is no previous reply in this chat yet."
        return {"capture":m[1],"text":rows[0]["content"]}
    m=re.fullmatch(r"(?:remind me|/remind) (today|tomorrow) at (\d{1,2})(?::(\d{2}))?\s*([ap]m)? to (.+)",text,re.I|re.ASCII)
    if m:
        h,minute=int(m[2]),int(m[3] or 0)
        if minute>59 or (not m[4] and h>23) or (m[4] and not 1<=h<=12):
            return "Check the time. Try Remind me tomorrow at 6:30 pm to study."
        if m[4]:
            h=h%12+(12 if m[4].lower()=="pm" else 0)
        n=clock()
        day=n.date()+timedelta(days=int(m[1].lower()=="tomorrow"))
        due=datetime(day.year,day.month,day.day,h,minute).astimezone()
        title=m[5].strip()
        if not 1<=len(title)<=300:
            return "Use a reminder title of 1–300 characters."
        if due<=n:
            return "That time has passed. Choose a later time or say tomorrow."
        label=due.strftime("%a %d %b %Y, %H:%M %Z")
        if not p.confirm_action:
            return {"confirm":f"Add reminder for {label}?\n{title}","due_check":due.isoformat()}
        if p.due_check!=due.isoformat():
            raise HTTPException(409,"Reminder date changed. Send again to review the new time.")
        db.run("INSERT INTO tasks(title,due,created) VALUES(?,?,?)",(title,due.astimezone(timezone.utc).isoformat(),now()))
        db.audit("task.create","success")
        return "Reminder saved for "+label+". Keep the dashboard open for alerts."
    if key.startswith(("remind me tomorrow","remind me today")):
        return "Try Remind me tomorrow at 6:30 pm to study networking."
    return None

def install(app,db):
    @app.post("/api/workspace/search")
    def lookup(p:Search):
        return search(db,p.query)
