const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs");
const read=file=>fs.readFileSync(file,"utf8");
const html=read("web/index.html"),js=read("web/assets/app.js");
const filter=new Function(js.slice(js.indexOf("function filterTasks("),js.indexOf("function renderTasks("))+";return filterTasks")();
const tasks=[{title:"Review DNS",done:false,overdue:true},{title:"Read",done:false},{title:"DNS lab",done:true,overdue:true}];
test("open and completed tasks",()=>{
 assert.deepEqual(filter(tasks,"open",""),tasks.slice(0,2));
 assert.deepEqual(filter(tasks,"done",""),tasks.slice(2));
});
test("overdue excludes completed work",()=>assert.deepEqual(filter(tasks,"overdue",""),[tasks[0]]));
test("search combines with view",()=>{
 assert.deepEqual(filter(tasks,"all","  dNs "),[tasks[0],tasks[2]]);
 assert.equal(filter(tasks,"open","lab").length,0);
});
test("every navigation destination exists once",()=>{
 const pages=Array.from(html.matchAll(/data-page="([^"]+)"/g),m=>m[1]);
 assert.equal(new Set(pages).size,17);
 for(const page of pages)assert.equal(html.split('id="'+page+'"').length,2);
});
test("desktop and Pocket IDs are unique and shortcuts resolve",()=>{
 for(const src of [html,read("mobile/index.html")]){
  const ids=Array.from(src.matchAll(/\sid="([^"]+)"/g),m=>m[1]);
  assert.equal(new Set(ids).size,ids.length);
  for(const [,target] of src.matchAll(/data-(?:target|go)="([^"]+)"/g))assert.ok(ids.includes(target),target);
 }
});
test("Remember dialog stays available outside the hidden notes page",async()=>{
 const dialog=html.indexOf('<dialog id="card-dialog"');
 assert.ok(dialog>html.lastIndexOf('</section>'));
 const els={},forms={},calls=[];
 const get=id=>{
  assert.ok(html.includes('id="'+id+'"'),id);
  return els[id]??={value:"",type:["card-always","card-paused"].includes(id)?"checkbox":"text",reset(){},focus(){},showModal(){this.open=true},close(){this.open=false}};
 };
 const ctx={window:{},$:get,bindForm:(k,f)=>forms[k]=f,page:"chat",notice(){},api:async(...args)=>calls.push(args)};
 require("node:vm").runInNewContext(read("web/assets/cards.js"),ctx);
 ctx.window.rememberText("x".repeat(420));
 assert.equal(get("card-body").value.length,400);
 assert.equal(calls.length,0);
 get("card-title").value="Test";get("card-category").value="Project";
 await forms["card-form"]();
 assert.equal(calls[0][0],"cards");
 assert.equal(calls[0][1],"POST");
 assert.equal(calls[0][2].title,"Test");
 assert.equal(get("card-dialog").open,false);
});
