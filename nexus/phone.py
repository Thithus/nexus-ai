"""Separate loopback application. The mobile origin never gets the desktop token."""
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import threading
import time
from datetime import datetime
import uvicorn
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import FileResponse,JSONResponse
from pydantic import Field
from .config import ROOT
from .db import now
from . import tools,schemas,personal,planning,providers
from typing import Literal

class PairOptions(schemas.Strict):
    ai:Literal["off","local","groq"]="off"

class Question(schemas.Strict):
    message:str=Field(min_length=1,max_length=2000)
    consent:bool=Field(default=False,strict=True)
    history:bool=Field(default=False,strict=True)
    style:Literal["normal","tutor","plan","troubleshoot"]="normal"

class Code(schemas.Strict):
    code:str=Field(max_length=32)

class Done(schemas.Strict):
    done:bool=Field(strict=True)
    created:str=Field(max_length=50)
    title:str=Field(max_length=300)

def identity():
    exe=Path(os.environ.get("ProgramW6432",r"C:\Program Files"))/"Tailscale/tailscale.exe"
    if os.name!="nt" or not exe.is_file():
        raise HTTPException(409,"Install Tailscale in its default Windows location and sign in first.")
    try:
        info=json.loads(subprocess.run([str(exe),"status","--json"],capture_output=True,timeout=8,check=True,
                                      creationflags=subprocess.CREATE_NO_WINDOW).stdout)
        me=info["Self"]
        name=me["DNSName"].rstrip(".").lower()
        user=info["User"][str(me["UserID"])]["LoginName"]
        if info["BackendState"]!="Running" or not user or not user.isascii() or not re.fullmatch(r"[a-z0-9-]+\.[a-z0-9.-]+\.ts\.net",name):
            raise ValueError()
        return "https://"+name+":8443",user
    except (ValueError,KeyError,AttributeError,TypeError,OSError,subprocess.SubprocessError):
        raise HTTPException(409,"Check Tailscale sign-in, personal device ownership and MagicDNS. Then try again.")

class Bridge:
    def __init__(self,db):
        self.db=db
        self.lock=threading.RLock()
        self.server=None
        self.thread=None
        self.timer=None
        self.clear()

    def expire(self,expiry):
        with self.lock:
            if self.expires==expiry and self.token:
                self.clear()

    def clear(self):
        if self.timer:
            self.timer.cancel()
            self.timer=None
        self.origin=self.user=self.code=self.token=""
        self.deadline=self.expires=0
        self.attempts=0
        self.ai="off"
        self.history=[]
        self.revision=0

    def issue(self,origin,user,ai="off"):
        self.clear()
        self.ai=ai
        self.origin,self.user=origin,user
        self.code=f"{secrets.randbelow(10**8):08d}"
        self.deadline=time.monotonic()+180
        self.db.audit("phone.pair","issued")
        return dict(url=origin,code=self.code)

    def start(self):
        if self.thread and self.thread.is_alive() and self.server.started:
            return
        sock=socket.socket()
        try:
            sock.bind(("127.0.0.1",8766))
            sock.listen(16)
        except OSError:
            sock.close()
            raise HTTPException(409,"Port 8766 is busy. Stop the other listener before enabling phone access.")
        self.server=uvicorn.Server(uvicorn.Config(mobile_app(self),proxy_headers=False,access_log=False,
                                       log_level="warning",lifespan="off",timeout_keep_alive=4))
        self.thread=threading.Thread(target=self.server.run,kwargs={"sockets":[sock]},daemon=True)
        self.thread.start()
        for _ in range(60):
            if self.server.started:return
            time.sleep(.05)
        self.server.should_exit=True
        raise HTTPException(503,"Phone listener did not start. Restart NEXUS.")

    def state(self):
        with self.lock:
            t=time.monotonic()
            paired=bool(self.token and self.expires>t)
            waiting=bool(self.code and self.deadline>t)
            return {"ai":self.ai if waiting or paired else "off","state":"paired" if paired else "waiting" if waiting else "locked",
                    "url":self.origin if waiting or paired else "",
                    "seconds":max(0,int((self.expires if paired else self.deadline)-t))}

def install(app,db,settings,ai_lock):
    bridge=Bridge(db)
    bridge.settings=settings
    bridge.ai_lock=ai_lock
    app.state.bridge=bridge
    @app.get("/api/phone")
    def status():
        return bridge.state()
    @app.post("/api/phone/issue")
    def issue(options:PairOptions):
        if options.ai=="groq" and not providers.available(settings)["groq"]["configured"]:
            raise HTTPException(409,"Groq is not configured. Choose Off or Ollama instead.")
        with bridge.lock:
            origin,user=identity()
            bridge.start()
            return bridge.issue(origin,user,options.ai)
    @app.post("/api/phone/revoke")
    def revoke():
        with bridge.lock:
            bridge.clear()
            db.audit("phone.access","revoked")
            return bridge.state()

def mobile_app(b):
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    db=b.db
    def verify(request,auth=True):
        if not b.origin or not hmac.compare_digest(request.headers.get("tailscale-user-login","").encode(),b.user.encode()):
            raise HTTPException(403,"Use the paired Tailscale account or enable access on the laptop.")
        if request.method=="POST":
            if request.headers.get("origin")!=b.origin or request.headers.get("x-nexus-mobile")!="1":
                raise HTTPException(403,"Use the HTTPS address shown in NEXUS.")
        if auth and (not b.token or b.expires<=time.monotonic() or
                     not hmac.compare_digest(request.headers.get("authorization","").encode(),("Bearer "+b.token).encode())):
            raise HTTPException(401,"Pair again from the laptop.")
    @app.middleware("http")
    async def guard(request:Request,call_next):
        try:
            with b.lock:
                verify(request,request.method=="POST" and request.url.path!="/pair")
            if request.method not in ("GET","POST"):
                raise HTTPException(405,"Unsupported method.")
            if request.method=="POST":
                size=request.headers.get("content-length","")
                if not size.isdigit() or len(size)>5 or int(size)>24000 or "transfer-encoding" in request.headers:
                    raise HTTPException(413,"Invalid request size.")
                if request.headers.get("content-type","").split(";")[0]!="application/json":
                    raise HTTPException(415,"JSON required.")
            response=await call_next(request)
        except HTTPException as e:
            response=JSONResponse({"detail":e.detail},status_code=e.status_code)
        response.headers.update({"cache-control":"no-store","x-content-type-options":"nosniff",
            "content-security-policy":"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            "referrer-policy":"no-referrer","permissions-policy":"camera=(), microphone=(), geolocation=()"})
        return response

    @app.get("/")
    def home():return FileResponse(ROOT/"mobile/index.html")

    @app.get("/calendar.js")
    def calendar_js():return FileResponse(ROOT/"web/assets/calendar.js",media_type="text/javascript")

    @app.get("/app.js")
    def js():return FileResponse(ROOT/"mobile/app.js",media_type="text/javascript")

    @app.get("/style.css")
    def css():return FileResponse(ROOT/"mobile/style.css",media_type="text/css")

    @app.get("/icon.png")
    def icon():return FileResponse(ROOT/"mobile/icon.png",media_type="image/png")

    @app.get("/manifest.webmanifest")
    def manifest():return FileResponse(ROOT/"mobile/manifest.webmanifest",media_type="application/manifest+json")

    @app.post("/pair")
    def pair(request:Request,p:Code):
        with b.lock:
            verify(request,False)
            if not b.code or time.monotonic()>=b.deadline:
                raise HTTPException(401,"Code expired or already used. Create a new one.")
            if not hmac.compare_digest(p.code.encode(),b.code.encode()):
                b.attempts+=1
                if b.attempts>=5:
                    b.code="";b.deadline=0
                db.audit("phone.pair","denied")
                raise HTTPException(401,"Check the code. After five misses create a new code.")
            b.token=secrets.token_urlsafe(32)
            b.code="";b.deadline=0
            b.expires=time.monotonic()+8*3600
            b.timer=threading.Timer(8*3600,b.expire,args=(b.expires,))
            b.timer.daemon=True
            b.timer.start()
            db.audit("phone.pair","success")
            return {"token":b.token,"ai":b.ai}

    @app.post("/sync")
    def sync(request:Request):
        with b.lock:
            verify(request)
            day=personal.local_now().date()
            rows=db.rows("""SELECT r.title,r.at,r.repeat, EXISTS(SELECT 1 FROM routine_checks WHERE rid=r.id AND day=?) AS done
                            FROM routines r ORDER BY r.at""",(day.isoformat(),))
            m=tools.metrics()
            return {"day":day.isoformat(),"routines":[r for r in rows if personal.scheduled(r,day)],
                    "tasks":db.rows("SELECT id,title,created,due FROM tasks WHERE done=0 ORDER BY COALESCE(due,'9999'),id DESC LIMIT 100"),
                    "pc":{"cpu":m["cpu_percent"],"ram":m["ram_percent"],"free":round(m["disk_free"]/2**30,1)}}

    @app.post("/task")
    def task(request:Request,p:schemas.Task):
        with b.lock:
            verify(request)
            db.run("INSERT INTO tasks(title,due,created) VALUES(?,?,?)",(p.title,p.due.isoformat() if p.due else None,now()))
            db.audit("phone.task","added")
            return {"ok":True}

    @app.post("/done/{tid}")
    def done(request:Request,tid:int,p:Done):
        with b.lock:
            verify(request)
            with db.connect() as c:
                if not p.done or not c.execute("UPDATE tasks SET done=1 WHERE id=? AND created=? AND title=? AND done=0",(tid,p.created,p.title)).rowcount:
                    raise HTTPException(409,"Task changed. Refresh first.")
            db.audit("phone.task","completed")
            return {"ok":True}

    @app.post("/note")
    def note(request:Request,p:schemas.Memory):
        with b.lock:
            verify(request)
            db.run("INSERT INTO memories(label,content,created) VALUES(?,?,?)",(p.label,p.content,now()))
            db.audit("phone.note","added")
            return {"ok":True}

    @app.post("/ask")
    def ask(request:Request,p:Question):
        with b.lock:
            verify(request)
            provider=b.ai
            if provider=="off":
                raise HTTPException(409,"Phone chat is off. Enable it when pairing from your laptop.")
            if provider=="groq" and not p.consent:
                raise HTTPException(422,"Approve cloud sharing for this question first.")
            if not b.ai_lock.acquire(False):
                raise HTTPException(409,"Another AI request is running. Try again shortly.")
            history=list(b.history) if p.history else []
            revision=b.revision
        try:
            if provider=="groq":
                planning.reserve(db)
            prompt="You are NEXUS Pocket. You have no device, account or tool access. Never claim to run commands, set reminders or change files. "+planning.STYLES[p.style]
            messages=history+[{"role":"user","content":p.message}]
            try:
                answer=providers.complete(b.settings,provider,prompt,messages)
            except providers.ProviderError as e:
                db.audit("phone.ai","failed")
                raise HTTPException(503,str(e))
            with b.lock:
                verify(request)
                if b.revision!=revision:
                    raise HTTPException(409,"Conversation was cleared. Response discarded.")
                b.history=(history+[{"role":"user","content":p.message[:500]},
                                    {"role":"assistant","content":answer[:700]}])[-4:]
                db.audit("phone.ai."+provider,"success")
                return {"answer":answer}
        finally:
            b.ai_lock.release()

    @app.post("/forget")
    def forget(request:Request):
        with b.lock:
            verify(request)
            b.history=[]
            b.revision+=1
            return {"ok":True}

    @app.post("/logout")
    def logout(request:Request):
        with b.lock:
            verify(request)
            b.clear()
            db.audit("phone.access","disconnected")
            return {"ok":True}
    return app
