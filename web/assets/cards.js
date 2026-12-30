"use strict";
(()=>{
 let rows=[],editing=null,loading=0;
 const fields=["title","body","tags","category","expires","always","paused"];
 function edit(row={},text=""){
  editing=row.id||null;
  $("card-form").reset();
  $("card-heading").textContent=editing?"Edit memory card":"New memory card";
  for(const k of fields){
   const input=$("card-"+k);
   if(input.type==="checkbox")input.checked=!!row[k];
   else if(row[k]!=null)input.value=row[k];
  }
  if(text)$("card-body").value=text.slice(0,400);
  $("card-warning").textContent=text.length>400?"Only the first 400 characters are shown. Edit before saving.":"";
  $("card-dialog").showModal();
  $("card-title").focus();
 }
 window.rememberText=text=>edit({},text);
 $("card-add").onclick=()=>edit();
 $("card-close").onclick=()=>$("card-dialog").close();
 $("card-dialog").onclose=()=>$("card-form").reset();
 function render(){
  const q=$("card-query").value.trim().toLowerCase(),list=clear("card-list");
  const filtered=rows.filter(r=>[r.title,r.body,r.category,r.tags].join(" ").toLowerCase().includes(q));
  $("card-count").textContent=filtered.length+" of "+rows.length;
  if(!filtered.length)empty(list,rows.length?"No matching cards.":"Save your first preference or project to use across chats.");
  for(const row of filtered){
   const block=node("div",undefined,"context-card");
   const state=row.expired?"Expired":row.paused?"Paused":row.always?"Always suggest":"Keyword match";
   block.append(node("small",row.category+" · "+state),node("strong",row.title),node("p",row.body));
   if(row.tags)block.append(node("small",row.tags));
   if(row.expires)block.append(node("small","Valid through "+row.expires));
   const actions=node("div",undefined,"quick");
   actions.append(button("Edit",()=>edit(row)));
   if(!row.expired)actions.append(button(row.paused?"Resume":"Pause",async()=>{
    const data=Object.fromEntries(fields.map(k=>[k,row[k]]));data.paused=!row.paused;
    await api("cards/"+row.id,"PUT",data);await loadCards();
   }));
   actions.append(button("Forget",async()=>{
    if(!confirm("Delete this card? Original chats, replies and backups will remain."))return;
    await api("cards/"+row.id,"DELETE");await loadCards();
   },"danger"));
   block.append(actions);list.append(block);
  }
 }
 window.loadCards=async()=>{
  const n=++loading,result=await api("cards");
  if(n===loading){rows=result;render()}
 };
 $("card-query").oninput=render;
 bindForm("card-form",async()=>{
  const data={};
  for(const k of fields){
   const input=$("card-"+k);
   data[k]=input.type==="checkbox"?input.checked:input.value.trim();
  }
  if(!data.title||!data.body){$("card-warning").textContent="Enter a title and a memory.";return}
  data.expires=data.expires||null;
  $("card-save").disabled=true;
  try{
   await api(editing?"cards/"+editing:"cards",editing?"PUT":"POST",data);
   $("card-dialog").close();notice("Saved locally. Use Review memory in Assistant to see matching cards.");
  }catch(e){$("card-warning").textContent=e.message;return}
  finally{$("card-save").disabled=false}
  if(page==="memory")await loadCards();
 });
})();
