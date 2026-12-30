"use strict";
(()=>{
 const tips={
  overview:"Type a goal and choose Agent for a preview, or Chat to review your draft. Use the sliders to hide panels. Ctrl+K searches pages and saved records.",
  day:"Set up routines and mark today's progress. Check Tasks & reminders for deadlines beyond today.",
  chat:"Choose Offline tools and send /checkall. Open Voice agent & dictation for spoken shortcuts. For AI questions choose a configured provider and review any shared context.",
  agent:"Try Morning check, then Preview steps. Read each item before approval. Study DNS prepares an editable study plan.",
  tasks:"Create a task and optionally add a local deadline. Use Open or Overdue to focus. Reopen a completed task by clearing its checkbox.",
  pulse:"Preview Morning check without saving. Scheduled reports need the laptop awake and the server running. Windows workflows still require your approval.",
  memory:"New card saves a goal or preference. Type a question in Assistant and choose Review memory. For document search import example-lab.txt and try /find DNS.",
  integrations:"Choose sample-message.eml and Find follow-ups, or preview sample-calendar.ics. Review every external handoff.",
  control:"Try Daily check for a read-only preview. Enable only the permissions you need under Profile & settings. Review the requested steps each time.",
  system:"Compare readings over time. Generate a report to review memory use. Shared process pages can overlap.",
  phone:"Use the same Tailscale account on both devices. Create a pairing code, run PHONE.cmd and use its HTTPS link in Safari. Never publish the desktop port.",
  profile:"Check database & latest backup before a major change. Review desktop permissions and phone access. Save profile and permission changes separately.",
  audit:"Inspect local activity and outcomes. Keep exported reports private and remove personal details from screenshots.",
  soc:"Use Practice cases to investigate a synthetic incident. Review evidence before recording a classification. Export only sanitized examples.",
  desk:"Start with a sample support ticket. Record symptoms, checks and results. Keep personal information out of practice data.",
  azure:"Try practice lab without an account. Live inventory requires a separate Azure CLI login. Check billing in Azure itself.",
  lab:"Import only a trusted snapshot from your own optional Ubuntu lab. Disable this sidebar item from Profile & settings when unused."
 };
 const dialog=$("guide-box");
 $("guide-open").onclick=()=>{
  voice.stop();
  $("guide-title").textContent=headings[page];
  $("guide-tip").textContent=tips[page];
  $("guide-version").textContent="NEXUS AI  "+(config?.version||"3.0");
  const list=clear("guide-links");
  for(const [target,desc] of [["agent","Preview a morning check"],["chat","Ask a question or speak"],["memory","Save a memory card"],["pulse","Schedule a check"],["profile","Verify a backup"]]){
   if(target===page)continue;
   const b=button(desc,async()=>{dialog.close();await go(target)});
   b.prepend(node("small",headings[target]));list.append(b);
  }
  dialog.showModal();
 };
 $("guide-close").onclick=()=>dialog.close();
 $("guide-check").onclick=async()=>{
  const out=$("guide-result");
  $("guide-check").disabled=true;out.textContent="Checking local services…";
  try{
   const [info,health]=await Promise.all([api("status"),api("reliability")]);
   const check=await api("reliability/check","POST",{});
   out.textContent=["Server "+info.version+" online","Database passed",check.latest?"Latest copy passed":"No backup yet",
    health.failed?"Scheduled backup needs attention":health.enabled?"Daily backup on":"Daily backup paused",
    "Phone "+health.phone].join(" · ");
  }catch(e){out.textContent=e.message}
  finally{$("guide-check").disabled=false}
 };
})();
