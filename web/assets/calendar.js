"use strict";
function calendarFile(tasks,now=new Date()){
 const stamp=d=>d.toISOString().slice(0,19).replace(/[-:]/g,"")+"Z";
 const escape=s=>s.replace(/\\/g,"\\\\").replace(/\r\n?|\n/g,"\\n").replace(/[,;]/g,c=>"\\"+c).replace(/[\x00-\x1f\x7f]/g," ");
 const encoder=new TextEncoder();
 const fold=line=>{
  let out="",size=0;
  for(const c of line){
   const n=encoder.encode(c).length;
   if(size+n>75){out+="\r\n ";size=1}
   out+=c;size+=n;
  }
  return out;
 };
 const lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//NEXUS//Personal Tasks//EN"];
 let count=0;
 for(const t of tasks){
  if(t.done||!t.due||!Number.isSafeInteger(t.id))continue;
  const date=new Date(t.due);
  if(!Number.isFinite(date.getTime()))continue;
  lines.push("BEGIN:VEVENT","UID:task-"+t.id+"-"+stamp(date)+"@nexus.local","DTSTAMP:"+stamp(now),
    "DTSTART:"+stamp(date),"DURATION:PT30M","SUMMARY:"+escape(t.title),"END:VEVENT");
  count++;
 }
 if(!count)throw Error("Select a task with a due date.");
 return [...lines,"END:VCALENDAR"].map(fold).join("\r\n")+"\r\n";
}
function saveCalendar(tasks){
 const url=URL.createObjectURL(new Blob([calendarFile(tasks)],{type:"text/calendar;charset=utf-8"}));
 const link=document.createElement("a");link.href=url;link.download="NEXUS-tasks.ics";
 document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
