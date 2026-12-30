"use strict";
(()=>{
const by=id=>document.getElementById("soc-"+id);
let active=null,examples=[],pending=false;
const status=text=>by("status").textContent=text;
const reset=()=>{
 active=null;by("training").hidden=by("result").hidden=true;
 by("notes").value=by("filter").value=by("choice").value="";
 by("disposition").selectedIndex=0;
 for(const id of ["risk","origin","metrics","feedback","limit","signals","events","sample"])by(id).replaceChildren();
 status("Choose Practice cases to begin.");
};
function replaceOK(){
 return !by("notes").value.trim()||confirm("Clear your current analyst notes and review?");
}
const describe=r=>[r.at,"#"+r.record,r.event,r.label||"",r.account,r.source,"type "+(r.type||"-")].join("  ");
function timeline(){
 if(!active)return;
 const q=by("filter").value.trim().toLowerCase();
 by("events").textContent=active.timeline.map(describe).filter(line=>line.toLowerCase().includes(q)).join("\n")||"No matching events.";
}
function report(data,disposition,notes,full){
 const lines=["NEXUS AI  |  Sign-in review",data.source,"Generated "+data.created,
 "Review priority · "+data.priority,"Analyst classification · "+disposition,
 data.timeline.length+" records · "+data.missing+" sign-ins missing grouping fields",
 "Event counts · "+Object.entries(data.counts).map(([id,n])=>id+" × "+n).join(", "),
 "Scope · Sample only. A finding does not establish compromise. Missing activity cannot be ruled out.",
 "Method · Three failures in ten minutes grouped by account, source and logon type. Success resets the group. Lockouts and log clearing are assessed separately.",
 "", "FINDINGS"];
 if(!data.findings.length)lines.push("No configured rule matched.");
 const limit=full?data.findings.length:15;
 for(const f of data.findings.slice(0,limit))lines.push(f.priority+" · "+f.title+" · #"+f.records.join(", #"),f.step);
 if(limit<data.findings.length)lines.push("Further findings omitted from ticket. Export the full report.");
 lines.push("","ANALYST NOTES",notes.trim()||"Pending review");
 if(data.feedback)lines.push("","TRAINING",data.choice+" selected. "+data.feedback);
 if(full)lines.push("","TIMELINE · UTC · aliases valid only within this sample",...data.timeline.map(describe));
 return lines.join("\n");
}
function render(data){
 active=data;
 by("training").hidden=true;by("result").hidden=false;
 by("risk").textContent=data.priority+" · review priority";
 by("origin").textContent=data.source;
 by("feedback").textContent=data.feedback?("You selected "+data.choice+". "+(data.choice===data.priority?"Correct. ":"Review the evidence. ")+data.feedback):"";
 const metrics=by("metrics");metrics.replaceChildren();
 for(const [id,name] of [["4625","Failures"],["4624","Successes"],["4740","Lockouts"],["1102","Log clears"]]){
  const tile=node("div");tile.append(node("small",name),node("strong",String(data.counts[id]||0)));metrics.append(tile);
 }
 by("limit").textContent=data.timeline.length+" events · "+data.missing+" sign-ins excluded from grouping for missing details. This sample cannot confirm or rule out compromise.";
 const signals=by("signals");signals.replaceChildren();
 if(!data.findings.length)signals.append(node("p",data.timeline.length?"No rule matched this sample.":"No records returned. Check the time range and auditing coverage."));
 for(const f of data.findings){
  const row=item(f.priority+" · "+f.title,"Records #"+f.records.join(", #")+" · "+f.step);
  signals.append(row.e);
 }
 timeline();
 status("Review ready. Results stay in this tab until cleared, replaced or reloaded.");
}
async function run(fn){
 if(pending)return;
 pending=true;
 const buttons=["practice","import","live","clear","grade","case","choice","ticket","export","notes","disposition"];
 buttons.forEach(id=>by(id).disabled=true);
 try{await fn()}catch(e){status(e.message||"Unable to review sample.")}
 finally{buttons.forEach(id=>by(id).disabled=false);pending=false}
}
function showExample(){
 const example=examples.find(c=>c.id===by("case").value);
 by("choice").value="";
 by("sample").textContent=example.events.map(describe).join("\n");
}
by("practice").onclick=()=>run(async()=>{
 if(!replaceOK())return;
 reset();examples=await api("soc/cases");by("case").replaceChildren();
 for(const c of examples){const opt=node("option",c.title);opt.value=c.id;by("case").append(opt)}
 by("training").hidden=false;showExample();status("Choose a case and estimate its priority.");
});
by("case").onchange=showExample;
by("grade").onclick=()=>run(async()=>{
 if(!by("choice").value)return status("Choose Low, Medium or High first.");
 render(await api("soc/review","POST",{mode:by("case").value,priority:by("choice").value}));
});
by("import").onclick=()=>by("file").click();
by("file").onchange=()=>run(async()=>{
 const f=by("file").files[0];by("file").value="";
 if(!f||!replaceOK())return;
 if(f.size>48000||!f.name.toLowerCase().endsWith(".csv"))return status("Choose a CSV up to 48 KB.");
 reset();status("Reading CSV locally…");
 const data=new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer());
 render(await api("soc/review","POST",{mode:"csv",data}));
});
by("live").onclick=()=>run(async()=>{
 if(!replaceOK()||!confirm("Read up to 200 matching Security events from the last 24 hours on this PC? Only timestamps, event and record numbers, logon types and temporary aliases appear in NEXUS."))return;
 reset();status("Reading local Windows events…");
 render(await api("soc/review","POST",{mode:"windows",consent:true}));
});
by("filter").oninput=timeline;
by("clear").onclick=()=>{if(replaceOK())reset()};
const build=full=>report(active,by("disposition").value,by("notes").value,full);
by("export").onclick=()=>downloadText("NEXUS-signin-review.txt",build(true));
by("ticket").onclick=()=>safe(async()=>{
 if($("evidence").readOnly)throw Error("Wait for the current diagnostic to finish.");
 if(($("case-title").value||$("evidence").value)&&!confirm("Replace the current ticket draft?"))return;
 $("case-title").value=(active.feedback?"Practice · ":"")+"Sign-in review · "+active.priority;
 $("priority").value=active.priority==="High"?"High":active.priority==="Low"?"Low":"Normal";
 $("evidence").value=build(false);
 await go("desk");$("case-title").focus();
});
})();
