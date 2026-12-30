"use strict";
(()=>{
 const pick=[...document.querySelectorAll("#job-checks input")];
 const names={tasks:"Tasks",pc:"PC status",network:"Network",battery:"Battery"};
 const templates={
  morning:["Morning check","08:00","always",""],
  deadlines:["Overdue review","17:00","overdue","Review overdue tasks"],
  disk:["Storage guard","18:00","storage","Review free storage on my laptop"]
 };
 let generation=0,working=false;
 const feedback=text=>$("job-feedback").textContent=text;
 function change(){
  $("job-week").hidden=$("job-repeat").value!=="weekly";
  const checks=pick.filter(x=>x.checked).map(x=>x.value);
  const smart={always:["tasks","pc","battery"],overdue:["tasks"],memory:["pc","battery"],storage:["pc"]};
  $("job-steps").textContent="Report · "+(checks.includes("smart")?smart[$("job-if").value]:checks).map(k=>names[k]).join(" + ");
  feedback("");
 }
 for(const box of pick)box.onchange=()=>{
  if(box.checked)for(const b of pick)if((box===pick[0])!==(b===pick[0]))b.checked=false;
  if(!pick.some(b=>b.checked))pick[0].checked=true;
  change();
 };
 $("job-form").oninput=change;
 for(const [key,[title,time,condition,task]] of Object.entries(templates)){
  $("job-"+key).onclick=()=>{
   $("job-form").reset();
   $("job-name").value=title;$("job-time").value=time;
   $("job-if").value=condition;$("job-task").value=task;change();
   feedback("Template loaded. Preview or enable the schedule.");
  };
 }
 function rule(){
  return {name:$("job-name").value.trim(),at:$("job-time").value,repeat:$("job-repeat").value,
   weekday:$("job-day").selectedIndex,condition:$("job-if").value,
   checks:pick.filter(b=>b.checked).map(b=>b.value),task:$("job-task").value.trim(),
   workflow:Number($("job-flow").value)||null};
 }
 function approval(data){
  return data.name+" · "+data.repeat+(data.repeat==="weekly"?" "+$("job-day").options[data.weekday].textContent:"")+" at "+data.at+
   "\nCondition: "+$("job-if").selectedOptions[0].textContent+"\n"+$("job-steps").textContent+
   (data.task?"\nCreate if no matching task is open: "+data.task:"")+"\nMay run immediately within the 10-minute window. No Windows actions run automatically.";
 }
 async function work(fn){
  if(working)return;
  working=true;
  try{await fn()}catch(e){feedback(e.message)}finally{working=false}
 }
 $("job-test").onclick=()=>work(async()=>{
  if(!$("job-form").reportValidity())return;
  const r=await api("jobs/preview","POST",rule());
  feedback("Preview · "+r.state+" · "+r.report+"\nNothing saved.");
 });
 bindForm("job-form",()=>work(async()=>{
  const data=rule();
  if(!confirm("Enable this automation?\n"+approval(data)))return;
  await api("jobs","POST",data);
  $("job-form").reset();change();feedback("Enabled. Select Run now to test it.");
  await loadJobs();
 }));
 async function loadJobs(){
  const token=++generation;
  const [state,control]=await Promise.all([api("jobs"),api("control")]);
  if(token!==generation)return;
  const old=$("job-flow").value,menu=clear("job-flow");
  menu.append(new Option("None",""));
  for(const flow of control.saved)menu.append(new Option(flow.name,String(flow.id)));
  if(control.saved.some(f=>String(f.id)===old))menu.value=old;
  const list=clear("job-list"),history=clear("job-runs");
  if(!state.jobs.length)empty(list,"No schedules yet. Try Morning check.");
  if(!state.runs.length)empty(history,"No runs yet.");
  for(const j of state.jobs){
   const r=j.rule,path="jobs/"+j.id;
   const next=j.enabled?"Next · "+(j.eta||"Pending").replace("T"," "):"Paused";
   const last=state.runs.find(x=>x.job_id===j.id);
   const row=item(r.name,next+" · "+r.repeat+" · "+r.condition+" · "+j.steps.map(k=>names[k]).join(" + "));
   if(r.task)row.b.append(node("p","Follow-up · "+r.task));
   if(last)row.b.append(node("p","Last run · "+last.state+" · "+time(last.stamp)));
   const bar=node("div",undefined,"quick");
   if(j.enabled)bar.append(button("Run now",()=>work(async()=>{
    if(r.task&&!confirm("If the condition is met, add this task unless already open?\n"+r.task))return;
    const result=await api(path+"/run","POST",{});
    feedback(result.state+" · "+result.report);$("job-log").open=true;
    await loadJobs();
   })));
   bar.append(button(j.enabled?"Pause":"Resume",()=>work(async()=>{
    if(!j.enabled&&!confirm("Resume this schedule? It may run immediately within its time window."))return;
    await api(path,"PATCH",{enabled:!j.enabled});await loadJobs();
   })),button("Delete",()=>work(async()=>{
    if(!confirm("Remove this automation and its run history? Existing tasks will stay."))return;
    await api(path,"DELETE");await loadJobs();
   }),"danger"));
   if(r.workflow){
    const flow=control.saved.find(f=>f.id===r.workflow);
    row.b.append(node("p",flow?"Manual workflow · "+flow.name:"Linked workflow removed."));
    if(flow&&last?.state==="Completed")bar.append(button("Review workflow",async()=>{
     await go("control");await runSteps(flow.steps);
    }));
   }
   row.e.append(bar);list.append(row.e);
  }
  for(const run of state.runs){
   const job=state.jobs.find(j=>j.id===run.job_id);
   const row=item((job?.rule.name||"Automation")+" · "+run.state,time(run.stamp)+" · "+run.source);
   row.b.append(node("p",run.report));history.append(row.e);
  }
 }
 window.loadJobs=loadJobs;$("jobs-refresh").onclick=()=>safe(loadJobs);
 setInterval(()=>{if(page==="pulse"&&!document.hidden&&!working&&!$("jobs-board").contains(document.activeElement))safe(loadJobs)},30000);
 change();
})();
