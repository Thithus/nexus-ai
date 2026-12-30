const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs");
const source=fs.readFileSync("web/assets/app.js","utf8");
const html=fs.readFileSync("web/index.html","utf8");
function setup(){
 const dom={},calls=[],forms={};
 function $(id){
  assert.ok(html.includes('id="'+id+'"'),id);
  return dom[id]??={children:[],append(e){this.children.push(e)}};
 }
 const state={day:"2026-12-29",time:"08:30",enabled:true,quiet:false,alerts:[],rules:[],
  summary:"One task",tip:"Study",config:{briefing:true,at:"08:00",lead:30,quiet:false,start:"22:00",end:"07:00"}};
 const refresh=new Function("$","api","page","clear","item","empty","button","bindForm",
 source.slice(source.indexOf("let pulseRequest="))+";return refreshPulse")($,
 async (path,method,data)=>{if(method)calls.push({path,method,data});return state},"pulse",
 id=>{const el=$(id);el.children=[];return el},
 (title,detail)=>({e:{title,detail,buttons:[],append(...buttons){this.buttons.push(...buttons)}}}),
 ()=>{},(text,click)=>({text,click}),(id,fn)=>{ $(id);forms[id]=fn });
 return {refresh,state,calls,forms,$};
}
test("Preview, snooze and preserve unsaved inputs",async()=>{
 const {refresh,state,calls,$}=setup();
 await refresh(true);
 assert.ok($("due-alert").hidden);
 $("pulse-time").value="09:10";
 state.alerts.push({key:"example",kind:"Daily briefing",title:"Today",detail:"Study"});
 await refresh();
 assert.equal($("pulse-time").value,"09:10");
 assert.equal($("due-alert").hidden,false);
 await $("pulse-list").children[0].buttons[0].click();
 assert.equal(calls[0].data.action,"snooze");
});
test("Study example requires explicit schedule submission",async()=>{
 const {refresh,calls,forms,$}=setup();
 await refresh(true);
 $("study-fill").onclick();
 assert.equal(calls.length,0);
 await forms["schedule-form"]();
 assert.equal(calls[0].data.repeat,"weekdays");
 assert.equal(calls[0].path,"schedules");
 await forms["pulse-form"]();
 assert.equal(calls[1].data.lead,30);
});
