"""Explicit allowlisted tools, never arbitrary commands."""
import os
import platform
import subprocess
from pathlib import Path
import psutil

def metrics():
    root = Path.home().anchor or "/"
    disk=psutil.disk_usage(root)
    ram=psutil.virtual_memory()
    return {"platform":platform.system(),"cpu_percent":psutil.cpu_percent(interval=0.15),
            "ram_percent":ram.percent,"ram_total":ram.total,"ram_available":ram.available,
            "disk_total":disk.total,"disk_free":disk.free,"disk_path":root,
            "uptime_seconds":max(0, int(__import__("time").time()-psutil.boot_time()))}

def network():
    return [{"name":name,"up":stats.isup,"speed_mbps":stats.speed} for name,stats in psutil.net_if_stats().items()]

COMMANDS={"notepad":"notepad.exe","calculator":"calc.exe","paint":"mspaint.exe","task manager":"Taskmgr.exe","file explorer":"explorer.exe"}
def launch_app(name, enabled, approved):
    if name not in COMMANDS:
        raise ValueError("Application not allowlisted.")
    if not enabled or not approved:
        raise PermissionError("Windows actions are disabled or not confirmed.")
    if os.name!="nt":
        raise RuntimeError("This action is Windows-only.")
    system=Path(os.environ.get("SystemRoot",r"C:\Windows")) / "System32" / COMMANDS[name]
    if name=="file explorer": system=system.parent.parent/"explorer.exe"
    subprocess.Popen([str(system)],shell=False,close_fds=True)
    return "Launch request accepted."
