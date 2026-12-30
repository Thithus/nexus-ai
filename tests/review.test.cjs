const {test}=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs");
const js=fs.readFileSync("web/assets/app.js","utf8");
const html=fs.readFileSync("web/index.html","utf8");
function element(){
 return {children:[],append(...args){this.children.push(...args)},replaceChildren(){this.children=[]},
 showModal(){this.open=true},close(){this.open=false;this.onclose()}};
}
for(const provider of ["offline","local","groq"])test(provider+" review",async()=>{
 const dom={},$=id=>dom[id]??=element();
 const api=async()=>[1,2,3,4].map(key=>({key,title:"Example",text:"private"}));
 const review=new Function("$","api","node","clear",js.slice(js.indexOf("async function reviewMemory"),js.indexOf("async function send("))+";return reviewMemory")($,api,element,$);
 const result=review("Explain DNS",provider);
 await new Promise(resolve=>setImmediate(resolve));
 for(const id of Object.keys(dom))assert.ok(html.includes('id="'+id+'"'));
 assert.ok($("use-memory").disabled);
 const boxes=$("suggestions").children.map(row=>row.children[0]);
 if(provider==="offline"){
  assert.ok(boxes.every(b=>b.disabled));
  $("cancel-memory").onclick();
  assert.equal(await result,null);
 }else{
  for(const box of boxes.slice(0,3)){box.checked=true;box.onchange()}
  assert.ok(boxes[3].disabled);
  assert.equal($("use-memory").disabled,false);
  $("use-memory").onclick();
  assert.deepEqual(await result,[1,2,3]);
 }
 assert.equal($("suggestions").children.length,0);
});
