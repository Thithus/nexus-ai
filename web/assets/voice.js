"use strict";
// Independent of provider calls and chat submission. Audio stays in browser APIs.
// Exact phrases only. Unrecognized speech always goes to an editable draft.
function voiceIntent(raw,previous="",index=0){
 const key=raw.toLowerCase().trim().replace(/[.!?]+$/,"").replace(/\s+/g," ")
  .replace(/^(?:hey )?nexus[ ,]+/,"").replace(/^(please |can you |could you )/,"");
 const groups={
  stop:["stop","stop listening","cancel","end session","goodbye"],
  repeat:["repeat","repeat that","say that again"],
  help:["help","what can i say","voice help"],
  time:["time","what time is it","what's the time"],
  pc:["pc status","computer status","check my pc","check my computer","how is my computer"],
  battery:["battery","check my battery","battery status","how much battery do i have"],
  disk:["disk","free space","free storage","what about storage","how much storage is left"],
  memory:["memory","ram","memory usage","what about memory","how much ram is free"],
  network:["network","network status","check my network"],
  brief:["daily briefing","my day","give me my daily briefing","briefing"],
  tasks:["open tasks","tasks","my tasks","list my tasks","what are my tasks","read my tasks","first task","what is my next task"]
 };
 for(const [topic,phrases] of Object.entries(groups))if(phrases.includes(key))return {topic,index:0};
 if(["tasks","brief"].includes(previous)){
  if(["next","next task","next one","what's next"].includes(key))return {topic:"tasks",index:Math.min(99,index+1)};
  if(["previous","previous task","go back"].includes(key))return {topic:"tasks",index:Math.max(0,index-1)};
 }
 return {topic:"draft",index:0};
}

function createVoice(env,doc,canStart,onInsert,lookup){
 const el=id=>doc.getElementById("voice-"+id);
 const Recognition=env.SpeechRecognition||env.webkitSpeechRecognition;
 const synth=env.speechSynthesis;
 const talk=!!(synth&&env.SpeechSynthesisUtterance);
 let active=null,timeout=null,voices=[],epoch=0,speaking=false;
 const fallback="Select Browser service under Recognition to allow online dictation, or type manually.";
 let checking=false;
 let turn=null,serial=0,deadline=null,restart=null;
 function endSession(){
  serial++;turn=null;
  env.clearTimeout(deadline);env.clearTimeout(restart);
  el("agent").textContent="Start voice agent";
  update();
 }
 function begin(){
  if(turn||active||!canStart()||checking||!el("review").hidden)return status("Finish your current request or transcript first.");
  if(!Recognition)return status("Dictation is unavailable in this browser.");
  const multi=el("mode").value==="device"&&el("follow").checked;
  if(!env.confirm("Read-only voice session. Nearby people may hear task titles and computer details. "+
     (multi?"After each spoken answer, the microphone will reopen for up to five turns total or two minutes.":"One phrase only.")+
     " Other requests require written review. Start?"))return;
  stopSpeech();
  const id=++serial;
  turn={id,multi,count:0,topic:"",index:0,last:""};
  el("answer").textContent="";
  deadline=env.setTimeout(()=>{if(turn?.id===id){stop();status("Session timed out.")}},120000);
  agentListen();
 }
 function agentListen(){
  if(!turn)return;
  if(doc.hidden||!canStart()||!el("drawer").open){stop();return}
  turn.count++;
  el("agent").textContent=turn.multi?"Voice · "+turn.count+"/5":"Voice active";
  listen(true);
  if(!active&&turn)endSession();
 }
 async function respond(text){
  const session=turn;
  if(!session||doc.hidden||!canStart()){stop();return}
  const intent=voiceIntent(text,session.topic,session.index);
  const topic=intent.topic;
  if(topic==="stop"){stop();return}
  if(topic==="draft"){
   endSession();
   el("text").value=text.slice(0,4000);el("review").hidden=false;
   el("text").focus();
   status("Review the transcript. Nothing sent or executed.");
   read("Please check the transcript on screen. Nothing has been sent.");
   return;
  }
  let answer;
  if(topic==="repeat")answer=session.last||"No previous answer yet.";
  else if(topic==="time")answer="It is "+new Date().toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
  else if(topic==="help")answer="Try my tasks, daily briefing, check my PC, battery, network, repeat, or stop listening.";
  else{
   status("Checking local information…");
   try{answer=await lookup(intent)}
   catch{if(turn===session){endSession();status("Local lookup failed. Check your connection to NEXUS.")}return}
   if(session!==turn)return;
   session.topic=topic;session.index=intent.index;
  }
  if(doc.hidden||!canStart()||!el("drawer").open){stop();return}
  session.last=answer;
  el("answer").textContent=answer;
  const more=session.multi&&session.count<5;
  if(!read(answer,()=>{
   if(turn!==session)return;
   if(!more){endSession();status("Voice session complete.");return}
   status("Listening again shortly. Press Stop to finish.");
   restart=env.setTimeout(()=>{if(turn===session)agentListen()},650);
  }))endSession();
 }
 el("agent").onclick=begin;
 el("follow").checked=false;
 el("drawer").ontoggle=()=>{if(!el("drawer").open)stop()};
 el("clear").onclick=()=>{stop();el("answer").textContent="";status("Voice result cleared.")};

 function packOptions(){return {langs:[el("lang").value],processLocally:true}}
 function packStatus(text){el("pack-status").textContent=text}
 function clearPack(){
  el("install").hidden=true;
  el("check").hidden=el("mode").value!=="device";
  packStatus(el("check").hidden?"Browser service may send audio online. Each attempt requires permission.":"Check the selected language before using Speak.");
 }
 async function checkPack(){
  if(active||checking||el("mode").value!=="device")return;
  el("install").hidden=true;
  if(typeof Recognition?.available!=="function")return packStatus("This browser cannot check local packs. "+fallback);
  checking=true;update();packStatus("Checking "+el("lang").value+"…");
  try{
   const result=await Recognition.available(packOptions());
   const lang=el("lang").value;
   if(result==="available")packStatus(lang+" is ready on this device. Click Speak.");
   else if(result==="downloadable"&&typeof Recognition.install==="function"){
    el("install").hidden=false;
    el("install").textContent="Install "+lang+" pack";
    packStatus("A local pack is available to download. Installation uses internet data. No microphone audio is needed.");
   }else if(result==="downloading")packStatus("Download in progress. Click Check language again shortly.");
   else packStatus(lang+" is unavailable locally. Try another language. "+fallback);
  }catch{packStatus("Browser could not check local packs. "+fallback)}
  finally{checking=false;update()}
 }
 async function installPack(){
  if(active||checking||el("install").hidden||el("mode").value!=="device")return;
  checking=true;el("install").hidden=true;update();
  packStatus("Downloading language pack. Keep this page open.");
  try{
   const installed=await Recognition.install(packOptions());
   if(!installed){packStatus("Installation was declined or failed. Check the connection and try Check language again. "+fallback);return}
  }catch{packStatus("Installation blocked or unavailable. "+fallback);return}
  finally{checking=false;update()}
  await checkPack();
 }
 el("check").onclick=checkPack;
 el("install").onclick=installPack;
 el("mode").onchange=el("lang").onchange=()=>{clearPack();update();status("Voice options updated. Click Speak when ready.")};
 function status(text){el("status").textContent=text}
 function update(){
  el("agent").disabled=el("mic").disabled=checking||!!active||!Recognition||!!turn;
  el("follow").disabled=!!turn||el("mode").value!=="device";
  el("mic").textContent=active?"Listening…":"Speak";
  el("stop").disabled=!active&&!speaking&&!turn;
  for(const key of ["lang","mode","check","install"])el(key).disabled=checking||!!active||!!turn;
  el("test").disabled=!!turn||!!active||!voices.length;
  el("auto").disabled=!!turn||!voices.length;
 }
 function loadVoices(){
  const select=el("name"),prev=select.value;
  voices=talk?synth.getVoices().filter(v=>v.localService===true):[];
  select.replaceChildren();
  const option=(value,text)=>{
   const o=doc.createElement("option");o.value=value;o.textContent=text;select.append(o);
  };
  option("",voices.length?"Match reply language":"No local voice available");
  for(const v of voices)option(v.voiceURI,v.name+" · "+v.lang);
  select.value=voices.some(v=>v.voiceURI===prev)?prev:"";
  update();
 }
 function stopSpeech(){
  epoch++;
  if(speaking&&talk)synth.cancel();
  speaking=false;update();
 }
 function finish(rec,msg,success=false){
  if(active!==rec)return;
  active=null;env.clearTimeout(timeout);if(turn&&!success)endSession();update();status(msg);
 }
 function stop(){
  if(turn){endSession();status("Voice session ended.")}
  if(active){
   const rec=active;finish(rec,"Dictation cancelled.");
   try{rec.abort()}catch{}
  }
  if(speaking){stopSpeech();status("Playback stopped.")}
 }
 function reset(){
  stop();el("answer").textContent="";el("text").value="";el("review").hidden=true;
 }
 function listen(agent=false){
  agent=agent===true;
  if(checking||!Recognition||active||!canStart())return status("Wait for the current request or type your message.");
  if(!el("review").hidden)return status("Add or discard the existing transcript first.");
  let rec;
  try{rec=new Recognition()}catch{return status("Speech recognition is unavailable. You can still type.")}
  const local=el("mode").value==="device";
  if(local){
   try{
    if(!("processLocally" in rec))throw Error();
    rec.processLocally=true;
    if(rec.processLocally!==true)throw Error();
   }catch{
    el("settings").open=true;
    return status("Device recognition unavailable. Type instead or choose Browser service in Voice options.");
   }
  }else if(!env.confirm("Your browser may send microphone audio to its speech provider, even in Offline tools. Allow this one dictation?")){
   return status("Microphone not started.");
  }
  stopSpeech();
  rec.lang=el("lang").value;rec.continuous=false;rec.interimResults=false;rec.maxAlternatives=1;
  active=rec;update();status("Allow microphone access if prompted. Say one short phrase.");
  rec.onresult=event=>{
   if(active!==rec)return;
   const text=event.results[event.resultIndex||0]?.[0]?.transcript?.trim();
   if(!text)return;
   finish(rec,"Review your words, then add them to the message. Nothing has been sent.",true);
   try{rec.stop()}catch{}
   if(agent){void respond(text);return}
   el("text").value=text.slice(0,4000);el("review").hidden=false;
   if(text.length>4000)status("Transcript shortened to 4,000 characters. Review before adding.");
   el("text").focus();
  };
  rec.onerror=e=>{
   if(active!==rec)return;
   const errors={"not-allowed":"Microphone blocked. Check Windows and browser permissions.",
    "service-not-allowed":"Speech service unavailable or blocked by policy.",
    "audio-capture":"No microphone available. Check your input device.",
    "no-speech":"No speech detected. Try a shorter phrase.",
    "network":"Speech service connection failed. Check connectivity or type instead.",
    "language-not-supported":"Browser service does not support this language. Try another dictation language."};
   if(local&&["language-not-supported","service-not-allowed"].includes(e.error)){
    finish(rec,"Device recognition failed. See the language check above.");
    el("settings").open=true;
    void checkPack();
    return;
   }
   finish(rec,errors[e.error]||"Recognition failed. Check Voice options or type instead.");
   el("settings").open=true;
  };
  rec.onend=()=>finish(rec,"No transcript received. Try again or type.");
  timeout=env.setTimeout(()=>{if(active===rec){stop();status("Dictation timed out. Tap Speak to retry.")}},30000);
  try{rec.start()}catch{finish(rec,"Could not start the microphone. Check Voice options.")}
 }
 function read(text,done){
  if(turn&&!done)stop();
  if(active)return status("Stop dictation before playing a reply.");
  if(!text?.trim())return;
  stopSpeech();loadVoices();
  const language=/[\u0b80-\u0bff]/.test(text)?"ta":/[\u0d80-\u0dff]/.test(text)?"si":"en";
  const voice=voices.find(v=>v.voiceURI===el("name").value)||
              voices.find(v=>v.lang.toLowerCase().split(/[-_]/)[0]===language);
  if(!voice){el("settings").open=true;return status("No matching local voice. Choose an installed voice in Voice options.")}
  const chunks=text.slice(0,4000).replace(/\s+/g," ").match(/.{1,170}(?:\s|$)|.{1,170}/gu)||[];
  const generation=epoch;
  speaking=true;update();
  function next(){
   if(epoch!==generation)return;
   if(!chunks.length){speaking=false;update();if(done)return done();return status(text.length>4000?"First 4,000 characters read.":"Playback complete.")}
   const u=new env.SpeechSynthesisUtterance(chunks.shift());
   u.voice=voice;u.lang=voice.lang;u.rate=Number(el("rate").value)||1;
   u.onend=next;
   u.onerror=()=>{if(epoch===generation){stopSpeech();if(turn)endSession();status("Playback unavailable. Try Test speaker or choose another voice.")}};
   status("Reading aloud · "+voice.name);
   try{synth.speak(u)}catch{u.onerror()}
  }
  next();return true;
 }
 el("mic").onclick=listen;el("stop").onclick=stop;
 el("discard").onclick=()=>{reset();status("Transcript discarded.")};
 el("insert").onclick=()=>{
  const text=el("text").value.trim();
  if(!text)return status("Enter text or discard this transcript.");
  if(!canStart())return status("Wait for the current request.");
  if(!onInsert(text))return status("Message too long. Shorten the draft first.");
  reset();status("Draft ready. Check the provider, then press Send. Cloud consent has been reset.");
 };
 el("hear").onclick=()=>read(el("text").value);
 el("test").onclick=()=>read("Hello. Your NEXUS speaker is ready.");
 el("auto").checked=false;el("mode").value="device";clearPack();
 el("auto").onchange=()=>{if(!el("auto").checked)stopSpeech();else status("New replies may contain personal information. Use headphones in shared spaces.")};
 loadVoices();
 if(talk)synth.addEventListener?.("voiceschanged",loadVoices);
 doc.addEventListener("visibilitychange",()=>{if(doc.hidden){stop();el("answer").textContent=""}});
 env.addEventListener("pagehide",reset);
 status(Recognition?"Tap Speak for one phrase. Review before sending.":"Dictation unavailable in this browser. Typing still works.");
 return {read,stop,reset,auto:text=>{if(el("auto").checked&&!doc.hidden)read(text)}};
}
