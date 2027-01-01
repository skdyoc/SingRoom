"use strict";
const $ = s => document.querySelector(s);
const main = $("main"), modal = $("#dialog");
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let user, room, tab = "search", searches = [], favorites = [], playerKey, poll, timer;
let screenMode = false;
const address = new URL(location.href);
let codeInLink = (cloud?.ios ? window.singroomRoom : address.searchParams.get("room")) || "";
let searchRequest, searchText="";
function scanButton() {
  if (!cloud?.mobile) return "";
  return button(`<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 8V4h5m8 0h5v4M3 16v4h5m8 0h5v-4M3 12h18"/></svg>扫码进房`, "scan","scan");
}
async function scanRoom() {
  if (!cloud?.mobile) return;
  const {code}=await api("scan");
  if (code==null) return;
  if (typeof code!=="string" || !/^[0-9]{6}$/.test(code)) throw Error("请扫描同唱大屏上的房间码");
  if (room?.code===code) return toast("已在这个房间");
  if (!user) {
    codeInLink=code;
    $("#welcomeTitle").textContent="加入房间 "+code;
    return toast("已识别房间，登录后自动加入");
  }
  await join(code);
}
function openInvitation(code) {
  if (!cloud?.mobile || !/^[0-9]{6}$/.test(code) || room?.code===code) return;
  codeInLink = code;
  home(true).catch(error);
}
function roomAddress(code) {
  // iOS 从安装包加载本地文件，不把房间号写入文件路径。
  if (!cloud?.ios) history.replaceState(null, "", code ? "?room="+code : location.pathname);
}
function toast(msg) {
  const box = $("#toast");
  box.textContent = msg;
  box.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => box.hidden = true, 3400);
}
async function api(op, data = {}, signal) {
  const r = cloud ? await cloud.request(op,data,signal) : await fetch("api/"+op, {method:"POST", headers:{"Content-Type":"application/json","X-SingRoom":"1"},
    body:JSON.stringify(data), signal});
  if (r.status === 401) { poll?.abort(); auth(); }
  const result = await r.json();
  if (!r.ok) throw Error(result.error || "请求失败");
  return result;
}
function button(label, action, cls="", id="") {
  return `<button type="button" class="${cls}" data-action="${action}" data-id="${esc(id)}">${label}</button>`;
}
function popup(title, content) {
  modal.innerHTML = `<div class="stack"><div class="line"><h2>${title}</h2>${button("关闭","close","flat")}</div>${content}<small class="accent" id="error"></small></div>`;
  if (!modal.open) modal.showModal();
}
function error(e) {
  if (e.name === "AbortError") return;
  const msg = e.message === "Failed to fetch" ? "连接失败，请检查网络" : e.message;
  if (modal.open) $("#error").textContent = msg;
  else toast(msg);
}
function auth(register=false) {
  modal.close();
  user = room = null;
  $("#account").textContent = cloud ? "云端点歌台" : "私人点歌台";
  main.innerHTML = `<div class="welcome"><section class="hero">
    <div class="eyebrow">SINGROOM　/　KTV</div>
    <h1>今晚，<br>一起唱。</h1><p>手机点歌，大屏开唱。<br>把喜欢的 B 站视频排进同一张歌单。</p><div class="vinyl"></div>
    </section><section class="card stack"><h2 id="welcomeTitle">${codeInLink ? '加入房间 '+esc(codeInLink) : '欢迎来到同唱'}</h2>
    <div class="tabs">${button("登录","login",register?"":"active")}${button("注册","register",register?"active":"")}</div>
    <form class="stack" id="${register?'register':'login'}">
    <label>账号<input name="name" autocomplete="username" placeholder="中文、字母或数字" minlength="2" maxlength="20" required></label>
    <label>密码<input name="password" autocomplete="${register?'new':'current'}-password" type="password" placeholder="至少 8 位" minlength="8" maxlength="128" required></label>
    ${register?'<label>邀请码<input name="invite" placeholder="向组织聚会的朋友获取" required></label>':""}
    <button class="primary">${register?"创建账号":"登录点歌台"}　→</button></form>
    ${scanButton()}
    <small>使用同唱账号登录，无需提供 B 站密码。</small></section></div>`;
}
async function home(redirect=false) {
  stopStage();
  poll?.abort();
  screenMode = false;
  room = null;
  modal.close();
  const res = await api("me");
  if (!res.name) { auth(); return; }
  user = res.name;
  $("#account").innerHTML = `<span>${esc(user)}</span>${button("退出登录","logout","flat")}`;
  main.innerHTML = `<section class="lobby stack"><div class="eyebrow">SINGROOM　/　大厅</div>
    <h1>今天跟谁唱？</h1><div class="columns">
    <form id="join" class="card stack"><h2>加入房间</h2>${scanButton()}<input name="code" inputmode="numeric" maxlength="6" pattern="[0-9]{6}" placeholder="输入 6 位房间号" required><button class="primary">加入房间　→</button></form>
    <form id="create" class="card stack"><h2>新开一间</h2><input name="name" placeholder="给房间起个名字" maxlength="28" required><button>创建房间　＋</button></form></div>
    ${res.rooms.length?'<h3>最近去过</h3>':""}<div class="columns">${res.rooms.map(r=>button(esc(r.name)+"<small>"+r.code+"　→</small>","join","folder",r.code)).join("")}</div></section>`;
  if (redirect && codeInLink) {
    try { await join(codeInLink); } catch (e) { error(e); }
  } else roomAddress();
}
async function join(code) { enter((await api("join",{code})).room); }
function enter(r) {
  codeInLink="";
  room = r;
  tab = "search"; searches = []; searchText=""; favorites = [];
  roomAddress(r.code);
  controller();
  poll?.abort();
  poll = new AbortController();
  watch(poll.signal);
}
async function watch(signal) {
  let lost = false;
  while (!signal.aborted && room) {
    try {
      const result = await api("watch", {code:room.code, version:room.version}, signal);
      if (signal.aborted) return;
      if (lost) toast("已重新连接");
      lost = false;
      update(result.room);
    } catch(e) {
      if (signal.aborted) return;
      if (!lost) toast("连接中断，正在重试…");
      lost = true;
      await new Promise(resolve => setTimeout(resolve,2000));
    }
  }
}
function update(r) {
  if (!r || !room || room.code !== r.code || r.version <= room.version) return;
  room = r;
  render();
}
async function change(action, data={}) {
  const res = await api("change",{...data,action,code:room.code});
  update(res.room);
}
function controller() {
  stopStage();
  screenMode = false;
  main.innerHTML = `<section class="line roomtop"><div class="row"><h2>${esc(room.name)}</h2><small>#${room.code}</small></div>
    <div class="row">${scanButton()}${button("邀请","invite")}${cloud && !cloud.mobile ? button("B 站登录","bililogin") : ""}${cloud?.mobile ? "" : button("大屏模式","screen","primary")}${button("大厅","home","flat")}</div></section>
    <div class="room"><div class="stack"><section id="playing" class="playing"></section>
    <section class="card queue" id="queue"></section></div>
    <section class="library card"><nav id="tabs"></nav><div id="list"></div></section></div>`;
  library();
  render();
}
function controls() {
  const s = room.current;
  return `<div class="controls">${s?button(room.playing?"暂停":"继续",room.playing?"pause":"play","",s.id)+button("重唱","replay","",s.id)
    +(s.alt?button(room.backing?"切原唱":"切伴奏","backing","",s.id):"")+button("切歌 ⏭","skip","primary",s.id)
    +button("−10 秒","rewind","",s.id)+button("＋10 秒","forward","",s.id):""}</div>`;
}
const qualityNames = {0:"自动",6:"240P",16:"360P",32:"480P",64:"720P",74:"720P 60帧",80:"1080P",112:"1080P+",116:"1080P 60帧",120:"4K",125:"HDR",126:"杜比视界",127:"8K"};
function qualityControl() {
  const label = !room.qualities?.length ? "等待大屏" : room.quality != null ? "切换中…" : qualityNames[room.selected] || "选择";
  return button("画质 · "+label,"qualitymenu","quality");
}
function qualityMenu() {
  const options = room.qualities || [], locked = room.locked || [];
  popup("大屏画质", options.length ? '<div class="qualityOptions">'+options.map(q =>
    `<button type="button" data-action="quality" data-id="${q}" class="${q===room.selected?'primary':''}" ${locked.includes(q)?'disabled':''}>${qualityNames[q]}${locked.includes(q)?" · 需权限":""}</button>`
  ).join("")+'</div><small>灰色选项需在电脑登录 B 站或开通相应权益。以当前视频提供的画质为准。</small>' :
  "<p>先在新版电脑端打开大屏模式，等待视频加载。若没有画质选项，请在电脑端登录 B 站并检查播放器。</p>");
}
function render() {
  if (screenMode) { drawScreen(); return; }
  const s = room.current;
  $("#playing").innerHTML = `<div class="vinyl"></div><div><div class="eyebrow">${s ? (room.playing?"正在唱":"已暂停") : "准备开唱"}</div>
    <h2>${s?esc(s.title):"来点一首吧"}</h2><p class="muted">${s?esc(s.by)+" 点唱 · "+(s.alt?(room.backing?"伴奏":"原唱"):"P"+s.p):"在电脑上打开大屏模式，手机留在点歌台。"}</p></div>
    ${s?controls()+`<div class="row playback"><label class="row"><small>音量</small><input type="range" id="volume" min="0" max="100" value="${room.volume}"><small>${room.volume}%</small></label>${qualityControl()}</div>`:""}`;
  $("#queue").innerHTML = `<div class="line"><h3>待唱　<span class="accent">${room.queue.length}</span></h3><small>所有人都能调序</small></div>`+
    (room.queue.map((s,i)=>row(s,i,button("置顶","top","",s.id)+button("↑","up","",s.id)+button("↓","down","",s.id)+button("移除","remove","",s.id))).join("") || '<p class="empty">下一首，等你来点</p>');
  if(tab==="history") library();
}
function row(s,i,actions) {
  return `<div class="song"><span class="counter">${String(i+1).padStart(2,"0")}</span><div class="grow">
    <strong>${esc(s.title)}</strong><small>${esc(s.by || s.bv)} · ${esc(s.duration || "P"+s.p)}${s.alt?" · 含伴奏":""}</small></div>
    <div class="actions">${actions}</div></div>`;
}
function library() {
  $("#tabs").innerHTML = Object.entries({search:"点歌",favorites:"我的收藏",history:"已唱"}).map(([id,label])=>button(label,id,tab===id?"active":"")).join("");
  if (tab === "search") {
    $("#list").innerHTML = `<form id="search" class="row search"><div class="searchbox grow"><input name="query" value="${esc(searchText)}" placeholder="歌名、歌手、BV 号或分享链接" required maxlength="500" enterkeyhint="search"><button id="clearSearch" type="button" title="清空搜索" aria-label="清空搜索" ${searchText?"":"hidden"}>×</button></div><button class="primary">搜索</button></form>
      <div class="line"><small>可选择分 P，搭配伴奏版本</small>${button("手动点歌","manual","flat")}</div><div id="results"></div>`;
    results();
  } else {
    const songs = tab==="favorites"?favorites:room.history;
    $("#list").innerHTML = songs.map((s,i)=>row(s,i,button(tab==="favorites"?"取消收藏":"收藏",tab==="favorites"?"unsave":"save","",i)+button("再点","again","primary",i))).join("")
      || '<p class="empty">这里还没有歌曲</p>';
  }
}
function results() {
  $("#results").innerHTML = searches.map((s,i)=>row(s,i,button("选版本","detail","",i)+button("＋ 点歌","add","primary",i))).join("") ||
    '<p class="empty">搜一首你想唱的歌<br><small>也可以直接粘贴 B 站分享内容</small></p>';
}
function manual(q="", s=null) {
  const match = String(q).match(/BV[a-zA-Z0-9]{10}/);
  const page = Number(String(q).match(/[?&]p=(\d+)/)?.[1] || 1);
  const parts = s?.parts || [];
  const pages = parts.map(x=>`<option value="${x.p}" ${x.p===s.p?"selected":""}>P${x.p}　${esc(x.title)}</option>`).join("");
  popup("选择点唱版本",`<form id="custom" class="stack">
    <label>显示歌名<input name="title" required maxlength="150" placeholder="歌曲名" value="${esc(s?.title || "")}"></label>
    <label>视频与分 P<div class="row"><input name="bv" placeholder="BV 号或完整链接" required value="${esc(s?.bv || match?.[0] || "")}">
    ${pages?`<select name="p">${pages}</select>`:`<input type="number" name="p" min="1" max="9999" value="${page}" required aria-label="分 P">`}</div></label>
    <label>伴奏版（可选）<input name="alt" placeholder="另一条 BV 链接，或同视频分 P 序号"></label>
    <small>原唱与伴奏需分别提供。切换时从新版本开头播放。</small>
    <div class="row"><button value="save">收藏</button><button class="primary grow" value="add">加入歌单</button></div></form>`);
}
function parseVideo(text,p=1) {
  const bv = text.match(/BV[a-zA-Z0-9]{10}/)?.[0];
  if (!bv) throw Error("请粘贴有效 BV 号或完整视频链接");
  return {bv,p:Number(text.match(/[?&]p=(\d+)/)?.[1] || p)};
}
async function addSong(song,save=false) {
  if (save) favorites = (await api("save",song)).songs;
  else await change("add",song);
  modal.close();
  toast(save?"已加入收藏":"已点歌");
}

function qr() {
  if (cloud) {
    const code = room.code;
    api("invite", {code}).then(({svg}) => {
      for (const image of document.querySelectorAll('img[data-room="'+code+'"]'))
        image.src = "data:image/svg+xml;base64,"+svg;
    }).catch(error);
    return `<img class="qr" data-room="${code}" alt="用同唱 App 加入房间">`;
  }
  return `<img class="qr" src="qr/${room.code}" alt="扫码加入房间">`;
}
let stageTimer, stageBusy=false, reporting=false, lastStageReport="";
function stopStage() {
  if (!stageTimer) return;
  clearInterval(stageTimer);
  stageTimer=null;
  lastStageReport="";
  api("stageclose").catch(()=>{});
}
function screen() {
  screenMode = true;
  playerKey = "";
  main.innerHTML = `<section id="screen"><div class="line"><div class="row">${button("点歌台","back")}<strong>${esc(room.name)} · ${room.code}</strong></div>
    <div class="controls" id="desk"></div>${cloud ? button("B 站登录","bililogin") : ""}${button("全屏","fullscreen")}</div>
    <div class="stage"><div id="media"></div><aside class="stack">
    <div id="now"></div><button type="button" class="stack center" id="roomBadge" data-action="badge" title="点击放大或缩小房间码" aria-pressed="false">${qr()}<span>同唱扫码 · ${room.code}</span></button>
    <small id="hint">网页版可手动切歌。自动切歌、遥控音量和暂停请用 Windows 客户端。</small></aside></div></section>`;
  drawScreen();
}
function bounds(element) {
  const {x,y,width,height}=element.getBoundingClientRect();
  return [x,y,width,height].map(Math.round);
}
async function syncStage() {
  if (stageBusy || !screenMode || !room?.current || !stageTimer) return;
  const song=room.current, key=playerKey, source=room.backing ? song.alt : song;
  const revision=[room.restart,room.backing];
  const full=!!document.fullscreenElement;
  const payload={bv:source.bv,p:source.p,key,playing:room.playing,seek:room.seek||0,volume:room.volume,
    quality:room.quality??null,request:room.qualityRequest||0,viewport:[innerWidth,innerHeight],
    media:bounds($("#media")),badge:full?bounds($("#roomBadge")):null,
    bar:full?bounds($("#screen>.line")):null};
  stageBusy=true;
  try {
    const state=await api("stage",payload);
    if (!stageTimer || !screenMode || playerKey!==key) return;
    if (!state.ready) {
      $("#hint").textContent="正在加载 B 站官方页面，必要时在电脑上点击播放。";
      return;
    }
    $("#hint").textContent=state.height ? "大屏已连接 · 当前视频高度 "+state.height+" 像素" : "大屏已连接 · 等待播放";
    if (state.ended) {
      await change("ended",{id:song.id,revision});
      return;
    }
    if (state.options?.length && !reporting) {
      const report={id:song.id,revision,options:state.options,locked:state.locked,selected:state.selected,ack:state.ack};
      const signature=JSON.stringify(report);
      if (lastStageReport!==signature) {
        reporting=true;
        try {
          await change("qualities",report);
          lastStageReport=signature;
        } finally { reporting=false; }
      }
    }
  } catch (e) {
    if (stageTimer && $("#hint")) $("#hint").textContent=e.message;
  } finally { stageBusy=false; }
}
function sendControl() {
  $("#frame")?.contentWindow?.postMessage({kind:"singroom",playing:room.playing,volume:room.volume,seek:room.seek||0},"https://player.bilibili.com");
}
function drawScreen() {
  const song = room.current;
  $("#desk").innerHTML = controls();
  $("#now").innerHTML = `<div class="eyebrow">正在唱</div><h3>${esc(song?.title || "等待点歌")}</h3>
    <small>${esc(song?.by)}</small><p class="accent">下一首</p><p>${esc(room.queue[0]?.title || "还没有安排")}</p>`;
  const key = song ? [song.id,room.restart,room.backing].join("-") : "idle";
  if (playerKey !== key) {
    playerKey = key;
    if (cloud && !cloud.mobile && song) {
      $("#media").className="nativeStage";
      $("#media").replaceChildren();
      lastStageReport="";
      if (!stageTimer) stageTimer=setInterval(syncStage,650);
      syncStage();
      return;
    }
    stopStage();
    $("#media").className="";
    $("#hint").textContent = "网页版请手动切歌。自动切歌、快进、音量和暂停遥控请用 Windows 客户端。";
    const v = room.backing ? song.alt : song;
    $("#media").innerHTML = song ? `<iframe title="B 站播放器" id="frame" allow="autoplay; fullscreen" allowfullscreen
      src="https://player.bilibili.com/player.html?bvid=${v.bv}&p=${v.p}&danmaku=0&autoplay=1"></iframe>` :
      '<div class="hero"><div class="eyebrow">SINGROOM　/　LIVE</div><h1>等你开唱。</h1><div class="vinyl"></div></div>';
    $("#frame")?.addEventListener("load", sendControl);
  }
  if (stageTimer) syncStage();
  else sendControl();
}
function toggleFullscreen() {
  return document.fullscreenElement ? document.exitFullscreen() : $("#screen").requestFullscreen();
}
document.addEventListener("fullscreenchange", () => {
  if (stageTimer) requestAnimationFrame(syncStage);
  const button = $('#screen [data-action="fullscreen"]');
  if (button) button.textContent = document.fullscreenElement ? "退出全屏" : "全屏";
});
window.addEventListener("message", e => {
  if (!screenMode || !room?.current || e.origin!=="https://player.bilibili.com" || e.source!==$("#frame")?.contentWindow) return;
  if (e.data==="singroom-ready") {
    $("#hint").textContent = "大屏已连接 · 播放结束后自动切歌";
    sendControl();
  }
  if (e.data==="singroom-fullscreen") toggleFullscreen().catch(error);
  if (e.data==="singroom-ended") change("ended",{id:room.current.id,revision:[room.restart,room.backing]}).catch(error);
});
async function click(action,id) {
  switch(action) {
    case "login": return auth();
    case "register": return auth(true);
    case "logout": await api("logout"); roomAddress(); return home();
    case "home": return home();
    case "join": return join(id);
    case "scan": return scanRoom();
    case "badge": {
      const badge=$("#roomBadge");
      badge.setAttribute("aria-pressed",badge.getAttribute("aria-pressed")==="true"?"false":"true");
      if (stageTimer) requestAnimationFrame(syncStage);
      return;
    }
    case "screen": return screen();
    case "bililogin": return api("bililogin");
    case "qualitymenu": return qualityMenu();
    case "quality":
      await change("quality",{id:room.current.id,value:Number(id)});
      modal.close();
      return toast("已向大屏请求 "+qualityNames[id]);
    case "back": if (document.fullscreenElement) await document.exitFullscreen(); return controller();
    case "fullscreen": return toggleFullscreen();
    case "close": return modal.close();
    case "invite": return popup("邀请朋友",`${qr()}<h2 class="center">房间号　${room.code}</h2>${cloud ? '<p>打开同唱 App，点「扫码进房」对准上方二维码，也可手动输入六位房间号。</p>' : `<input readonly value="${esc(location.href)}" aria-label="房间链接">`}<p class="muted">新账号需另填注册邀请码。</p>`);
    case "retry": return location.reload();
    case "favorites": favorites = (await api("favorites")).songs; tab=action; return library();
    case "search": case "history": tab=action; return library();
    case "manual": return manual($("#search input").value);
    case "detail": {
      const s = searches[id];
      if (s.parts) return manual("",s);
      try { manual("",(await api("search",{query:s.bv})).songs[0]); }
      catch { manual("",s); }
      return;
    }
    case "add": return addSong(searches[id]);
    case "again": return addSong(tab==="favorites"?favorites[id]:room.history[id]);
    case "save": return addSong(room.history[id],true);
    case "unsave": favorites=(await api("unsave",favorites[id])).songs; return library();
    default: return change(action,{id});
  }
}
async function submit(form,submitter) {
  const d = Object.fromEntries(new FormData(form));
  switch(form.id) {
    case "login": case "register": await api(form.id,d); return home(true);
    case "create": return enter((await api("create",d)).room);
    case "join": return join(d.code);
    case "search": {
      searchRequest?.abort();
      const request = searchRequest = new AbortController();
      $("#results").innerHTML = '<div class="empty">正在搜索…</div>';
      try {
        const response = await api("search",d,request.signal);
        if (request.signal.aborted || !form.isConnected) return;
        searches = response.songs;
        if (!searches.length) throw Error("没搜到，换个关键词试试");
        if (form.isConnected) results();
      } catch(e) {
        if (request.signal.aborted || !form.isConnected) return;
        $("#results").innerHTML = `<div class="stack empty">${esc(e.message)}
          <a class="btn" target="_blank" rel="noopener noreferrer" href="https://search.bilibili.com/all?keyword=${encodeURIComponent(d.query)}">去 B 站搜索 ↗</a>${button("粘贴 BV 号点歌","manual")}</div>`;
        if (/BV[a-zA-Z0-9]{10}/.test(d.query)) manual(d.query);
      }
      return;
    }
    case "custom": {
      const song = {...parseVideo(d.bv,d.p),title:d.title};
      const alt = d.alt.trim();
      if (alt) song.alt = /^\d+$/.test(alt)?{bv:song.bv,p:Number(alt)}:parseVideo(alt);
      return addSong(song,submitter?.value==="save");
    }
  }
}
$("#home").dataset.action = "home";
document.addEventListener("input", e => {
  if (!e.target.matches("#search input")) return;
  searchText=e.target.value;
  $("#clearSearch").hidden = !searchText;
  searchRequest?.abort();
  if (!searchText) searches = [];
  if (!searchText || searchRequest) results();
  searchRequest=null;
});
document.addEventListener("click",async e=>{
  if (e.target.id === "clearSearch") {
    const input=$("#search input");
    input.value="";
    input.dispatchEvent(new Event("input",{bubbles:true}));
    input.focus();
    return;
  }
  const b = e.target.closest("[data-action]");
  if (!b || b.disabled) return;
  b.disabled=true;
  try { await click(b.dataset.action,b.dataset.id); } catch(e) { error(e); } finally { b.disabled=false; }
});
document.addEventListener("submit", async e=>{
  e.preventDefault();
  const b=e.submitter;
  if (b) b.disabled=true;
  try { await submit(e.target,b); } catch(e) { error(e); } finally { if (b) b.disabled=false; }
});
document.addEventListener("change",e=>{
  if (e.target.id==="volume") change("volume",{value:Number(e.target.value)}).catch(error);
});
home(true).catch(e => {
  main.innerHTML = `<section class="card stack"><h2>点歌台暂时无法连接</h2><p>${esc(e.message)}</p>${button("重新连接","retry","primary")}</section>`;
});
