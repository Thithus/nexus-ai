const test=require("node:test"),assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs");
const html=fs.readFileSync("web/index.html","utf8");
function setup(allow){
 const items={},calls=[];
 function $(id){assert.ok(html.includes('id="'+id+'"'));return items[id]??={append(){}}}
 const ctx={window:{},$,node(){},clear:$,gb:()=>"",confirm:()=>allow,loadPermissions:async()=>{},
  api:async(path,method)=>{calls.push([path,method]);return {enabled:true,count:1,latest:"manual.db",phone:"locked"}}};
 vm.runInNewContext(fs.readFileSync("web/assets/reliability.js","utf8"),ctx);
 return {...ctx,calls};
}
test("access revocation requires a click and confirmation",async()=>{
 const t=setup(false);
 await t.$("health-restrict").onclick();
 assert.equal(t.calls.some(([p,m])=>m==="POST"),false);
 const a=setup(true);
 await a.$("health-restrict").onclick();
 assert.deepEqual(a.calls[0],["reliability/restrict","POST"]);
});
test("dashboard check and daily setting",async()=>{
 const t=setup(true);await t.window.loadReliability();
 assert.equal(t.$("health-toggle").textContent,"Pause daily backups");
 await t.$("health-check").onclick();
 assert.match(t.$("health-result").textContent,/manual.db/);
 await t.$("health-toggle").onclick();
 assert.ok(t.calls.some(([p,m])=>m==="PUT"));
});
