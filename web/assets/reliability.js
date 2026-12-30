"use strict";
(()=>{
 let enabled=false,busy=false,serial=0;
 const output=text=>$("health-result").textContent=text;
 const fmt=n=>(n/1048576).toFixed(1)+" MiB";
 const state=b=>b?"on":"off";
 async function refresh(){
  const n=++serial;
  const r=await api("reliability");
  if(n!==serial)return;
  enabled=r.enabled;
  $("health-toggle").textContent=enabled?"Pause daily backups":"Enable daily backups";
  $("health-toggle").disabled=false;
  const summary=clear("health-summary");
  summary.append(node("strong","Daily backups "+state(enabled)+(r.failed?" · Last scheduled check failed":r.busy?" · Working…":"")),
    node("p",r.count+" backups · Main database "+fmt(r.size)+" · "+gb(r.free)+" free"),
    node("p","Latest automatic copy · "+(r.automatic||"None yet")),
    node("p","Latest backup · "+(r.latest||"None yet")));
  $("health-access").textContent="Phone "+r.phone+" · Cloud setting "+state(r.cloud)+" · Launches "+state(r.launch)+" · Shortcuts "+state(r.shortcuts)+" · Approved folders "+r.folders;
 }
 window.loadReliability=refresh;
 function action(id,fn){
  $(id).onclick=async()=>{
   if(busy)return;
   busy=true;$(id).disabled=true;output("Working…");
   try{const result=await fn();await refresh();output(result||"Status refreshed.")}
   catch(err){output(err.message)}
   finally{busy=false;$(id).disabled=false}
  };
 }
 action("health-refresh",async()=>{});
 action("health-backup",async()=>{
  const r=await api("reliability/backup","POST",{});
  return "Verified manual backup · "+r.name;
 });
 action("health-check",async()=>{
  const r=await api("reliability/check","POST",{});
  return r.latest?"Database and latest backup passed · "+r.latest:"Live database passed. No backup found.";
 });
 action("health-toggle",async()=>{
  if(enabled&&!confirm("Pause future automatic snapshots? Existing files will remain."))return "No changes.";
  await api("reliability","PUT",{enabled:!enabled});
  return enabled?"Daily backups paused.":"Enabled. Checked within 15 minutes or on next startup.";
 });
 action("health-restrict",async()=>{
  if(!confirm("Revoke phone access, app launches, Windows shortcuts and approved folders? Unsaved permission edits will be discarded."))return "Cancelled.";
  await api("reliability/restrict","POST",{});
  $("phone-code").textContent="";
  await loadPermissions();
  return "Access revoked. Stop PHONE.cmd separately with Ctrl+C.";
 });
})();
