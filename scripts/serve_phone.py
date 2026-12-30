"""Foreground private HTTPS for the mobile-only listener, never the desktop port."""
from pathlib import Path
import json
import os
import psutil
import subprocess
import sys
root=Path(__file__).resolve().parent.parent
exe=Path(os.environ.get("ProgramW6432",r"C:\Program Files"))/"Tailscale/tailscale.exe"
try:
    marker=json.loads((root/"data/server.json").read_text())
    proc=psutil.Process(marker["pid"])
    if abs(proc.create_time()-marker["created"])>=1 or not any(Path(x).resolve()==root/"run.py" for x in proc.cmdline() if x.endswith("run.py")):
        raise ValueError()
    if not any(c.status=="LISTEN" and c.laddr.ip=="127.0.0.1" and c.laddr.port==8766 for c in (getattr(proc,"net_connections",None) or proc.connections)(kind="tcp")):
        raise ValueError()
    if not exe.is_file():raise ValueError()
except (psutil.Error,OSError,ValueError,KeyError):
    sys.exit("Cannot verify the mobile listener. Run START.cmd and click Create pairing code in iPhone access first.")
print("Keep both NEXUS windows open. Ctrl+C stops this private connection.",flush=True)
try:
    sys.exit(subprocess.call([str(exe),"serve","--https=8443","http://127.0.0.1:8766"]))
except KeyboardInterrupt:
    pass
