"use strict";
(()=>{
 const prefs=["show-chats","show-pc","show-ai","dense","rail"];
 const narrow=matchMedia("(max-width:850px)");
 let layout={};
 try{layout=JSON.parse(localStorage.getItem("nexus.layout21")||"{}")||{}}catch{}
 function render(){
  for(const id of prefs){
   const on=typeof layout[id]==="boolean"?layout[id]:id.startsWith("show-");
   if($(id))$(id).checked=on;
   document.body.classList.toggle(id,on);
  }
  $("menu-toggle").setAttribute("aria-expanded",narrow.matches?String(!$("scrim").hidden):String(!layout.rail));
 }
 function save(){
  try{localStorage.setItem("nexus.layout21",JSON.stringify(layout))}catch{}
  render();
  if(page==="overview"&&config)safe(()=>go("overview"));
 }
 for(const id of prefs.slice(0,4))$(id).onchange=()=>{layout[id]=$(id).checked;save()};
 $("layout-reset").onclick=()=>{layout={};save()};
 $("layout-close").onclick=()=>$("layout-box").close();
 $("customize").onclick=()=>$("layout-box").showModal();
 function drawer(show){
  document.body.classList.toggle("drawer",show);
  $("scrim").hidden=!show;
  document.querySelector("main").toggleAttribute("inert",show);
  render();
  if(show)$("open-find").focus();
 }
 $("scrim").onclick=()=>drawer(false);
 $("menu-toggle").onclick=()=>{
  if(narrow.matches)drawer(true);
  else{layout.rail=!layout.rail;save()}
 };
 document.addEventListener("keydown",e=>{
  if(e.key==="Escape"&&!$("scrim").hidden){drawer(false);$("menu-toggle").focus()}
 });
 function setup(){
  drawer(false);$("chat-history").open=!narrow.matches;
 }
 setup();narrow.addListener(setup);
 const pages=[...document.querySelectorAll("#nav button")];
 const update=()=>{
  const q=$("query-all").value.toLowerCase().trim();
  const root=clear("jump-pages");
  for(const link of pages.filter(b=>!b.hidden&&b.textContent.toLowerCase().includes(q)).slice(0,6)){
   root.append(button(link.textContent,async()=>{
    $("finder").close();await go(link.dataset.page);
   }));
  }
 };
 $("query-all").addEventListener("input",update);
 window.dashboardSearch=()=>{drawer(false);update()};
 window.dashboardPage=p=>{
  drawer(false);
  for(const b of pages){
   if(b.dataset.page===p)b.setAttribute("aria-current","page");
   else b.removeAttribute("aria-current");
  }
  if(location.hash!=="#"+p)history.pushState(null,"","#"+p);
  $("customize").hidden=p!=="overview";
 };
 function route(){
  const target=pages.find(b=>b.dataset.page===location.hash.slice(1)&&!b.hidden);
  return go(target?target.dataset.page:"overview");
 }
 window.dashboardStart=route;
 window.addEventListener("popstate",()=>safe(route));
 new MutationObserver(()=>$("alerts-link").classList.toggle("pending",!$("due-alert").hidden)).observe($("due-alert"),{attributes:true,attributeFilter:["hidden"]});
})();
