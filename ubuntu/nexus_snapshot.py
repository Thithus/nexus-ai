"""Run with python3 on Ubuntu. Prints one JSON report, no network or writes."""
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

def service(unit):
    try:
        p=subprocess.run(["/usr/bin/systemctl","show",unit+".service",
                          "--property=LoadState,ActiveState"],timeout=3,check=True,
                         stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        props=dict(row.split("=",1) for row in p.stdout.splitlines() if "=" in row)
        if props.get("LoadState")=="not-found":
            return "missing"
        state=props.get("ActiveState")
        return state if state in ("active","inactive","failed") else "unknown"
    except (OSError,subprocess.SubprocessError):
        return "unknown"

def collect():
    mem={k:int(v.split()[0]) for k,v in
         (row.split(":",1) for row in Path("/proc/meminfo").read_text().splitlines())
         if k in ("MemTotal","MemAvailable")}
    disk=shutil.disk_usage("/")
    return dict(format="nexus-linux-1",captured=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                uptime_s=int(float(Path("/proc/uptime").read_text().split()[0])),
                ram_mib=mem["MemTotal"]//1024,available_mib=mem["MemAvailable"]//1024,
                root_mib=disk.total//2**20,free_mib=disk.free//2**20,
                services={name:service(name) for name in ("cron","ssh","systemd-journald","systemd-resolved")})

if __name__=="__main__":
    print(json.dumps(collect(),indent=2))
