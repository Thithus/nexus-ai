const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs");
const js=fs.readFileSync("web/assets/app.js","utf8"),html=fs.readFileSync("web/index.html","utf8");
const build=new Function("api","$","node","clear","bindForm","button","safe","downloadText",
 js.slice(js.indexOf("let studyDoc="),js.indexOf('});',js.indexOf('const draft=studyDraft;'))+3)+";return {openStudy,sourceLines}");
function setup(){
 const el={},exports=[];
 function node(tag,text){return {tag,text,children:[],append(...elements){this.children.push(...elements)},showModal(){},scrollIntoView(){}}}
 function $(id){assert.ok(html.includes('id="'+id+'"'));return el[id]??=node(id)}
 function clear(id){$(id).children=[];return $(id)}
 const api=async(path,method,q)=>!method?{id:1,title:"demo",content:"one\ntwo\nthree"}:[{text:"two",ref:"Page 1",line:2,...(q.mode==="cards"?{prompt:"____",answer:"two"}:{})}];
 const handlers=build(api,$,node,clear,()=>{},(label,cb)=>({label,cb}),fn=>fn(),(name,data)=>exports.push(data));
 return {...handlers,$,exports};
}
test("source view shows the right line",async()=>{
 const {openStudy,$}=setup();await openStudy({id:1});
 $("study-results").children[0].children.at(-1).cb();
 assert.match($("study-lines").textContent,/▶ 2  two/);
});
test("cards include a separate answer key",async()=>{
 const {openStudy,$,exports}=setup();await openStudy({id:1});
 await $("study-cards").onclick();$("study-download").onclick();
 assert.match(exports[0],/Answer key/);assert.match(exports[0],/1. two/);
});
