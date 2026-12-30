"""Local credential configuration. No network requests and no secret echo."""
import getpass
import os
from pathlib import Path
import re
import sys

root=Path(__file__).resolve().parent.parent
target=root/".env"
print("Groq is optional. Its Cloud Services require age 18+.")
print("Use only an eligible Free-tier account. Do not add a payment method.")
print("https://console.groq.com/docs/legal/services-agreement")
print("https://console.groq.com/docs/billing-faqs")
if input("Confirm you are 18+ and using an eligible Free account (type YES): ").strip()!="YES":
    sys.exit("No settings changed. Offline and Ollama modes remain available.")
if not sys.stdin.isatty():
    sys.exit("Use an interactive terminal.")
key=getpass.getpass("Paste your Groq API key (hidden): ").strip()
if not re.fullmatch(r"[A-Za-z0-9_-]{20,300}",key):
    sys.exit("Invalid key format. No settings changed.")
old=target.read_text(encoding="utf-8-sig") if target.exists() else (root/".env.example").read_text(encoding="utf-8")
updates={"NEXUS_ENABLE_CLOUD":"1","NEXUS_GROQ_FREE_CONFIRMED":"1","NEXUS_GROQ_KEY":key}
lines=[line for line in old.splitlines() if line.split("=",1)[0].strip() not in updates]
temp=target.with_suffix(".tmp")
with temp.open("x",encoding="utf-8") as f:
    f.write("\n".join(lines+[k+"="+v for k,v in updates.items()])+"\n")
os.replace(temp,target)
print("Groq configured. Start NEXUS and select Groq in Assistant. Never share .env.")
