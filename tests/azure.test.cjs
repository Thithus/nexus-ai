const fs=require("node:fs"),vm=require("node:vm"),test=require("node:test"),assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8"),code=fs.readFileSync("web/assets/azure.js","utf8");
function setup(confirm){
 const dom={},calls=[],out=[];
 const node=(tag,text)=>({textContent:text,children:[],append(...a){this.children.push(...a)},replaceChildren(){this.children=[];this.textContent=""}});
 function get(id){assert.ok(html.includes('id="'+id+'"'),id);return dom[id]??=node()}
 const api=async(path,p,payload)=>{
  calls.push(payload);
  if(payload.action==="account")return {approval:"abc",name:"test",suffix:"123456"};
  return {demo:payload.action==="demo",total:1,groups:1,created:"today",regions:{centralindia:1},types:{storage:1},checks:[],plan:["Review costs"]};
 };
 vm.runInNewContext(code,{document:{getElementById:get},api,confirm:()=>confirm,node,downloadText:(n,t)=>out.push(t),openPlan:t=>out.push(t)});
 return {calls,out,el:id=>get("az-"+id)};
}
test("Practice, export, draft, clear",async()=>{
 const {calls,out,el}=setup(false);
 await el("live").onclick();assert.equal(calls.length,0);
 await el("demo").onclick();el("export").onclick();el("plan").onclick();
 assert.match(out[0],/Synthetic/);assert.match(out[1],/Practice/);
 el("clear").onclick();assert.ok(el("result").hidden);
});
test("Separate account and resource checks",async()=>{
 const {calls,el}=setup(true);await el("live").onclick();
 assert.equal(calls.length,1);assert.equal(el("confirm").hidden,false);
 await el("read").onclick();assert.equal(calls[1].approval,"abc");
 assert.ok(el("exercise").hidden);assert.equal(el("name").textContent,"");
});
