"use strict";
// 只有安装包中的本地界面可以通过原生通道访问预设的同唱接口。
const cloud = (() => {
  if (location.origin !== "https://app.singroom.invalid") return null;
  const desktop = window.chrome?.webview;
  const waiting = new Map();
  let serial = 0;
  const ready = new Promise(resolve => {
    function receive(event) {
      if (typeof event.data !== "string") return;
      const i = event.data.indexOf("|");
      const j = event.data.indexOf("|", i+1);
      const id = Number(event.data.slice(0, i));
      const request = waiting.get(id);
      if (!request || i < 1 || j < 0) return;
      const status = Number(event.data.slice(i+1, j));
      const result = event.data.slice(j+1);
      request.done(new Response(result, {status}));
    }
    if (desktop) {
      desktop.addEventListener("message", receive);
      resolve(desktop);
    } else {
      window.addEventListener("message", event => {
        if (event.data !== "singroom-init" || event.ports.length !== 1) return;
        const port = event.ports[0];
        port.onmessage = receive;
        resolve(port);
      });
    }
  });
  function request(op, data, signal) {
    return new Promise((resolve,reject) => {
      const id = ++serial;
      const timeout = setTimeout(() => finish(reject, Error("连接超时，请检查网络后重试")), 38000);
      const cancel = () => finish(reject, new DOMException("已取消","AbortError"));
      function finish(fn, value) {
        signal?.removeEventListener("abort", cancel);
        clearTimeout(timeout);
        waiting.delete(id);
        fn(value);
      }
      if (signal?.aborted) return cancel();
      signal?.addEventListener("abort", cancel, {once:true});
      waiting.set(id, {done:r => finish(resolve,r)});
      ready.then(channel => {
        if (waiting.has(id)) channel.postMessage(id+"|"+op+"|"+JSON.stringify(data));
      }).catch(err => finish(reject,err));
    });
  }
  return {request, mobile:!desktop};
})();
