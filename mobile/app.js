"use strict";
const $=id=>document.getElementById(id);
let ai="off",token="",busy=false,note=false;
function status(s){$("status").textContent=s}
function lock(){
 $("pocket-export").hidden=true;$("pocket-export").onclick=null;
 $("focus-title").textContent=$("focus-detail").textContent="";
 ai="off";$("thread").replaceChildren();$("question").reset();$("chat").hidden=true;
 token="";$("workspace").hidden=$("logout").hidden=true;$("login").hidden=false;
 $("tasks").replaceChildren();$("routines").replaceChildren();$("pc").textContent="";
 $("login").reset();$("entry").reset();
}
async function post(path,body={}){
 const headers={"Content-Type":"application/json","X-Nexus-Mobile":"1"};
 if(token)headers.Authorization="Bearer "+token;
 const result=await fetch(path,{method:"POST",body:JSON.stringify(body),cache:"no-store",headers,signal:AbortSignal.timeout(path==="/ask"?145000:15000)});
 if([401,403].includes(result.status))lock();
 const data=await result.json();
 if(!result.ok)throw Error(typeof data.detail==="string"?data.detail:"Check the fields and try again.");
 return data;
}
async function act(fn){
 if(busy)return;
 busy=true;
 const buttons=document.querySelectorAll("button,input,textarea");
 buttons.forEach(b=>b.disabled=true);
 try{await fn()}catch(e){status(e.name==="TypeError"||e.name==="TimeoutError"?"Connection interrupted. Check the laptop and refresh before repeating a save.":e.message)}
 finally{busy=false;buttons.forEach(b=>b.disabled=false)}
}
function row(root,title,sub,click){
 const box=document.createElement("div"),body=document.createElement("div"),detail=document.createElement("div");
 box.className="row";body.textContent=title;detail.className="muted";detail.textContent=sub;body.append(detail);box.append(body);
 if(click){const btn=document.createElement("button");btn.textContent="Done";btn.onclick=()=>act(click);box.append(btn)}
 $(root).append(box);
}
function pocketFocus(data,now){
 const next=data.tasks[0],routine=data.routines.find(r=>!r.done);
 const overdue=data.tasks.filter(t=>t.due&&Date.parse(t.due)<=now).length;
 const left=data.routines.filter(r=>!r.done).length;
 const title=overdue?next.title:routine?routine.at+" · "+routine.title:next?next.title:"All caught up";
 return [title,overdue+" overdue · "+left+" routines left · "+data.tasks.length+" open tasks shown"];
}
async function sync(){
 const data=await post("/sync");
 if(!token||document.hidden)return;
 $("workspace").hidden=$("logout").hidden=false;$("login").hidden=true;
 const focus=pocketFocus(data,Date.now());$("focus-title").textContent=focus[0];$("focus-detail").textContent=focus[1];
 $("pc").textContent="PC · CPU "+data.pc.cpu+"% · RAM "+data.pc.ram+"% · "+data.pc.free+" GiB free";
 for(const key of ["tasks","routines"])$(key).replaceChildren();
 const dated=data.tasks.filter(t=>t.due);
 $("pocket-export").hidden=!dated.length;
 $("pocket-export").onclick=()=>{
  if(!token||document.hidden||busy)return;
  if(!confirm("Export "+dated.length+" displayed task titles and due times to a calendar file? Files may sync outside NEXUS."))return;
  try{saveCalendar(dated)}catch(e){status(e.message)}
 };
 for(const t of data.tasks)row("tasks",t.title,t.due?new Date(t.due).toLocaleString():"Unscheduled",async()=>{
  if(!confirm("Complete this task on your laptop?"))return;
  await post("/done/"+t.id,{title:t.title,created:t.created,done:true});await sync();
 });
 if(!data.tasks.length)$("tasks").textContent="No open tasks.";
 $("routine-label").textContent="Routines · "+data.day;
 for(const r of data.routines)row("routines",r.title,r.at+" laptop time · "+(r.done?"Completed":"Scheduled"));
 if(!data.routines.length)$("routines").textContent="None scheduled today.";
 status("Connected · Updated "+new Date().toLocaleTimeString());
}
$("login").onsubmit=e=>{e.preventDefault();act(async()=>{
 const result=await post("/pair",{code:$("code").value});$("code").value="";token=result.token;
 ai=result.ai;$("jump-chat").hidden=ai==="off";$("chat").hidden=ai==="off";
 $("ai-label").textContent=ai==="groq"?"Pocket · Groq":"Pocket · Ollama";
 $("ask").textContent=ai==="groq"?"Ask Groq":"Ask Ollama";
 $("history").checked=false;$("ai-state").textContent="";
 $("workspace").hidden=$("logout").hidden=false;$("login").hidden=true;await sync();
})};
$("logout").onclick=()=>act(async()=>{try{await post("/logout");status("Signed out.")}finally{lock()}});
$("refresh").onclick=()=>act(sync);
function mode(value){
 note=value;$("note").classList.toggle("chosen",note);$("task").classList.toggle("chosen",!note);
 $("title").maxLength=note?100:300;$("title").placeholder=note?"Note title":"What needs doing?";
 $("content").hidden=!note;$("content").required=note;$("date-wrap").hidden=note;$("save").textContent=note?"Save note to PC":"Add task";
}
$("task").onclick=()=>mode(false);$("note").onclick=()=>mode(true);
$("entry").onsubmit=e=>{e.preventDefault();act(async()=>{
 const title=$("title").value.trim(),date=$("date").value;
 if(note)await post("/note",{label:title,content:$("content").value});
 else await post("/task",{title,due:date?new Date(date).toISOString():null});
 $("entry").reset();await sync();status(note?"Note saved on laptop.":"Task saved on laptop.");
})};
document.addEventListener("visibilitychange",()=>{
 if(token){if(document.hidden)$("workspace").hidden=true;else act(sync)}
});
window.addEventListener("pagehide",lock);
setInterval(()=>{if(token&&!document.hidden)act(sync)},60000);
function bubble(label,text){
 const item=document.createElement("div"),title=document.createElement("small"),body=document.createElement("div");
 title.textContent=label;body.textContent=text;item.append(title,body);$("thread").append(item);
 while($("thread").childElementCount>8)$("thread").firstElementChild.remove();
 $("thread").scrollTop=$("thread").scrollHeight;
}
$("question").onsubmit=e=>{
 e.preventDefault();
 const message=$("prompt").value.trim(),history=$("history").checked,style=$("mode").value;
 if(!message||!token||ai==="off")return;
 const consent=ai==="groq";
 if(consent&&!confirm("Send this question"+(history?" and up to two recent Pocket exchanges":"")+" to Groq? This uses the shared laptop quota."))return;
 const before=token;
 act(async()=>{
  $("ai-state").textContent="Waiting for the laptop…";
  try{
   const r=await post("/ask",{message,history,style,consent});
   if(token!==before)return;
   bubble("You",message);bubble("NEXUS",r.answer);
   $("prompt").value="";$("ai-state").textContent="Temporary chat · no desktop history";
  }catch(e){$("ai-state").textContent="Could not complete the request.";throw e}
  finally{$("history").checked=false}
 });
};
$("forget").onclick=()=>act(async()=>{
 await post("/forget");$("thread").replaceChildren();$("question").reset();$("ai-state").textContent="Pocket conversation cleared.";
});

document.querySelectorAll("#pocket-nav button").forEach(b=>{
 b.onclick=()=>$(b.dataset.target).scrollIntoView({block:"start"});
});
