"""Local text retrieval and deterministic commands. No outbound requests."""
import re
from . import tools
from .db import now

def search(db, query):
    words = set(re.findall(r"\w+", query.casefold())) - {
        "a","an","the","is","on","what","how","my","do","i","in","and","to","of","for","about"}
    if not words:
        return []
    hits = []
    with db.connect() as conn:
        for source, table, title in (("Note","memories","label"),("Document","documents","title")):
            for row in conn.execute(f"SELECT id,{title},content FROM {table} ORDER BY id DESC"):
                best = None
                for n,line in enumerate(row[2].splitlines(),1):
                    if not line.strip():
                        continue
                    folded = line.casefold()
                    matched = [w for w in words if w in folded]
                    rank = 3*len(matched)+sum(w in row[1].casefold() for w in words)
                    if rank and (best is None or rank>best[0]):
                        start=max(0,min((folded.index(w) for w in matched),default=0)-80)
                        excerpt=("…" if start else "")+line[start:start+360]
                        if start+360<len(line):
                            excerpt+="…"
                        best=(rank, f"[{source} {row[0]} · {row[1]} · line {n}]\n{excerpt}")
                if best:
                    hits.append(best)
    return [v for _,v in sorted(hits,key=lambda x:-x[0])[:5]]

def direct(db, text):
    key=" ".join(text.casefold().rstrip("?.! ").split())
    key=re.sub(r"^(?:please |can you |could you |would you )+", "",key)
    key=re.sub(r" please$", "",key)
    if key in {"/checkall", "run all checks", "test all four requests"}:
        checks = [("Network adapters", "Could you check my network adapters?"),
                  ("Computer status", "Please show my computer status"),
                  ("Pending tasks", "List my pending tasks"),
                  ("Document search", "Search my documents for DNS")]
        results = []
        for title, question in checks:
            try:
                answer = direct(db, question)
                results.append(title + "\n" + (answer or "No result."))
            except Exception:
                results.append(title + "\nCheck failed; try the individual command.")
        return "\n\n".join(results)
    # Narrow intent rules for read-only functions. Never interpret model output as OS commands.
    if re.fullmatch(r"(?:check|show|display|tell me) (?:my |the )?(?:pc|computer|system|laptop)(?: status| health)?",key) or re.fullmatch(r"(?:how much|what is my|what's my) (?:free )?(?:ram|memory|storage|disk space)(?: (?:do i have|is available|is free|usage|left|am i using))?",key):
        key="/status"
    elif re.fullmatch(r"(?:check|show|display|tell me) (?:my |the )?(?:network|network adapters|network interfaces|wifi|wi-fi)(?: status)?",key):
        key="/network"
    elif re.fullmatch(r"(?:show|list|check|tell me) (?:my |the )?(?:open |pending |upcoming )?(?:tasks|reminders)",key):
        key="/tasks"
    else:
        match=re.fullmatch(r"(?:search|find|look up) (?:my |the )?(?:notes|documents|knowledge base) (?:for|about) (.+)",key)
        if match:
            text="/find "+match[1]
            key=text

    if key in {"/status","pc status","check my pc","how much storage do i have","how much free space do i have","how is my computer doing"}:
        m=tools.metrics()
        return (f"{m['platform']} • CPU {m['cpu_percent']:.1f}%\n"
                f"Memory used {m['ram_percent']:.1f}% · {m['ram_available']/2**30:.2f} GiB available\n"
                f"Free storage on {m['disk_path']} — {m['disk_free']/2**30:.1f} of {m['disk_total']/2**30:.1f} GiB\n"
                f"Uptime {m['uptime_seconds']//3600} h {m['uptime_seconds']//60%60} min")
    if key in {"/network","check my network","show my network","network status"}:
        lines=[r["name"]+" — "+("up" if r["up"] else "down")+
               (f" · {r['speed_mbps']} Mbps" if r["up"] and r["speed_mbps"]>0 else "")
               for r in tools.network()]
        return "Adapter link speeds (internet speed may differ)\n"+"\n".join(lines)
    if key in {"/tasks","show my tasks","what are my tasks","what do i need to do","/brief","daily briefing"}:
        rows=db.rows("SELECT title,due FROM tasks WHERE done=0 ORDER BY COALESCE(due,'9999'),id DESC")
        overdue=sum(bool(r['due'] and r['due']<=now()) for r in rows)
        return (f"{len(rows)} open · {overdue} due now or overdue\n"+
                "\n".join("• "+r["title"]+(" — "+r["due"][:16].replace("T"," ")+" UTC" if r["due"] else "") for r in rows[:30])) if rows else "No open tasks."
    if key in {"/help","help"}:
        return ("Try /search DNS, /recap, Save that as a note or Remind me tomorrow at 6 pm to study.\nTry /workflows, Run Study mode, Open Notepad and Calculator or /battery.\nTry /today, /pins, /recall DNS or Remind me every day at 18:30 to study.\nUse /brief, /health, /files lab, Open Notepad or Add task: Review DNS.\nTry “Show my tasks”, “Check my PC” or “Check my network”.\n"
                "Use /find followed by a topic, or say Search my notes for DNS.\n"
                "For example, /find DNS. Use /checkall to run all four example checks. These tools work offline. Other questions use the selected AI provider.")
    if key=="/find" or key.startswith("/find "):
        return "\n\n".join(search(db,text[5:].strip())) or "No matching lines. Try /find followed by a keyword from your notes."
    return None
