"use strict";
// 只有安装包中的本地界面可以通过原生通道访问预设的同唱接口。
const cloud = (() => {
  const ios = location.protocol === "file:" && window.webkit?.messageHandlers?.singroom;
  if (!ios && location.origin !== "https://app.singroom.invalid") return null;
  const desktop = window.chrome?.webview;
  const waiting = new Map();
  let channel = ios || desktop;
  let serial = 0;
  function receive(event) {
    if (typeof event.data !== "string") return;
    const i = event.data.indexOf("|");
    const j = event.data.indexOf("|", i+1);
    const id = Number(event.data.slice(0, i));
    const request = waiting.get(id);
    if (!request || i < 1 || j < 0) return;
    const status = Number(event.data.slice(i+1, j));
    const result = event.data.slice(j+1);
    if (status === 102) { request.progress?.(Number(result)); return; }
    request.done(new Response(result, {status}));
  }
  const ready = new Promise(resolve => {
    if (ios) {
      resolve();
    } else if (desktop) {
      desktop.addEventListener("message", receive);
      resolve();
    } else {
      window.addEventListener("message", event => {
        if (event.data !== "singroom-init" || event.ports.length !== 1) return;
        // ready 只标记首次就绪，后续请求始终使用当前通道。
        if (channel) {
          channel.close();
          // 已发送的操作可能已经生效，避免重放点歌或切歌。
          for (const request of waiting.values()) {
            if (request.sent) request.disconnected();
          }
        }
        channel = event.ports[0];
        channel.onmessage = receive;
        resolve();
      });
    }
  });
  function request(op, data, signal, progress) {
    return new Promise((resolve,reject) => {
      const id = ++serial;
      // 相机授权和取景由用户结束，不套用网络请求的超时。
      const timeout = op==="scan" ? null : setTimeout(() => finish(reject, Error("连接超时，请检查网络后重试")),
        op==="updateinstall" ? 180000 : 38000);
      const cancel = () => {
        if (ios && waiting.get(id)?.sent) ios.postMessage(id+"|cancel|{}").catch(()=>{});
        finish(reject, new DOMException("已取消","AbortError"));
      };
      function finish(fn, value) {
        signal?.removeEventListener("abort", cancel);
        clearTimeout(timeout);
        waiting.delete(id);
        fn(value);
      }
      if (signal?.aborted) return cancel();
      signal?.addEventListener("abort", cancel, {once:true});
      const request = {
        progress,
        done:r => finish(resolve,r),
        disconnected:() => finish(reject,Error("连接已重建，请核对房间状态后重试")),
        sent:false
      };
      waiting.set(id, request);
      ready.then(() => {
        if (!waiting.has(id)) return;
        request.sent = true;
        const reply = channel.postMessage(id+"|"+op+"|"+JSON.stringify(data));
        if (ios) return reply.then(data => receive({data}));
      }).catch(err => finish(reject,err));
    });
  }
  return {request, mobile:!desktop, ios:!!ios};
})();
