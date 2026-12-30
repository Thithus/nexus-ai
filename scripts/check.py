"""Read-only local checks. Never print config values or user content."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))

def check():
    from nexus.app import create_app
    from nexus.config import Settings
    from nexus.recovery import validate,verify,inventory,snapshot,restore
    from nexus import __version__
    print("NEXUS",__version__,"| Python",sys.version.split()[0])
    for name in ("web/index.html","web/assets/app.js","web/assets/guide.js",
                 "mobile/index.html","mobile/app.js","run.py","scripts/migrate.py"):
        if not (root/name).is_file():
            raise FileNotFoundError
    print("PASS  Core imports and entry files")
    with TemporaryDirectory() as d:
        db=create_app(Settings(data=Path(d)/"sample")).state.db
        db.run("INSERT INTO tasks(title,created) VALUES('sample','2026')")
        recovered=restore(snapshot(db.path),Path(d)/"recovered")
        validate(recovered)
        if not create_app(Settings(data=recovered.parent)).state.db.rows("SELECT id FROM tasks"):
            raise ValueError
    print("PASS  Isolated startup, sample backup and recovery")
    path=root/"data/nexus.db"
    if path.is_file():
        validate(path)
        print("PASS  Local database integrity")
        copies=inventory(path.parent/"backups")
        if copies:
            verify(copies[0])
            print("PASS  Latest backup")
        else:
            print("NOTE  No local backup. Use Back up now in Profile & settings.")
    else:
        print("NOTE  No live database found in this folder.")
    print("Finished. External providers, Windows actions and Pocket were not contacted.")

if __name__=="__main__":
    try:
        check()
    except Exception as exc:
        print("FAILED",type(exc).__name__,"- Keep your data. See docs/TROUBLESHOOTING.md.")
        sys.exit(1)
