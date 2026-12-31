"use strict";
// 更新只通过安装包内的原生通道进行，网页不提供安装入口。
if (cloud && !cloud.ios) {
  const button = $("#checkUpdate"), panel = $("#updates"), banner = $("#newVersion");
  const state = $("#updateState"), notes = $("#updateNotes"), hint = $("#updateHint");
  const install = $("#installUpdate"), close = $("#dismissUpdate"), progress = $("#updateProgress");
  const platform = cloud.mobile ? "Android" : "Windows";
  let release, checking = false, installing = false, dismissed;
  button.hidden = false;

  async function native(op, data, onProgress) {
    const response = await cloud.request(op, data, null, onProgress);
    const value = await response.json();
    if (!response.ok) throw Error(value.error || "更新失败，请稍后重试");
    return value;
  }
  function details() {
    banner.hidden = true;
    if (!panel.open) panel.showModal();
  }
  async function check(manual) {
    if (manual) details();
    if (checking || installing) return;
    checking = true;
    install.hidden = true;
    notes.textContent = hint.textContent = "";
    state.textContent = "正在检查更新…";
    try {
      release = await native("updatecheck", {});
      const version = platform+" · v"+release.current;
      $("#installedVersion").textContent = version;
      button.title = version+" · 检查更新";
      button.classList.toggle("available", release.available);
      button.querySelector("span").textContent = release.available ? "发现新版" : "检查更新";
      banner.hidden = !release.available || panel.open || dismissed === release.latest;
      banner.querySelector("span").textContent = "同唱 v"+release.latest+" 可更新";
      if (!release.available) {
        state.textContent = "已是最新版本";
        return;
      }
      state.textContent = "发现新版 v"+release.latest;
      notes.textContent = release.notes;
      hint.textContent = cloud.mobile ? "将打开系统安装界面，首次更新可能需要允许同唱安装应用。"
        : "安装时会关闭并重新打开同唱，播放会中断，之后需要重新登录。";
      install.textContent = "下载并安装 · "+(release.size/1048576).toFixed(1)+" MB";
      install.hidden = false;
    } catch (e) {
      state.textContent = "暂时无法检查更新";
      hint.textContent = e.message;
    } finally { checking = false; }
  }
  button.onclick = () => check(true);
  $("#reviewUpdate").onclick = () => check(true);
  $("#laterUpdate").onclick = () => { banner.hidden = true; dismissed = release.latest; };
  close.onclick = () => panel.close();
  panel.oncancel = e => { if (installing) e.preventDefault(); };
  install.onclick = async () => {
    if (installing || !release?.available) return;
    installing = close.disabled = install.disabled = true;
    progress.hidden = false;
    progress.value = 0;
    state.textContent = "正在准备安装包…";
    try {
      const result = await native("updateinstall", {version:release.latest}, percent => {
        progress.value = percent;
        state.textContent = percent === 100 ? "正在校验安装包…" : "正在下载 "+percent+"%";
      });
      if (result.permission) {
        state.textContent = "请允许同唱安装应用";
        hint.textContent = "在系统设置中允许后，返回这里再次点「下载并安装」。";
      } else {
        state.textContent = "已启动安装程序";
        hint.textContent = cloud.mobile ? "请在系统安装界面确认更新。" : "更新完成后同唱会重新打开。";
      }
    } catch (e) {
      state.textContent = "更新未完成";
      hint.textContent = e.message;
    } finally {
      progress.hidden = true;
      installing = close.disabled = install.disabled = false;
    }
  };
  check(false);
  setInterval(() => { if (!document.hidden && !panel.open) check(false); }, 6*3600000);
}
