"""Consistent SQLite snapshots. Restore only into a clean data directory."""
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import time

from fastapi import HTTPException
from pydantic import Field
from .schemas import Strict
from .db import now

AUTO=re.compile(r"auto-[0-9]{8}-[0-9]{6}-[0-9]{6}\.db")
REQUIRED={"profile":{"name","interests","goals"},"tasks":{"id","title","done","due"},
          "conversations":{"id","title"},"messages":{"conversation_id","content","provider"},
          "audit":{"action","outcome","created"},"memories":{"label","content"},"documents":{"title","content"}}

def digest(path):
    result=sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(262144),b""):
            result.update(block)
    return result.hexdigest()

def readonly(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular SQLite file.")
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)
    db.execute("PRAGMA trusted_schema=OFF")
    return db

def validate(path):
    with closing(readonly(path)) as c:
        if c.execute("PRAGMA integrity_check").fetchone()!=("ok",) or c.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Database integrity check failed.")
        names={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table,cols in REQUIRED.items():
            if table not in names or not cols.issubset({r[1] for r in c.execute(f"PRAGMA table_info({table})")}):
                raise ValueError("Unrecognized NEXUS database.")
        if not c.execute("SELECT 1 FROM profile WHERE id=1").fetchone():
            raise ValueError("Missing profile.")
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger'").fetchone():
            raise ValueError("Unexpected database trigger.")
        return names

def verify(path):
    if not re.fullmatch(r"nexus-[0-9]{8}-[0-9]{6}-[0-9]{6}\.db",path.name):
        sig=path.with_suffix(".sha256")
        if not sig.is_file() or sig.is_symlink() or sig.stat().st_size>100 or sig.read_text().strip()!=digest(path):
            raise ValueError("Missing or mismatched checksum. Keep the original file pair together.")
    if any(Path(str(path)+x).exists() for x in ("-wal","-shm","-journal")):
        raise ValueError("Use a standalone snapshot, not a live database.")
    return validate(path)

def room(folder,size):
    if shutil.disk_usage(folder).free < size+64*1024**2:
        raise ValueError("Insufficient free storage.")

def temp_db(folder):
    fd,name=tempfile.mkstemp(dir=folder,prefix=".snapshot-",suffix=".tmp")
    os.close(fd)
    return Path(name)

def copy_db(source,target):
    limit=time.monotonic()+90
    def monitor(*args):
        if time.monotonic()>limit:
            raise TimeoutError("Backup time limit reached.")
    with closing(readonly(source)) as src,closing(sqlite3.connect(target)) as dst:
        room(target.parent,src.execute("PRAGMA page_count").fetchone()[0]*src.execute("PRAGMA page_size").fetchone()[0])
        src.backup(dst,pages=128,progress=monitor,sleep=.05)
        dst.execute("PRAGMA journal_mode=DELETE")
    validate(target)

def inventory(folder):
    if folder.is_symlink() or getattr(folder,"is_junction",lambda:False)():
        raise ValueError("Use a private local backups folder.")
    if not folder.exists():
        return []
    return sorted((p for p in folder.glob("*.db") if not p.is_symlink() and p.is_file()
        and re.fullmatch(r"(?:auto|manual|nexus)-[0-9]{8}-[0-9]{6}-[0-9]{6}\.db",p.name)),
        key=lambda p:p.name.split("-",1)[1],reverse=True)

def snapshot(source,automatic=False):
    folder=source.parent/"backups"
    inventory(folder)
    folder.mkdir(exist_ok=True)
    target=folder/(("auto-" if automatic else "manual-")+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".db")
    stage=temp_db(folder)
    try:
        copy_db(source,stage)
        with target.with_suffix(".sha256").open("x") as f:
            f.write(digest(stage)+"\n")
        os.link(stage,target)
        verify(target)
    finally:
        stage.unlink(missing_ok=True)
    if automatic:
        copies=[p for p in inventory(folder) if AUTO.fullmatch(p.name)]
        for old in copies[7:]:
            if old==target:
                continue
            sig=old.with_suffix(".sha256")
            if sig.is_file() and not sig.is_symlink() and sig.stat().st_size<=100 and sig.read_text().strip()==digest(old):
                old.unlink()
                sig.unlink()
    return target

def restore(source,folder):
    folder.mkdir(exist_ok=True,parents=True)
    target=folder/"nexus.db"
    if (folder/"server.json").exists() or any(folder.glob("nexus.db*")):
        raise FileExistsError("Use a fresh extracted folder. Existing data will not be replaced.")
    verify(source)
    stage=temp_db(folder)
    try:
        copy_db(source,stage)
        tables=validate(stage)
        with closing(sqlite3.connect(stage)) as c, c:
            c.execute("PRAGMA trusted_schema=OFF")
            if "preferences" in tables:
                c.execute("INSERT OR REPLACE INTO preferences(id,body) VALUES(1,'{}')")
            for table in ["jobs","task_rules"]:
                if table in tables:
                    c.execute(f"UPDATE {table} SET enabled=0")
            c.execute("INSERT INTO audit(action,outcome,created) VALUES('restore','success',?)",(now(),))
        validate(stage)
        os.link(stage,target)
    finally:
        stage.unlink(missing_ok=True)
    return target

class Toggle(Strict):
    enabled:bool=Field(strict=True)

class Maintenance:
    def __init__(self,db):
        self.db=db
        self.lock=threading.Lock()
        self.error=False
        self.today=None
        db.run("CREATE TABLE IF NOT EXISTS maintenance(id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL)")
        db.run("INSERT OR IGNORE INTO maintenance VALUES(1,1)")
    def enabled(self):
        return bool(self.db.rows("SELECT enabled FROM maintenance WHERE id=1")[0]["enabled"])
    def daily(self):
        with self.lock:
            date=datetime.now().strftime("%Y%m%d")
            if self.today==date or not self.enabled():
                return
            for p in inventory(self.db.path.parent/"backups"):
                if p.name.startswith("auto-"+date+"-"):
                    try:
                        verify(p)
                    except (ValueError,sqlite3.Error,OSError):
                        continue
                    self.today=date
                    self.error=False
                    return
            snapshot(self.db.path,True)
            self.today=date
            self.error=False
            self.db.audit("backup.auto","success")
    def worker(self,stop):
        while not stop.is_set():
            try:
                self.daily()
            except Exception:
                self.error=True
            stop.wait(900)

def install(app,db,prefs,cloud):
    manager=Maintenance(db)
    def files():
        try:
            return inventory(db.path.parent/"backups")
        except (OSError,ValueError):
            raise HTTPException(503,"Cannot inspect the backups folder. Check storage and permissions.")
    @app.get("/api/reliability")
    def summary():
        rows=files()
        choice=prefs()
        return dict(enabled=manager.enabled(),failed=manager.error,busy=manager.lock.locked(),
            count=len(rows),latest=rows[0].name if rows else None,
            automatic=next((p.name for p in rows if AUTO.fullmatch(p.name)),None),
            size=db.path.stat().st_size,free=shutil.disk_usage(db.path.parent).free,
            cloud=cloud,launch=choice.launch,shortcuts=choice.shortcuts,folders=len(choice.folders),
            phone=app.state.bridge.state()["state"])
    @app.put("/api/reliability")
    def configure(p:Toggle):
        with manager.lock:
            db.run("UPDATE maintenance SET enabled=? WHERE id=1",(p.enabled,))
            db.audit("backup.schedule","enabled" if p.enabled else "paused")
        return {"ok":True}
    @app.post("/api/reliability/backup")
    def backup():
        if not manager.lock.acquire(False):
            raise HTTPException(409,"A check or backup is already running.")
        try:
            path=snapshot(db.path)
            db.audit("backup.manual","success")
            return {"name":path.name}
        except (OSError,ValueError,sqlite3.Error):
            raise HTTPException(503,"Backup failed. Check disk space, database and folder permissions.")
        finally:
            manager.lock.release()
    @app.post("/api/reliability/check")
    def check():
        if not manager.lock.acquire(False):
            raise HTTPException(409,"A check or backup is already running.")
        try:
            validate(db.path)
            rows=files()
            if rows:
                try:
                    verify(rows[0])
                except (OSError,ValueError,sqlite3.Error):
                    raise HTTPException(409,"Live database passed. Latest backup failed verification. Keep older copies.")
            return {"latest":rows[0].name if rows else None}
        except (OSError,ValueError,sqlite3.Error):
            raise HTTPException(503,"Live database check failed. Keep all files and review the recovery guide.")
        finally:
            manager.lock.release()
    @app.post("/api/reliability/restrict")
    def restrict():
        bridge=app.state.bridge
        with bridge.lock:
            bridge.clear()
            choice=prefs().model_copy(update=dict(launch=False,shortcuts=False,folders=[]))
            db.run("INSERT OR REPLACE INTO preferences VALUES(1,?)",(choice.model_dump_json(),))
            db.audit("security.restrict","success")
        return {"ok":True}
    return manager
