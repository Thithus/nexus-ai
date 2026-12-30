"""Copy only the old database. Never replace an existing destination."""
from pathlib import Path
import sqlite3
import os
import tempfile
import sys
from contextlib import closing

def migrate(old, root):
    source=old/"data/nexus.db"
    target=root/"data/nexus.db"
    if not source.is_file():
        raise ValueError("Choose the extracted V2.6 folder containing data/nexus.db.")
    target.parent.mkdir(exist_ok=True)
    if any(target.parent.glob("nexus.db*")) or (target.parent/"server.json").exists():
        raise FileExistsError("Destination already in use.")
    fd,temp=tempfile.mkstemp(dir=target.parent,prefix=".upgrade-",suffix=".tmp")
    os.close(fd)
    stage=Path(temp)
    try:
        with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as src:
            src.execute("PRAGMA trusted_schema=OFF")
            tables={r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"profile","tasks","memories","messages","conversations","audit"}<=tables:
                raise ValueError("Unrecognized NEXUS database.")
            with closing(sqlite3.connect(stage)) as dst:
                src.backup(dst,pages=128)
                dst.execute("PRAGMA trusted_schema=OFF")
                dst.execute("PRAGMA journal_mode=DELETE")
                if dst.execute("PRAGMA integrity_check").fetchone()!=("ok",) or dst.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Database integrity check failed.")
        os.link(stage,target)
    finally:
        stage.unlink(missing_ok=True)

def copy_groq(old,root):
    template=(root/".env.example").read_bytes()
    dest=root/".env"
    if dest.exists() and dest.read_bytes()!=template:
        return False
    allowed={"NEXUS_ENABLE_CLOUD","NEXUS_GROQ_KEY","NEXUS_GROQ_FREE_CONFIRMED","NEXUS_GROQ_MODEL"}
    values={}
    for line in (old/".env").read_text(encoding="utf-8-sig").splitlines():
        name,_,val=line.partition("=")
        if name.strip() in allowed:
            values[name.strip()]=val.strip()
    if not values.get("NEXUS_GROQ_KEY") or values.get("NEXUS_GROQ_FREE_CONFIRMED")!="1" or values.get("NEXUS_ENABLE_CLOUD")!="1":
        return False
    lines=[line for line in template.decode().splitlines() if line.partition("=")[0] not in values]
    tmp=root/".env.import"
    with tmp.open("x",encoding="utf-8") as f:
        f.write("\n".join(lines+[k+"="+v for k,v in values.items()])+"\n")
    tmp.replace(dest)
    return True

if __name__=="__main__":
    root=Path(__file__).resolve().parent.parent
    old=root.parent/"NEXUS-AI-V2.6"
    if not (old/"data/nexus.db").is_file():
        old=Path(input("Paste path to your old NEXUS folder containing data\\nexus.db: ").strip().strip('"'))
    print("Importing from",old)
    try:
        migrate(old,root)
    except FileExistsError:
        sys.exit("V3.0 already has a database. No changes made.")
    except (sqlite3.Error, OSError, ValueError) as e:
        sys.exit("Migration failed: "+str(e))
    print("Database copied and verified.")
    if (old/".env").is_file() and input("Copy existing Groq settings locally? Type YES only if 18+, eligible, on Free and using a private replacement key: ").strip()=="YES":
        try:
            print("Groq settings copied." if copy_groq(old,root) else "No eligible settings or destination already configured. Skipped.")
        except (OSError,ValueError):
            print("Settings transfer failed. Database is intact. Check .env files locally.")
    print("Start V3.0 with START.cmd.")
