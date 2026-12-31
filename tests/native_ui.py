"""分别模拟 Windows 的 WebMessage 和 Android 的 MessagePort，测试内置页面。"""
from pathlib import Path
import json
from playwright.sync_api import expect, sync_playwright


def test_bridge(browser, desktop):
    page = browser.new_page()
    page.set_default_timeout(5000)
    assets = {"index.html","style.css","app.js","cloud.js","icon.png"}

    def serve(route):
        name = route.request.url.split("?")[0].split("/")[-1]
        assert name in assets
        route.fulfill(path=Path("web") / name)

    page.route("https://app.singroom.invalid/**", serve)
    page.add_init_script("window.testDesktop="+json.dumps(desktop)+";"+"""
      let reply;
      function receive(message) {
        const [id, op]=message.split("|");
        if (op==="watch") return;
        let value=null;
        if (op==="me") value={name:"测试",rooms:[]};
        if (op==="join") value={room:{name:"同唱测试",code:"987654",version:1,
          queue:[],current:null,history:[],volume:75}};
        if (value) reply(id+"|200|"+JSON.stringify(value));
      }
      if (window.testDesktop) {
        window.chrome ??= {};
        window.chrome.webview={
          addEventListener(name, cb){reply=data=>cb({data});},
          postMessage:receive
        };
      } else {
        addEventListener("load",()=>{
          const pair = new MessageChannel();
          reply = data => pair.port1.postMessage(data);
          pair.port1.onmessage = e => receive(e.data);
          window.postMessage("singroom-init", location.origin, [pair.port2]);
        });
      }
    """)
    page.goto("https://app.singroom.invalid/index.html?room=987654")
    expect(page.locator(".roomtop")).to_contain_text("同唱测试")
    expect(page.locator('[data-action="screen"]')).to_have_count(1 if desktop else 0)
    page.locator(".brand img").evaluate("img=>img.decode()")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for device in (True, False):
            test_bridge(browser, device)
        browser.close()
        print("Native UI OK")
