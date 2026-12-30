const fs=require("node:fs"),vm=require("node:vm"),test=require("node:test"),assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8"),code=fs.readFileSync("web/assets/agent.js","utf8");
function setup(){
 const dom={},calls=[];
 const node=(tag,text)=>({children:[],textContent:text,value:"",append(...a){this.children.push(...a)},replaceChildren(){this.children=[]},querySelectorAll(){return []},focus(){}});
 function get(id){assert.ok(html.includes('id="'+id+'"'),id);return dom[id]??=node()}
 const api=async(path,m,data)=>{
  calls.push(path);
  if(path==="agent/preview")return {key:"fake",steps:[{kind:"day",label:"Daily priorities"}]};
  if(path==="agent/run")return {results:[{kind:"day",label:"Daily priorities",text:"Practice"}]};
  return [];
 };
 vm.runInNewContext(code,{document:{getElementById:get,querySelectorAll:()=>[]},window:{},api,confirm:()=>false,node,$:get,
 clear:id=>{get(id).replaceChildren();return get(id)},button:()=>node(),empty:()=>{},safe:fn=>fn(),refreshOverview:()=>{}});
 return {calls,el:id=>get("agent-"+id)};
}
const wait=()=>new Promise(r=>setImmediate(r));
test("Preview runs separately and results render",async()=>{
 const {calls,el}=setup();
 el("provider").value="offline";el("goal").value="my day";el("form").onsubmit({preventDefault(){}});await wait();
 assert.deepEqual(calls,["agent/preview"]);assert.equal(el("actions").hidden,false);
 await el("run").onclick();await wait();
 assert.equal(el("heading").textContent,"Results");assert.ok(calls.includes("agent/run"));
});
test("Declining Groq sends nothing",async()=>{
 const {calls,el}=setup();el("provider").value="groq";el("form").onsubmit({preventDefault(){}});await wait();
 assert.deepEqual(calls,[]);
});
test("Editing cancels approval",async()=>{
 const {calls,el}=setup();el("provider").value="offline";el("form").onsubmit({preventDefault(){}});await wait();
 el("goal").oninput();await el("run").onclick();
 assert.deepEqual(calls,["agent/preview","agent/cancel"]);
});
test("Pocket prioritizes overdue items and clears empty days",()=>{
 const js=fs.readFileSync("mobile/app.js","utf8");
 const focus=new Function(js.slice(js.indexOf("function pocketFocus"),js.indexOf("async function sync"))+";return pocketFocus")();
 assert.equal(focus({tasks:[],routines:[]},Date.now())[0],"All caught up");
 assert.equal(focus({tasks:[{title:"First",due:"2025-01-01"}],routines:[{title:"Second"}]},Date.now())[0],"First");
});
