const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const code=fs.readFileSync("web/assets/guide.js","utf8");
const html=fs.readFileSync("web/index.html","utf8");
function setup(){
 const map={};
 const get=id=>{
  assert.ok(html.includes('id="'+id+'"'));
  return map[id]??={showModal(){this.open=true},close(){this.open=false},append(){}};
 };
 const ctx={$:get,clear:get,voice:{stop(){}},button:()=>({prepend(){}}),node(){},config:{version:"3.0.0"},headings:{},
  api:async path=>({"status":{version:"3.0.0"},reliability:{enabled:true,phone:"locked"},"reliability/check":{latest:"local.db"}}[path])};
 vm.runInNewContext(code,ctx);
 return ctx;
}
test("each page has a quick guide",()=>{
 const ctx=setup();
 for(const [,page] of html.matchAll(/data-page="([^"]+)"/g)){
  ctx.page=page;ctx.$("guide-open").onclick();
  assert.ok(ctx.$("guide-tip").textContent.length>20);
  ctx.$("guide-close").onclick();
 }
});
test("local check displays backup status",async()=>{
 const ctx=setup();await ctx.$("guide-check").onclick();
 assert.match(ctx.$("guide-result").textContent,/Latest copy passed/);
 assert.equal(ctx.$("guide-check").disabled,false);
});
