from pathlib import Path
import sys
import sqlite3
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root))
from nexus.recovery import snapshot
try:
    result=snapshot(root/"data/nexus.db")
except (ValueError,OSError,sqlite3.Error) as exc:
    raise SystemExit("Backup failed. Check the installation, storage and database. "+str(exc))
print("Verified backup:",result)
print("Keep the matching .sha256 file with the database.")
