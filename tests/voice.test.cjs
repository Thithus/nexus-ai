const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const code=fs.readFileSync("web/assets/voice.js","utf8");
const create=vm.runInNewContext(code+"\ncreateVoice");
function setup({local=true,allow=true,disabled=false,lookup=async intent=>"Answer "+intent.topic}={}){
 const html=fs.readFileSync("web/index.html","utf8");
 const fields=Object.fromEntries([...html.matchAll(/id="voice-([^"]+)"/g)].map(m=>[m[1],{value:"",focus(){},replaceChildren(){},append(){}}]));
 fields.drawer.open=true;fields.review.hidden=true;fields.lang.value="en-US";
 const calls={starts:0,asks:0,spoke:[],added:[],aborts:0};
 const doc={getElementById:id=>fields[id.slice(6)],createElement:()=>({}),addEventListener:(k,v)=>calls.hide=v};
 const env={confirm:()=>{calls.asks++;return allow},setTimeout:f=>{calls.timeout=f;return 1},clearTimeout(){},addEventListener(){},
 SpeechRecognition:class{
  constructor(){if(local)this.processLocally=false;calls.rec=this}
  start(){calls.starts++}stop(){}abort(){calls.aborts++}
 },
 SpeechSynthesisUtterance:class{constructor(text){this.text=text}},
 speechSynthesis:{getVoices:()=>[{localService:false,voiceURI:"remote",lang:"en-US"},{localService:true,voiceURI:"english",lang:"en-US"},{localService:true,voiceURI:"tamil",lang:"ta-IN"}],
 speak:u=>calls.spoke.push(u),cancel(){calls.cancelled=true}}};
 if(disabled){delete env.SpeechRecognition;delete env.speechSynthesis}
 const api=create(env,doc,()=>true,t=>{calls.added.push(t);return true},lookup);
 return {api,f:fields,c:calls,doc,R:env.SpeechRecognition};
}
test("device mode fails closed",()=>{
 const {f,c}=setup({local:false});f.mic.onclick();assert.equal(c.starts,0);assert.equal(c.asks,0);
});
test("browser consent denial",()=>{
 const {f,c}=setup({allow:false});f.mode.value="browser";f.mic.onclick();assert.equal(c.starts,0);assert.equal(c.asks,1);
});
test("browser service asks for every turn",()=>{
 const {f,c}=setup();f.mode.value="browser";f.mic.onclick();c.rec.onend();f.mic.onclick();assert.equal(c.asks,2);
});
test("device dictation requires review and preserves edits",()=>{
 const {f,c}=setup();f.mic.onclick();assert.equal(c.rec.processLocally,true);
 c.rec.onresult({results:[[{transcript:"Open calculator"}]]});c.rec.onend();
 assert.deepEqual(c.added,[]);assert.equal(f.text.value,"Open calculator");f.text.value="Open Notepad";
 f.insert.onclick();assert.deepEqual(c.added,["Open Notepad"]);assert.equal(f.text.value,"");
});
test("cancel rejects late results",()=>{
 const {f,c}=setup();f.mic.onclick();f.stop.onclick();c.rec.onresult({results:[[{transcript:"ignored"}]]});assert.equal(f.text.value,"");assert.equal(c.aborts,1);
});
test("timeouts and tab hiding abort active recognition",()=>{
 const {f,c,doc}=setup();f.mic.onclick();c.timeout();f.mic.onclick();doc.hidden=true;c.hide();assert.equal(c.aborts,2);
});
test("permission errors recover",()=>{
 const {f,c}=setup();f.mic.onclick();c.rec.onerror({error:"not-allowed"});assert.match(f.status.textContent,/blocked/);assert.equal(f.mic.disabled,false);
});
test("local voice only, auto read opt-in, stop cancels remaining chunks",()=>{
 const {f,c,api}=setup();api.auto("private");assert.equal(c.spoke.length,0);
 f.auto.checked=true;api.auto("Hello ".repeat(80));assert.equal(c.spoke[0].voice.voiceURI,"english");
 f.stop.onclick();c.spoke[0].onend();assert.equal(c.spoke.length,1);
 api.read("வணக்கம்");assert.equal(c.spoke[1].voice.voiceURI,"tamil");
 api.read("සිංහල");assert.equal(c.spoke.length,2);
});
test("no browser speech API still initializes",()=>{
 const {f,api}=setup({disabled:true});assert.equal(f.mic.disabled,true);assert.equal(f.test.disabled,true);api.read("test");api.reset();
});
test("missing en-US pack can be installed without recording",async()=>{
 const {R,c,f}=setup();let installed=false;
 R.available=async opts=>{assert.equal(opts.langs[0],"en-US");assert.equal(opts.processLocally,true);return installed?"available":"downloadable"};
 R.install=async opts=>{assert.equal(opts.langs[0],"en-US");installed=true;return true};
 await f.check.onclick();assert.equal(f.install.hidden,false);assert.equal(installed,false);
 await f.install.onclick();assert.equal(c.starts,0);assert.match(f["pack-status"].textContent,/ready/);assert.equal(f.install.hidden,true);
});
test("language error triggers local check only",async()=>{
 const {R,c,f}=setup();R.available=async()=>"downloadable";R.install=()=>{throw Error("unexpected")};
 f.mic.onclick();c.rec.onerror({error:"language-not-supported"});await new Promise(resolve=>setImmediate(resolve));
 assert.equal(f.install.hidden,false);assert.equal(f.mode.value,"device");assert.equal(c.asks,0);
 f.lang.value="ta-LK";f.lang.onchange();assert.equal(f.install.hidden,true);
});
test("unsupported or downloading language never triggers audio",async()=>{
 const {R,c,f}=setup();
 for(const state of ["unavailable","downloading"]){
  R.available=async()=>state;await f.check.onclick();assert.equal(f.install.hidden,true);assert.equal(c.starts,0);
 }
});
test("install decline leaves controls usable",async()=>{
 const {R,c,f}=setup();R.available=async()=>"downloadable";R.install=async()=>false;
 await f.check.onclick();await f.install.onclick();assert.equal(c.starts,0);assert.equal(f.check.disabled,false);assert.match(f["pack-status"].textContent,/declined/);
});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function phrase(c,text){
 const rec=c.rec;
 rec.onresult({results:[[{transcript:text}]]});rec.onend();await tick();
}
test("agent follows tasks and stops after five local turns",async()=>{
 const log=[];
 const {f,c}=setup({lookup:async i=>{log.push(i.topic+i.index);return "Task "+i.index}});
 f.follow.checked=true;f.agent.onclick();
 for(const command of ["My tasks.","Next task","Repeat","Previous task","Battery"]){
  await phrase(c,command);
  c.spoke.at(-1).onend();c.timeout();
 }
 assert.deepEqual(log,["tasks0","tasks1","tasks0","battery0"]);
 assert.equal(c.starts,5);assert.equal(f.agent.disabled,false);
});
test("no spoken approval or compound command can run a tool",async()=>{
 for(const request of ["approve","Open Notepad","my tasks and open calculator","Send my notes to Groq"]){
  let ran=false;
  const {f,c}=setup({lookup:()=>{ran=true}});
  f.agent.onclick();await phrase(c,request);
  assert.equal(ran,false);assert.equal(f.text.value,request);assert.equal(f.review.hidden,false);
  assert.deepEqual(c.added,[]);
 }
});
test("browser recognition always ends after one voice lookup",async()=>{
 const {f,c}=setup();f.follow.checked=true;f.mode.value="browser";f.agent.onclick();
 await phrase(c,"PC status");c.spoke[0].onend();
 assert.equal(c.starts,1);assert.equal(c.asks,2);assert.equal(f.agent.disabled,false);
});
test("Stop invalidates an outstanding local answer",async()=>{
 let resolve;
 const {c,f}=setup({lookup:()=>new Promise(r=>resolve=r)});
 f.agent.onclick();await phrase(c,"Network");f.stop.onclick();resolve("late");await tick();
 assert.equal(c.spoke.length,0);assert.equal(f.agent.disabled,false);
});
test("hide during follow-up delay prevents restart",async()=>{
 const {c,f,doc}=setup();f.follow.checked=true;f.agent.onclick();
 await phrase(c,"My tasks");c.spoke[0].onend();doc.hidden=true;c.hide();c.timeout();
 assert.equal(c.starts,1);assert.equal(f.answer.textContent,"");
});
test("stop phrase ends local conversation",async()=>{
 const {c,f}=setup();f.agent.onclick();await phrase(c,"Stop listening.");
 assert.equal(c.spoke.length,0);assert.equal(f.agent.disabled,false);
});
test("action readback never authorizes an action",async()=>{
 const js=fs.readFileSync("web/assets/app.js","utf8");
 const nodes={},get=id=>nodes[id]??={showModal(){this.open=true},close(){this.open=false;this.onclose()}};
 let spoken="";
 const approve=vm.runInNewContext(js.slice(js.indexOf("function approveLocal("),js.indexOf("async function send(text,"))+";approveLocal",
  {$:get,voice:{stop(){},read:t=>spoken=t},page:"chat",document:{addEventListener(){},removeEventListener(){}}});
 const result=approve("Launch calculator");get("action-hear").onclick();get("action-cancel").onclick();
 assert.equal(spoken,"Launch calculator");assert.equal(await result,false);
 const next=approve("Launch calculator");get("action-approve").onclick();assert.equal(await next,true);
});
