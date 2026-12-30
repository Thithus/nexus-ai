const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const js=fs.readFileSync("web/assets/integrations.js","utf8");
const {mailLink,actionLines}=vm.runInNewContext(js.slice(0,js.indexOf("(()=>{"))+";({mailLink,actionLines})");
const build=vm.runInNewContext(fs.readFileSync("web/assets/calendar.js","utf8")+"\ncalendarFile",{TextEncoder});
test("mail handoff encodes headers and rejects multiple recipients",()=>{
 const link=mailLink("a+b@example.com","Hello &bcc=x","Hi\nThanks");
 assert.ok(link.includes("%26bcc%3D")&&link.includes("%0D%0A"));
 assert.throws(()=>mailLink("a@example.com,b@example.com","x","y"));
 assert.throws(()=>mailLink("a@example.com","test\nBcc: example","hi"));
 assert.throws(()=>mailLink("a@example.com","test","A".repeat(2000)));
});
test("line suggestions preserve source numbers and remove duplicates",()=>{
 const rows=actionLines("Hi\nPlease reply.\nPlease reply.\nDeadline Friday.");
 assert.equal(rows.length,2);assert.equal(rows[0].number,2);assert.equal(rows[1].number,4);
});
test("calendar folds UTF8 and escapes property injection",()=>{
 const data=build([{id:4,title:"வணக்கம்".repeat(25)+"\nATTENDEE:x,y;z",due:"2030-01-01T10:00:00+05:30"}]);
 assert.ok(data.split("\r\n").every(line=>Buffer.byteLength(line)<=75));
 assert.ok(!data.includes("\r\nATTENDEE:"));
 assert.ok(data.includes("DTSTART:20300101T043000Z"));
 assert.ok(data.replace(/\r\n /g,"").includes("\\nATTENDEE:x\\,y\\;z"));
});
test("unscheduled and completed tasks stay out",()=>{
 assert.throws(()=>build([{id:1,due:null},{id:2,due:"2030-01-01",done:true}]));
});
