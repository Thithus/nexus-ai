const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync("web/index.html","utf8"),code=fs.readFileSync("web/assets/jobs.js","utf8");
function setup(){
 const fields={},calls=[],checks=["smart","tasks","pc","battery","network"].map((value,i)=>({value,checked:i===0}));
 function get(id){
  assert.ok(html.includes('id="'+id+'"'),id);
  return fields[id]??={value:id==="job-if"?"always":"",selectedIndex:0,selectedOptions:[{textContent:"Always"}],reset(){},reportValidity:()=>true};
 }
 const f={document:{querySelectorAll:()=>checks},window:{},$:get,setInterval(){},bindForm:(id,fn)=>get(id).submit=fn,
 confirm:()=>false,api:async(path,method,data)=>{calls.push({path,method,data});return {report:"Sample",state:"Completed"}}};
 vm.runInNewContext(code,f);
 return {get,checks,calls};
}
test("template previews never create a schedule",async()=>{
 const {get,calls}=setup();get("job-deadlines").onclick();await get("job-test").onclick();
 assert.equal(calls[0].path,"jobs/preview");assert.equal(calls[0].data.condition,"overdue");
 assert.equal(calls[0].data.task,"Review overdue tasks");
 await get("job-form").submit();assert.equal(calls.length,1);
});
test("smart and individual checks are mutually exclusive",()=>{
 const {checks,get}=setup();checks[2].checked=true;checks[2].onchange();
 assert.equal(checks[0].checked,false);assert.match(get("job-steps").textContent,/PC status/);
 checks[0].checked=true;checks[0].onchange();assert.equal(checks[2].checked,false);
 get("job-repeat").value="weekly";get("job-form").oninput();assert.equal(get("job-week").hidden,false);
});
