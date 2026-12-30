"""Local, read-only desktop tools. Only user input reaches the command parser."""
import os
import re
from datetime import datetime,timedelta,timezone
from pathlib import Path
import psutil
from . import tools

FOLDERS=("Documents","Downloads","Desktop")

def process_list():
    groups={}
    for p in psutil.process_iter(["name","memory_info"]):
        try:
            info=p.info
            if info["memory_info"] and info["name"]:
                groups[info["name"]]=groups.get(info["name"],0)+info["memory_info"].rss
        except (psutil.Error,OSError):
            continue
    return sorted(groups.items(),key=lambda pair:-pair[1])[:10]

def report():
    m=tools.metrics()
    top="\n".join(f"{name}   {size/2**20:,.0f} MiB" for name,size in process_list())
    advice=[]
    if m["ram_percent"]>=85:
        advice.append("Memory is tight. Save work and close unused applications before opening another large app.")
    if m["cpu_percent"]>=85:
        advice.append("CPU use was high in this short sample. Repeat the check to see whether it persists.")
    if m["disk_free"]<10*2**30:
        advice.append("Less than 10 GiB remains on this drive. Review large files before deleting anything.")
    return (f"Health report • {datetime.now().astimezone():%Y-%m-%d %H:%M %Z}\n"
            f"CPU {m['cpu_percent']}% · RAM {m['ram_percent']}% · {m['ram_available']/2**30:.2f} GiB available\n"
            f"Disk free {m['disk_free']/2**30:.1f} GiB · uptime {m['uptime_seconds']//3600} h\n\n"
            f"Top apps by resident memory (shared pages can count twice)\n{top}\n\n"
            +("\n".join(advice) or "No threshold triggered in this sample.")+
            "\nA single snapshot cannot establish the cause of a slowdown.")

def safe_entry(p):
    try:
        return not (p.is_symlink() or getattr(p.lstat(),"st_file_attributes",0)&1024)
    except OSError:
        return False

def search_files(query,folders):
    if not folders:
        return "Choose approved folders under Profile & settings first."
    if len(query.strip())<2:
        return "Use at least two characters of a filename."
    hits=[]
    count=0
    for folder in folders:
        if folder not in FOLDERS:
            continue
        root=Path.home()/folder
        if not safe_entry(root):
            continue
        for parent,dirs,files in os.walk(root,followlinks=False):
            base=Path(parent)
            dirs[:]=[d for d in dirs if not d.startswith(".") and safe_entry(base/d)] if len(base.relative_to(root).parts)<5 else []
            count+=len(files)+1
            for name in files:
                if name.startswith(".") or query.casefold() not in name.casefold():
                    continue
                if safe_entry(base/name):
                    hits.append(str((base/name).relative_to(Path.home())))
                if len(hits)>=30:
                    break
            if count>=10000 or len(hits)>=30:
                return "\n".join(hits+["Search limit reached. Narrow the filename."])
    return "\n".join(hits) or "No accessible matches in the approved folders."

def briefing(db):
    local=datetime.now().astimezone()
    rows=db.rows("SELECT title,due FROM tasks WHERE done=0 ORDER BY COALESCE(due,'9999'),id")
    lines=[local.strftime("%A, %d %B"),f"{len(rows)} open tasks"]
    for r in rows[:12]:
        due=datetime.fromisoformat(r["due"]).astimezone() if r["due"] else None
        when=("Overdue" if due<=local else due.strftime("%d %b %H:%M")) if due else "Unscheduled"
        lines.append(f"{when} · {r['title']}")
    return "\n".join(lines)

def route(db,text,folders):
    key=re.sub(r"^(?:please |could you |can you )+","",text.strip().rstrip("?.!"),flags=re.I)
    if key.lower() in ("/health","health report","run a health check","check my computer health","why is my computer slow","why is my laptop slow","check why my computer is slow","show running processes","/processes","show my processes","what is using my ram"):
        return report()
    if key.lower() in ("/brief","daily briefing","give me my daily briefing","what's on my schedule today"):
        return briefing(db)
    match=re.fullmatch(r"(?:/files|(?:find|search for|look for) (?:a |my )?files?(?: named| containing)?)\s+(.+)",key,re.I)
    if match:
        return search_files(match[1],folders)
    if re.match(r"^(/files|/health|/processes|/task\b|/remember|/remind|/open|remember |open |launch |add (?:a )?task|create (?:a )?task|remind me|find files|search for files)",key,re.I):
        return "Use the dashboard for this action. Try “Add task: Review DNS”, “Remember that I prefer Tamil”, “Remind me in 10 minutes to study”, “Find files named lab” or “Open Notepad”."
    return None

def propose(text):
    text=re.sub(r"^(?:please |can you |could you )+","",text.strip(),flags=re.I)
    for kind,pattern in [
        ("launch",r"(?:open|launch|/open)\s+(notepad|calculator|paint|task manager|file explorer)[.!?]?"),
        ("task",r"(?:add (?:a )?task|create (?:a )?task|/task)\s*:?\s+(.+)"),
        ("memory",r"(?:remember(?: that)?|/remember)\s*:?\s+(.+)")]:
        m=re.fullmatch(pattern,text,re.I)
        if m:
            return kind,m[1].strip(),None
    m=re.fullmatch(r"(?:remind me|/remind) in (\d{1,4}) (minutes?|hours?|days?) (?:to )?(.+)",text,re.I)
    if m and int(m[1])>0:
        return "reminder",m[3],timedelta(**{m[2].lower().rstrip("s")+"s":int(m[1])})
    return None
