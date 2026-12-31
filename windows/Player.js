(() => {
  if (location.origin !== "https://player.bilibili.com" || location.pathname !== "/player.html" || parent === window) return;
  if (!document.referrer) return;
  const app = new URL(document.referrer).origin;
  // 切歌会替换整个播放器。把播放器的全屏操作交给始终保留的同唱大屏。
  function fullScreen() {
    parent.postMessage("singroom-fullscreen", app);
    return Promise.resolve();
  }
  for (const name of ["requestFullscreen","webkitRequestFullscreen","webkitRequestFullScreen"]) {
    if (typeof Element.prototype[name]==="function") Element.prototype[name] = fullScreen;
  }
  let active = null;
  let seek = null;
  window.addEventListener("message", event => {
    if (event.source !== parent || event.origin !== app || event.data?.kind !== "singroom") return;
    const {volume, playing} = event.data;
    if (!active || typeof playing !== "boolean" || !Number.isInteger(volume) || volume < 0 || volume > 100) return;
    active.volume = volume / 100;
    if (Number.isSafeInteger(event.data.seek)) {
      if (seek !== null && seek !== event.data.seek) {
        active.currentTime = Math.max(0, active.currentTime + event.data.seek - seek);
      }
      seek = event.data.seek;
    }
    if (playing && active.paused && !active.ended) active.play().catch(() => {});
    if (!playing) active.pause();
  });
  function connect() {
    const video = document.querySelector("video");
    if (!video || video === active) return;
    active = video;
    seek = null;
    video.addEventListener("ended", () => {
      if (video === active) parent.postMessage("singroom-ended", app);
    }, {once:true});
    parent.postMessage("singroom-ready", app);
  }
  document.addEventListener("DOMContentLoaded", () => {
    connect();
    new MutationObserver(connect).observe(document.body, {childList:true,subtree:true});
  });
})();
