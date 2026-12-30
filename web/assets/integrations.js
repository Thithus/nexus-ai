"use strict";
function actionLines(text){
 const seen=new Set(),rows=[];
 for(const [i,raw] of text.split(/\r?\n/).entries()){
  const line=raw.trim();
  if(!line||seen.has(line.toLowerCase()))continue;
  if(!/\b(please|action required|follow[ -]?up|deadline|due|submit|confirm|schedule|review|respond|send|complete|attend|remind|pay by|reply|todo|must|by (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d))\b|\[\s*\]/i.test(line))continue;
  rows.push({line,number:i+1});seen.add(line.toLowerCase());
  if(rows.length===12)break;
 }
 return rows;
}
function mailLink(to,subject,body){
 if(!/^[a-z0-9._+-]+@[a-z0-9.-]+\.[a-z]{2,}$/i.test(to)||/[\r\n\x00]/.test(subject))throw Error("Use one simple email address and a single-line subject.");
 if(!body.trim())throw Error("Enter a message first.");
 const link="mailto:"+encodeURIComponent(to).replace("%40","@")+"?subject="+encodeURIComponent(subject)+"&body="+encodeURIComponent(body.replace(/\r?\n/g,"\r\n"));
 if(link.length>1800)throw Error("This draft is too long for a mail link. Use Copy text instead.");
 return link;
}
(()=>{
 const tell=(id,msg)=>$(id).textContent=msg;
 const wire=(id,out,fn)=>$(id).onclick=async()=>{try{await fn()}catch(e){tell(out,e.message)}};
 const draft=$("draft-body"),source=$("source-body");
 let subject="",sourceId=0,calId=0,refresh=0;
 const scroll=id=>$(id).scrollIntoView({block:"start"});
 $("jump-mail").onclick=()=>scroll("source-pane");
 $("jump-cal").onclick=()=>scroll("calendar-pane");
 async function read(file,kind){
  if(!file||file.size>42000||!file.size)throw Error("Choose a nonempty file up to 42 KB.");
  const bytes=new Uint8Array(await file.arrayBuffer());
  let data="";for(const n of bytes)data+=String.fromCharCode(n);
  return api("integrations/read","POST",{kind,data:btoa(data)});
 }
 function replaceSource(){
  return !source.value||confirm("Replace current source text?");
 }
 function fill(title,body,short=false){
  subject=title;source.value=body.slice(0,20000);clear("source-results");
  tell("source-info",title+(short||body.length>20000?" · First 20,000 characters only":""));
 }
 source.oninput=()=>{sourceId++;clear("source-results");subject="";tell("source-info","")};
 $("source-clear").onclick=()=>{sourceId++;fill("","");$("eml-file").value=""};
 $("eml-file").onchange=async e=>{
  const file=e.target.files[0];e.target.value="";
  if(!file||!replaceSource())return;
  const n=++sourceId;
  try{const m=await read(file,"mail");if(n===sourceId)fill(m.subject,m.body,m.truncated)}
  catch(err){if(n===sourceId)tell("source-info",err.message)}
 };
 async function loadDoc(id){
  if(!id)throw Error("Select a document first.");
  if(!replaceSource())return;
  const n=++sourceId,d=await api("documents/"+id);
  if(n===sourceId)fill(d.title,d.content);
 }
 window.documentFollowups=async file=>{
  await go("integrations");$("source-doc").value=String(file.id);
  await loadDoc(file.id);$("find-actions").click();scroll("source-pane");
 };
 wire("source-load","source-info",()=>loadDoc($("source-doc").value));
 $("find-actions").onclick=()=>{
  const rows=actionLines(source.value),list=clear("source-results");
  tell("source-info",rows.length?"English keyword matches · review dates and wording before saving.":"No keyword matches. Select text manually to save a note.");
  for(const r of rows){
   const card=item("Line "+r.number,r.line.slice(0,500));
   card.e.append(button("Draft task",()=>capture("task",r.line)),button("Draft note",()=>capture("note",r.line.slice(0,4000))));
   list.append(card.e);
  }
 };
 $("source-note").onclick=()=>{
  const text=source.value.slice(source.selectionStart,source.selectionEnd).trim();
  if(!text||text.length>4000)return tell("source-info","Select 1 to 4,000 characters from the source.");
  capture("note",text);
 };
 const templates={request:"Could you please provide more information about ",follow:"I am following up on my earlier message about ",confirm:"Thank you for your message. I confirm that I have received it."};
 const setBody=body=>{if(draft.value&&!confirm("Replace the current message draft?"))return false;draft.value=body;return true};
 for(const [name,text] of Object.entries(templates))$("draft-"+name).onclick=()=>setBody("Hello,\n\n"+text+"\n\nKind regards,\n");
 $("source-reply").onclick=()=>{
  if((draft.value||$("draft-to").value||$("draft-subject").value)&&!confirm("Replace the current draft and clear the recipient?"))return;
  $("draft-to").value="";$("draft-subject").value=subject?("Re: "+subject).slice(0,180):"";
  draft.value="Hello,\n\nThank you for your message.\n\nKind regards,\n";scroll("draft-pane");$("draft-to").focus();
 };
 $("draft-clear").onclick=()=>{for(const id of ["draft-to","draft-body","draft-subject","draft-info"])$(id).value="";tell("draft-info","")};
 wire("draft-open","draft-info",()=>{
  const to=$("draft-to").value.trim(),link=mailLink(to,$("draft-subject").value,draft.value);
  if(confirm("Share the displayed subject and message with your configured email app for "+to+"? You decide whether to send.")){
   tell("draft-info","If no compose window appears, use Copy text.");location.href=link;
  }
 });
 const draftText=()=>[$("draft-subject").value,draft.value].filter(Boolean).join("\n\n").trim();
 wire("draft-copy","draft-info",async()=>{
  if(!draftText())throw Error("Write a draft first.");
  await navigator.clipboard.writeText(draftText());tell("draft-info","Subject and message copied.");
 });
 $("draft-save").onclick=()=>capture("note",draftText());
 function choice(list,title,data){
  const box=node("input"),label=node("label");box.type="checkbox";box.record=data;
  label.append(box,node("span",title));list.append(label);
 }
 const chosen=id=>Array.from($(id).querySelectorAll("input:checked"),b=>b.record);
 $("ics-file").onchange=async e=>{
  const n=++calId,file=e.target.files[0];e.target.value="";
  const list=clear("ics-list");$("ics-import").disabled=true;
  try{
   const r=await read(file,"calendar");if(n!==calId)return;
   for(const t of r.events)choice(list,t.title+" · "+time(t.due)+" · "+t.label,{title:t.title,due:t.due});
   tell("ics-info",r.events.length+" available · "+r.skipped+" skipped. Select the events to import.");
   $("ics-import").disabled=!r.events.length;
  }catch(err){if(n===calId)tell("ics-info",err.message)}
 };
 wire("ics-import","ics-info",async()=>{
  const tasks=chosen("ics-list");
  if(!tasks.length)throw Error("Select at least one event.");
  if(!confirm("Create up to "+tasks.length+" tasks? These may appear on your paired phone."))return;
  $("ics-import").disabled=true;$("ics-file").disabled=true;
  try{
   const r=await api("integrations/tasks","POST",{tasks});
   tell("ics-info",r.added+" tasks added · "+r.duplicates+" duplicates skipped.");clear("ics-list");
  }finally{$("ics-file").disabled=false;$("ics-import").disabled=!$("ics-list").childElementCount}
  await loadIntegrations();
 });
 window.loadIntegrations=async()=>{
  const n=++refresh,[docs,tasks]=await Promise.all([api("documents"),api("tasks")]);if(n!==refresh)return;
  const menu=$("source-doc"),old=menu.value;menu.replaceChildren(new Option("Choose a document",""));
  for(const d of docs)menu.append(new Option(d.title,String(d.id)));
  if(docs.some(d=>String(d.id)===old))menu.value=old;
  const list=clear("ics-tasks");
  for(const t of tasks)if(!t.done&&t.due)choice(list,t.title+" · "+time(t.due),t);
  if(!list.childElementCount)empty(list,"No open tasks with a due date.");
 };
 wire("ics-export","ics-export-info",()=>{saveCalendar(chosen("ics-tasks"));tell("ics-export-info","Calendar download requested.")});
 wire("ics-refresh","ics-export-info",()=>loadIntegrations());
})();
