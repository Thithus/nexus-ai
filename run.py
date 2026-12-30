from nexus.config import Settings, ROOT
from nexus.app import create_app
import uvicorn
import sys
import threading
import sqlite3
import psutil
import json
import os
from pathlib import Path

if __name__ == "__main__":
    s=Settings.from_env()
    if s.port==8766: raise SystemExit("Port 8766 is reserved for NEXUS Pocket. Use 8765 for desktop.")
    s.data.mkdir(parents=True,exist_ok=True)
    if not (s.data/"nexus.db").exists() and (any(s.data.glob("nexus.db-*")) or any((s.data/"backups").glob("*.db"))):
        raise SystemExit("Database missing but backup or journal files exist. Read docs/RECOVERY.md before starting.")
    marker=s.data/"server.json"
    # Refuse a second instance before overwriting the stop marker.
    if marker.exists():
        try:
            old=json.loads(marker.read_text())
            proc=psutil.Process(old["pid"])
            if abs(proc.create_time()-old["created"])<1:
                raise SystemExit("NEXUS is already running; use Start or Stop scripts.")
        except (psutil.NoSuchProcess, KeyError, ValueError, FileNotFoundError):
            pass
    marker.write_text(json.dumps({"pid":os.getpid(),"created":psutil.Process().create_time(),"script":str(Path(__file__).resolve())}))
    try:
        print(f"NEXUS dashboard: http://127.0.0.1:{s.port}",flush=True)
        app=create_app(s)
        server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=s.port,workers=1,
                                              proxy_headers=False,access_log=False))
        def open_ready():
            for _ in range(300):
                if server.started:
                    try:
                        os.startfile(f"http://127.0.0.1:{s.port}/")
                    except OSError:
                        print("Open the dashboard address above manually.")
                    return
                if server.should_exit:
                    return
                threading.Event().wait(.1)
        if "--open" in sys.argv and os.name=="nt":
            threading.Thread(target=open_ready,daemon=True).start()
        server.run()
    except sqlite3.Error:
        raise SystemExit("Cannot open the NEXUS database. Keep all files and read docs/RECOVERY.md.")
    finally:
        marker.unlink(missing_ok=True)
