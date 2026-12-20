"use strict";
(() => {
  const dialog=document.querySelector("#project-story");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const get=id=>dialog.querySelector("#story-"+id);
  let trigger;
  for (const link of document.querySelectorAll("a[data-story-title]")) {
    link.setAttribute("aria-haspopup","dialog");
    link.addEventListener("click",event=>{
      if (event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey) return;
      event.preventDefault();
      trigger=link;
      get("title").textContent=link.dataset.storyTitle;
      get("lead").textContent=link.dataset.storyLead;
      get("value").textContent=link.dataset.storyValue;
      get("status").textContent=link.dataset.storyStatus;
      const art=get("art");
      art.src=link.dataset.storyArt;
      art.alt="";
      const source=get("source");
      source.href=link.href;
      source.textContent=new URL(link.href).hostname==="github.com" ? "View public source on GitHub ↗" : "Open official site ↗";
      get("panel").scrollTop=0;
      dialog.showModal();
    });
  }
  get("close").addEventListener("click",()=>dialog.close());
  dialog.addEventListener("click",event=>{if(event.target===dialog)dialog.close()});
  dialog.addEventListener("close",()=>{if(trigger?.isConnected)trigger.focus({preventScroll:true});});
})();
