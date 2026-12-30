from pathlib import Path
import json
import psutil
import sys
root=Path(__file__).resolve().parent.parent
marker=root/"data/server.json"
if not marker.exists():
    print("No NEXUS process marker. Nothing to stop.")
    raise SystemExit(0)
try:
    record=json.loads(marker.read_text())
    p=psutil.Process(record["pid"])
    expected=(root/"run.py").resolve()
    matches=any(Path(a).resolve()==expected for a in p.cmdline()[1:] if a.lower().endswith("run.py"))
    if not matches or abs(p.create_time()-record["created"])>=1:
        print("Process identity does not match; refusing to stop it.")
        raise SystemExit(1)
    p.terminate()
    p.wait(timeout=10)
    marker.unlink(missing_ok=True)
    print("NEXUS stopped.")
except psutil.NoSuchProcess:
    marker.unlink(missing_ok=True)
    print("NEXUS was not running.")
except (psutil.Error,ValueError,KeyError,OSError):
    print("Could not verify or stop NEXUS. Close the original terminal with Ctrl+C.")
    raise SystemExit(1)
