const fs=require("node:fs"),vm=require("node:vm"),test=require("node:test"),assert=require("node:assert/strict");
const html=fs.readFileSync("web/index.html","utf8"),script=fs.readFileSync("web/assets/soc.js","utf8");
function setup(){
 const elements={},logs=[];
 const node=(tag,text)=>({children:[],textContent:text,value:"",append(...args){this.children.push(...args)},replaceChildren(){this.children=[];this.textContent=""},focus(){}});
 function $(id){
  assert.ok(html.includes('id="'+id+'"'),id);
  return elements[id]??=node();
 }
 const event={at:"2026-12-29T09:00:00Z",record:"777",event:"1102",label:"Cleared",account:"-",source:"-",type:""};
 const data={feedback:"Check authorization",choice:"High",priority:"High",source:"Synthetic practice",created:"now",missing:0,timeline:[event],counts:{1102:1},findings:[{priority:"High",title:"Cleared",records:["777"],step:"Review"}]};
 vm.runInNewContext(script,{document:{getElementById:$},$,node,item:()=>({e:node()}),safe:fn=>fn(),go:p=>logs.push(p),confirm:()=>false,downloadText:(n,t)=>logs.push(t),api:async p=>{logs.push(p);return data}});
 return {$,logs};
}
test("Live check cancels without a request",async()=>{
 const {$,logs}=setup();await $("soc-live").onclick();assert.deepEqual(logs,[]);
});
test("Export, ticket draft and clear",async()=>{
 const {$,logs}=setup();$("soc-choice").value="High";await $("soc-grade").onclick();
 $("soc-notes").value="Verify maintenance";$("soc-export").onclick();
 assert.match(logs[1],/Verify maintenance/);assert.match(logs[1],/777/);
 await $("soc-ticket").onclick();assert.equal(logs[2],"desk");assert.match($("evidence").value,/Synthetic/);
 $("soc-notes").value="";$("soc-clear").onclick();assert.equal($("soc-events").textContent,"");
});
