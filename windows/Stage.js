/* 仅用于同唱大屏打开的 B 站官方视频页。通过可见画质菜单操作播放器。 */
(control => {
  const path = location.pathname.replace(/^\/(zh-Hans|zh-Hant|en)(?=\/)/,"");
  if (location.origin !== "https://www.bilibili.com" || path!=="/video/"+control.bv+"/") return null;
  const box = document.querySelector("#bilibili-player");
  if (!box) return null;
  if (!document.querySelector("#singroom-stage")) {
    const style = document.createElement("style");
    style.id = "singroom-stage";
    style.textContent = [
      "html,body{margin:0!important;overflow:hidden!important;min-width:0!important;background:#000!important}",
      "[data-singroom-stage-hidden]{display:none!important}",
      "#bilibili-player{position:fixed!important;inset:0!important;z-index:2147483640!important;width:100vw!important;height:100vh!important;background:black!important}",
      "#bilibili-player .bpx-player-container,#bilibili-player .bpx-player-primary-area{width:100%!important;height:100%!important}",
      "#bilibili-player .bpx-player-video-area{height:100%!important}",
      "#bilibili-player .bpx-player-sending-area,#bilibili-player .bpx-player-ctrl-web,#bilibili-player .bpx-player-ctrl-full,#bilibili-player .bpx-player-ctrl-wide,#bilibili-player .bpx-player-ctrl-pip{display:none!important}"
    ].join("\n");
    document.head.appendChild(style);
    // B 站视频页会在播放器外继续渲染导航、推荐和评论。只保留播放器所在的
    // DOM 路径，避免这些页面内容覆盖 MV。播放器自身和它的祖先保持不变。
    const isolate = node => {
      for (const child of Array.from(node.children)) {
        if (child===box || child.contains(box)) isolate(child);
        else child.setAttribute("data-singroom-stage-hidden", "1");
      }
    };
    isolate(document.body);
    new MutationObserver(() => isolate(document.body)).observe(document.body, {childList:true,subtree:true});
    for (let p=box.parentElement;p && p!==document.body;p=p.parentElement) {
      for (const key of ["transform","filter","perspective","contain"]) p.style.setProperty(key,"none","important");
      p.style.setProperty("overflow","visible","important");
      p.style.setProperty("z-index","auto","important");
    }
  }
  const video = box.querySelector("video");
  if (!video) return null;
  const status = window.__singRoomStage ??= {seek:control.seek, ack:0, request:0};
  if (status.video !== video) {
    status.video=video;
    status.playing=null;
    video.addEventListener("ended", () => { if (video===status.video) status.ended=true; });
  }
  if (!status.ended) {
    if (status.seek!==control.seek && video.readyState>0) {
      video.currentTime=Math.max(0,video.currentTime+control.seek-status.seek);
      status.seek=control.seek;
    }
    if (status.playing!==control.playing || status.volume!==control.volume) {
      video.volume=control.volume/100;
      if (control.volume>0) video.muted=false;
      if (control.playing && video.paused) video.play().catch(()=>{});
      if (!control.playing) video.pause();
      status.playing=control.playing;
      status.volume=control.volume;
    }
  }
  const items=Array.from(box.querySelectorAll(".bpx-player-ctrl-quality-menu-item[data-value]"))
    .filter(item=>[0,6,16,32,64,74,80,112,116,120,125,126,127].includes(Number(item.dataset.value)));
  const value=item=>Number(item.dataset.value);
  const selected=items.find(el=>el.classList.contains("bpx-state-active"));
  const needsLogin=items.some(item=>/登录即享|请先登录|登录专享/.test(item.textContent));
  const blocked=item=>item.getAttribute("aria-disabled")==="true" ||
    /登录即享|请先登录|开通大会员|登录专享/.test(item.textContent) ||
    (/大会员/.test(item.textContent) && needsLogin);
  if (control.quality!==null && items.length && status.request!==control.request) {
    const item=items.find(el=>value(el)===control.quality);
    status.request=control.request;
    status.changed=Date.now();
    if (item && !blocked(item)) item.click();
  }
  if (control.quality!==null && status.request===control.request &&
      ((selected && value(selected)===control.quality) || Date.now()-status.changed>5000)) {
    status.ack=control.request;
  }
  return {ready:true,ended:!!(status.ended || video.ended),height:video.videoHeight,
    selected:selected?value(selected):null,options:items.map(value),locked:items.filter(blocked).map(value),ack:status.ack};
})
