from pathlib import Path
import sys
import sqlite3
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root))
from nexus.recovery import restore

if __name__=="__main__":
    print("NEXUS recovery into a new folder only. Use your own trusted backups.")
    print("Stop the older app first. Do not run START.cmd or UPGRADE.cmd in this folder yet.")
    raw=input("Paste or drag a backup .db file here, then press Enter: ").strip().strip('"')
    if not raw:
        raise SystemExit("Cancelled.")
    source=Path(raw)
    if source.name.startswith("nexus-"):
        print("Legacy backup has no checksum. Only structural checks are available.")
    if input("Type RESTORE to recover with desktop permissions reset and job schedules paused: ").strip()!="RESTORE":
        raise SystemExit("Cancelled.")
    try:
        restore(source,root/"data")
    except (OSError,ValueError,sqlite3.Error) as e:
        raise SystemExit("Recovery stopped: "+str(e))
    print("Recovered and verified. Run START.cmd. Review permissions and schedules before enabling.")
