"""Private, manually curated cross-conversation context."""
import re
import unicodedata
from datetime import date
from typing import Literal
from fastapi import HTTPException
from pydantic import Field
from .schemas import Strict
from .db import now

class Card(Strict):
    title: str = Field(min_length=1,max_length=65)
    body: str = Field(min_length=1,max_length=400)
    category: Literal["Preference","Project","Goal","Background"]
    tags: str = Field(default="",max_length=120)
    expires: date | None = None
    always: bool = False
    paused: bool = False

def terms(text):
    normalized=unicodedata.normalize("NFKC",text).casefold()
    words=re.findall(r"[\w\u0B80-\u0BFF\u0D80-\u0DFF]+",normalized)
    skip=set("the for are our how this what when your you with can from would like about should explain please help want make have plan give and that where who why into using".split())
    return {w for w in words if len(w)>=2 and w not in skip}

def cards(db):
    today=date.today().isoformat()
    rows=db.rows("SELECT * FROM context_cards ORDER BY updated DESC,id DESC")
    for row in rows:
        row["expired"]=bool(row["expires"] and row["expires"]<today)
        for k in ("always","paused"):
            row[k]=bool(row[k])
    return rows

def ranked(db,question):
    query=terms(question)
    hits=[]
    for r in cards(db):
        if r["paused"] or r["expired"]:
            continue
        keywords=query & terms(r["tags"]+" "+r["title"])
        words=query & terms(r["body"])
        score=4*len(keywords)+len(words)
        if score or r["always"]:
            why="Matched "+", ".join(sorted(keywords|words)[:4])[:95] if score else "Always suggest"
            hits.append((score,r,why))
    hits.sort(key=lambda h:-h[0])
    return [(f"{r['category']} #{r['id']} · {r['title']}",r["body"],why) for _,r,why in hits[:6]]

def register(app,db):
    db.run("""CREATE TABLE IF NOT EXISTS context_cards(
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,body TEXT NOT NULL,
        category TEXT NOT NULL,tags TEXT NOT NULL,expires TEXT,always INTEGER NOT NULL,
        paused INTEGER NOT NULL,updated TEXT NOT NULL)""")

    @app.get("/api/cards")
    def listing():
        return cards(db)

    def save(p,identity=None):
        values=p.model_dump(mode="json")
        values["updated"]=now()
        with db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if identity is None and c.execute("SELECT count(*) FROM context_cards").fetchone()[0]>=250:
                raise HTTPException(409,"Limit of 250 cards reached. Delete an unused card first.")
            if identity is None:
                identity=c.execute("""INSERT INTO context_cards(title,body,category,tags,expires,always,paused,updated)
                  VALUES(:title,:body,:category,:tags,:expires,:always,:paused,:updated)""",values).lastrowid
                action="create"
            else:
                cur=c.execute("""UPDATE context_cards SET title=:title,body=:body,category=:category,tags=:tags,
                    expires=:expires,always=:always,paused=:paused,updated=:updated WHERE id=:id""",dict(values,id=identity))
                if not cur.rowcount:
                    raise HTTPException(404,"Card no longer exists.")
                action="update"
        db.audit("card."+action,"success")
        return {"id":identity}

    @app.post("/api/cards",status_code=201)
    def create(p:Card):
        return save(p)

    @app.put("/api/cards/{identity}")
    def update(identity:int,p:Card):
        return save(p,identity)

    @app.delete("/api/cards/{identity}")
    def forget(identity:int):
        with db.connect() as c:
            if not c.execute("DELETE FROM context_cards WHERE id=?",(identity,)).rowcount:
                raise HTTPException(404,"Card no longer exists.")
        db.audit("card.delete","success")
        return {"deleted":True}
