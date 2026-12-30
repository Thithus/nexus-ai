"use strict";
(()=>{
 const el=id=>document.getElementById("agent-"+id);
 let preview=null,working=false;
 const status=s=>el("status").textContent=s;
 const links={day:"day",pc:"system",network:"system",tasks:"tasks",task:"tasks",tickets:"desk",pins:"memory",note:"memory"};
 function invalidate(){
  const old=preview;
  preview=null;
  el("actions").hidden=true;
  if(old)api("agent/cancel","POST",{key:old.key,confirm:false}).catch(()=>{});
  el("heading").textContent="Plan preview";
  clear("agent-list").append(node("p","Preview your request to see the proposed steps."));
  status("");
 }
 function mode(){
  invalidate();
  const provider=el("provider").value;
  el("mode").textContent=provider==="offline"?
   "Try “show my tasks”, “find DNS”, “show pinned notes”, “add task: …” or “remember that …”. Reads run before saves. Search includes chats and tickets.":
   "Only your typed goal goes to "+(provider==="local"?"Ollama on this laptop.":"Groq after confirmation.")+" The model can propose local reads and draft task titles. Save drafts separately.";
 }
 async function history(){
  const list=await api("agent/history"),root=clear("agent-history");
  if(!list.length)empty(root,"No runs yet.");
  for(const r of list)root.append(item(r.tools,r.outcome+" · "+r.provider+" · "+new Date(r.created).toLocaleString()).e);
 }
 async function work(fn){
  if(working)return;
  working=true;
  const controls=[...document.querySelectorAll("#agent button,#agent select,#agent textarea"),$("home-agent")];
  controls.forEach(b=>b.disabled=true);
  try{await fn()}catch(e){status(e.message||"Check the connection and run history before retrying.")}
  finally{controls.forEach(b=>b.disabled=false);working=false}
 }
 el("provider").onchange=mode;
 el("goal").oninput=invalidate;
 el("clear").onclick=()=>{el("goal").value="";el("provider").value="offline";mode()};
 el("cancel").onclick=()=>{invalidate();status("Cancelled. No tools ran.")};
 for(const b of el("examples").querySelectorAll("button"))b.onclick=()=>{
  el("provider").value="offline";mode();el("goal").value=b.dataset.example;el("goal").focus()
 };
 $("home-agent").onclick=()=>safe(async()=>{
  const text=$("home-text").value.trim();
  if(text.length>900)throw Error("Use up to 900 characters for an agent request.");
  if(text&&el("goal").value.trim()&&!confirm("Replace your current agent draft?"))return;
  if(text){el("provider").value="offline";mode();el("goal").value=text}
  await go("agent");el("goal").focus();
 });
 el("form").onsubmit=e=>{
  e.preventDefault();
  work(async()=>{
   invalidate();
   const goal=el("goal").value.trim(),provider=el("provider").value;
   if(provider==="groq"&&!confirm("Send the typed goal to Groq for planning? The goal may contain private details. Tool results stay local."))return status("Cancelled before sending.");
   status("Preparing a preview…");
   preview=await api("agent/preview","POST",{goal,provider,consent:provider==="groq"});
   const list=clear("agent-list");
   preview.steps.forEach((s,i)=>{
    const card=node("div",undefined,"agent-step");
    card.append(node("small",(i+1)+" · "+(s.write?"SAVE LOCALLY":(["draft","study"].includes(s.kind)?"DRAFT ONLY":"READ ONLY"))),node("strong",s.label));
    if(s.value)card.append(node("pre",s.value));
    list.append(card)
   });
   el("actions").hidden=false;
   status("Review every step. Approval expires after 3 minutes. New tasks also appear on paired phones.");
  });
 };
 el("run").onclick=()=>work(async()=>{
  if(!preview)return;
  const plan=preview;
  if(plan.steps.some(s=>s.write)&&!confirm("Save the listed tasks or notes to your local NEXUS database?"))return;
  preview=null;el("actions").hidden=true;
  status("Running approved steps…");
  try{
   const result=await api("agent/run","POST",{key:plan.key,confirm:true});
   const list=clear("agent-list");
   el("heading").textContent="Results";
   for(const s of result.results){
    const card=node("div",undefined,"agent-step");
    card.append(node("strong",s.label),node("pre",s.text));
    if(links[s.kind])card.append(button("Open workspace",()=>go(links[s.kind])));
    if(["draft","study"].includes(s.kind))card.append(button("Edit and schedule tasks",()=>openPlan(s.text),"primary"));
    list.append(card);
   }
   status("Completed · "+result.results.length+" steps. Drafts require a separate save.");
  }finally{safe(history);safe(refreshOverview)}
 });
 window.loadAgentRuns=history;
 mode();
})();
