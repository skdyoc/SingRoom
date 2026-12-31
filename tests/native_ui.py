"""分别模拟 Windows 的 WebMessage 和 Android 的 MessagePort，测试内置页面。"""
from pathlib import Path
import json
from playwright.sync_api import expect, sync_playwright


def test_bridge(browser, desktop, entry="link"):
    page = browser.new_page()
    page.set_default_timeout(5000)
    assets = {"index.html","style.css","app.js","cloud.js","icon.png"}

    def serve(route):
        name = route.request.url.split("?")[0].split("/")[-1]
        assert name in assets
        route.fulfill(path=Path("web") / name)

    page.route("https://app.singroom.invalid/**", serve)
    page.add_init_script("window.testDesktop="+json.dumps(desktop)+";"+"""
      let reply, nativePort, loggedIn = location.search !== "";
      window.operations = [];
      function receive(message) {
        const [id, op, body]=message.split("|");
        operations.push(op);
        if (op==="watch") return;
        let value=null;
        if (op==="login") { loggedIn=true; value={name:"测试"}; }
        const room={name:"同唱测试",code:"987654"};
        if (op==="me") value=loggedIn ? {name:"测试",rooms:[room]} : {name:null};
        if (op==="join" && loggedIn && JSON.parse(body).code===room.code)
          value={room:{...room,version:1,queue:[],current:null,history:[],volume:75}};
        if (value) reply(id+"|200|"+JSON.stringify(value));
      }
      if (window.testDesktop) {
        window.chrome ??= {};
        window.chrome.webview={
          addEventListener(name, cb){reply=data=>cb({data});},
          postMessage:receive
        };
      } else {
        window.openChannel = () => {
          nativePort?.close();
          const pair = new MessageChannel();
          nativePort = pair.port1;
          reply = data => pair.port1.postMessage(data);
          pair.port1.onmessage = e => receive(e.data);
          window.postMessage("singroom-init", location.origin, [pair.port2]);
        };
        addEventListener("load", openChannel);
      }
    """)
    page.goto("https://app.singroom.invalid/index.html" + ("?room=987654" if entry=="link" else ""))
    if entry != "link":
        page.fill('#login [name="name"]', "测试")
        page.fill('#login [name="password"]', "12345678")
        page.click("#login button")
        page.wait_for_selector("#join")
        # 模拟同一文档收到第二次原生通道初始化通知。
        page.evaluate("openChannel()")
        if entry == "recent":
            page.click('[data-action="join"]')
        else:
            page.fill('#join [name="code"]', "987654")
            page.click("#join button")
    expect(page.locator(".roomtop")).to_contain_text("同唱测试")
    expect(page.locator('[data-action="screen"]')).to_have_count(1 if desktop else 0)
    page.wait_for_function("operations.includes('watch')")
    assert page.evaluate("operations.filter(op => op === 'join').length") == 1
    if entry == "recent":
        # 切歌已发出但尚未收到回执时重建通道，不能自动重复切歌。
        page.evaluate("""() => {
          window.changeError = "";
          cloud.request("change", {action:"skip"}).catch(e => { changeError = e.message; });
        }""")
        page.wait_for_function("operations.includes('change')")
        page.evaluate("openChannel()")
        page.wait_for_function("changeError.includes('重建')")
        page.wait_for_function("operations.filter(op => op === 'watch').length === 2")
        assert page.evaluate("operations.filter(op => op === 'change').length") == 1
    page.locator(".brand img").evaluate("img=>img.decode()")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for device in (True, False):
            test_bridge(browser, device)
        for entry in ("recent", "number"):
            test_bridge(browser, False, entry)
        browser.close()
        print("Native UI OK")
