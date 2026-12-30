import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

class Database:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL, interests TEXT NOT NULL, goals TEXT NOT NULL);
            INSERT OR IGNORE INTO profile VALUES(1,'Explorer','Cybersecurity, networking, IT support, cloud computing','Build personal projects and prepare for an IT career');
            CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY, title TEXT NOT NULL, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, role TEXT NOT NULL, content TEXT NOT NULL, provider TEXT NOT NULL, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, title TEXT NOT NULL, due TEXT, done INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY, label TEXT NOT NULL, content TEXT NOT NULL, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, action TEXT NOT NULL, outcome TEXT NOT NULL, created TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS messages_by_chat ON messages(conversation_id,id);
            CREATE INDEX IF NOT EXISTS home_open ON tasks(COALESCE(due,'9999'),id DESC) WHERE done=0;
            CREATE INDEX IF NOT EXISTS tasks_by_state ON tasks(done,due,id);
            """)
    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            with c:
                yield c
        finally:
            c.close()
    def rows(self, sql, params=()):
        with self.connect() as c:
            return [dict(r) for r in c.execute(sql,params)]
    def run(self, sql, params=()):
        with self.connect() as c:
            return c.execute(sql,params).lastrowid
    def audit(self, action, outcome):
        self.run("INSERT INTO audit(action,outcome,created) VALUES(?,?,?)",(action,outcome,now()))
    def backup(self, destination):
        with self.connect() as src:
            with sqlite3.connect(destination) as dest:
                src.backup(dest)
