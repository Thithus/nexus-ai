"use strict";
(()=>{
 const el=id=>document.getElementById("az-"+id);
 let snapshot=null,approval="";
 function reset(){
  snapshot=null;approval="";
  el("confirm").hidden=el("result").hidden=el("exercise").hidden=true;
  for(const id of ["name","types","regions","checks","date","answer","source","stats"])el(id).replaceChildren();
  el("status").textContent="View cleared. Azure CLI sign-in is unchanged.";
 }
 function bars(id,values,total){
  const list=el(id);
  for(const [name,count] of Object.entries(values).sort((a,b)=>b[1]-a[1])){
   const row=node("div"),bar=node("progress");
   bar.max=total;bar.value=count;
   row.append(node("span",name+" · "+count),bar);list.append(row);
  }
  if(!total)list.append(node("p","No resources returned."));
 }
 function render(d){
  reset();snapshot=d;
  el("result").hidden=false;el("exercise").hidden=!d.demo;
  el("source").textContent=d.demo?"Practice lab · synthetic":"Azure · live snapshot";
  el("date").textContent=d.created;
  el("status").textContent=d.demo?"Practice data only. No Azure connection.":"One-time read complete. No automatic refresh.";
  for(const [name,n] of [["Resources",d.total],["Groups represented",d.groups],["Regions / global",Object.keys(d.regions).length],["Review prompts",d.checks.length]]){
   const tile=node("div");tile.append(node("small",name),node("strong",String(n)));el("stats").append(tile);
  }
  bars("types",d.types,d.total);bars("regions",d.regions,d.total);
  for(const c of d.checks)el("checks").append(item(c.kind+" × "+c.count,c.step).e);
  if(!d.checks.length)el("checks").append(node("p","No built-in prompt matched. Check usage directly in Azure."));
 }
 async function request(action){
  const key=approval;
  if(action==="account"&&!confirm("Use Azure CLI to check the active subscription on this computer? This may contact Microsoft. No resources will be changed."))return;
  reset();
  const buttons=["demo","live","read","clear","cancel"];
  buttons.forEach(id=>el(id).disabled=true);
  el("status").textContent=action==="demo"?"Loading practice lab…":"Waiting for Azure CLI…";
  try{
   const data=await api("azure/review","POST",{action,consent:action!=="demo",approval:action==="inventory"?key:""});
   if(action==="account"){
    approval=data.approval;
    el("name").textContent=data.name+" · ID ending "+data.suffix;
    el("confirm").hidden=false;
    el("status").textContent="Check the account below before reading resources.";
   }else render(data);
  }catch(e){el("status").textContent=e.message}
  finally{buttons.forEach(id=>el(id).disabled=false)}
 }
 function summary(d){
  const section=obj=>Object.entries(obj).map(([k,v])=>k+" · "+v).join("\n");
  return [d.demo?"NEXUS · Synthetic Azure practice lab":"NEXUS · Azure inventory",d.created,
   d.total+" resources · "+d.groups+" represented groups","Visible resources only. No billing or free allowance data.",
   "TYPES",section(d.types),"REGIONS",section(d.regions),"REVIEW",...d.plan].join("\n\n");
 }
 el("demo").onclick=()=>request("demo");
 el("live").onclick=()=>request("account");
 el("read").onclick=()=>request("inventory");
 el("clear").onclick=el("cancel").onclick=reset;
 el("plan").onclick=()=>openPlan(snapshot.plan.map(x=>(snapshot.demo?"Practice · ":"")+x).join("\n"));
 el("export").onclick=()=>downloadText("NEXUS-Azure-review.txt",summary(snapshot));
 for(const answer of ["yes","no"])el(answer).onclick=()=>{
  el("answer").textContent=(answer==="no"?"Correct. ":"Check again. ")+"Review the VM allocation state, disks, IP addresses, storage and log ingestion separately. Inventory alone cannot confirm your bill.";
 };
})();
