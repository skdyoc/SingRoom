"""分别模拟 Windows 的 WebMessage 和 Android 的 MessagePort，测试内置页面。"""
from pathlib import Path
import json
from playwright.sync_api import expect, sync_playwright


def test_bridge(browser, desktop, entry="link"):
    page = browser.new_page()
    page.set_default_timeout(5000)
    assets = {"index.html","style.css","app.js","cloud.js","update.js","icon.png"}

    def serve(route):
        name = route.request.url.split("?")[0].split("/")[-1]
        assert name in assets
        route.fulfill(path=Path("web") / name)

    page.route("https://app.singroom.invalid/**", serve)
    page.add_init_script("window.testDesktop="+json.dumps(desktop)+";"+"""
      let reply, nativePort, loggedIn = location.search !== "";
      window.operations = [];
      window.upgrade = false;
      function receive(message) {
        const [id, op, body]=message.split("|");
        operations.push(op);
        if (op==="watch") return;
        let value=null;
        if (op==="updatecheck") value={current:"0.3.0",latest:upgrade?"0.3.1":"0.3.0",
          notes:"改进同步 <b>不是标签</b>",size:152348,available:upgrade};
        if (op==="updateinstall") {
          if (!upgrade || JSON.parse(body).version !== "0.3.1") throw Error("unexpected install");
          reply(id+"|102|45");
          setTimeout(() => reply(id+'|200|{"started":true}'),300);
          return;
        }
        if (op==="login") { loggedIn=true; value={name:"测试"}; }
        if (op==="scan") value=window.scanResult;
        if (op==="invite") value={svg:btoa('<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160"/>')};
        if (op==="bililogin" || op==="stageclose") value={};
        if (op==="stage") {
          window.stageInfo=JSON.parse(body);
          value={ready:true,options:[80,16,0],selected:0,locked:[80],ack:0};
        }
        if (op==="change" && JSON.parse(body).action!=="skip") {
          window.lastChange=JSON.parse(body);
          value={room:null};
        }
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
        if entry=="scan":
            page.evaluate('window.scanResult={code:"987654"}')
            page.click('[data-action="scan"]')
            expect(page.locator(".welcome")).to_contain_text("加入房间 987654")
            expect(page.locator('#login [name="password"]')).to_have_value("12345678")
            assert not page.evaluate("operations.includes('join')")
        page.click("#login button")
    if entry in ("recent", "number", "lobbyScan"):
        page.wait_for_selector("#join")
        # 模拟同一文档收到第二次原生通道初始化通知。
        page.evaluate("openChannel()")
        if entry == "recent":
            page.click('[data-action="join"]')
        elif entry=="lobbyScan":
            for value in ({}, {"code":"https://example.org"}, {"code":"1234567"}):
                page.evaluate("value=>window.scanResult=value",value)
                page.click('[data-action="scan"]')
                expect(page.locator('[data-action="scan"]')).to_be_enabled()
                assert not page.evaluate("operations.includes('join')")
            page.evaluate('window.scanResult={code:"987654"}')
            page.click('[data-action="scan"]')
        else:
            page.fill('#join [name="code"]', "987654")
            page.click("#join .primary")
    expect(page.locator(".roomtop")).to_contain_text("同唱测试")
    expect(page.locator('[data-action="screen"]')).to_have_count(1 if desktop else 0)
    expect(page.locator('[data-action="scan"]')).to_have_count(0 if desktop else 1)
    page.wait_for_function("operations.includes('watch')")
    assert page.evaluate("operations.filter(op => op === 'join').length") == 1
    if entry == "link":
        page.evaluate("""update({...room,version:2,current:{title:"白屏",id:"v",bv:"BV1gy421z7PF",p:1},
                    restart:0,backing:false,playing:true,qualities:[80,16,0],selected:0,locked:[80]})""")
        page.fill("#search input", "测试")
        page.click("#clearSearch")
        expect(page.locator("#search input")).to_be_focused()
        expect(page.locator("#search input")).to_have_value("")
        if desktop:
            page.click('[data-action="bililogin"]')
            page.wait_for_function('operations.includes("bililogin")')
            page.click('[data-action="screen"]')
            page.wait_for_function('window.lastChange?.action==="qualities"')
            assert page.evaluate("lastChange.selected===0 && lastChange.locked[0]===80")
            page.click('[data-action="fullscreen"]')
            page.wait_for_function("stageInfo.badge?.[2]>=70 && stageInfo.media[2]===innerWidth")
            expect(page.locator("#screen img.qr")).to_have_count(1)
            expect(page.locator("#roomBadge")).to_be_visible()
            page.click("#roomBadge")
            page.wait_for_function("stageInfo.badge?.[2]>250")
            page.click("#roomBadge")
            page.wait_for_function("stageInfo.badge?.[2]<150")
            page.evaluate("document.exitFullscreen()")
            page.click('[data-action="back"]')
            page.wait_for_function('operations.includes("stageclose")')
        else:
            page.click('[data-action="qualitymenu"]')
            expect(page.locator('[data-action="quality"][data-id="80"]')).to_be_disabled()
            page.click('[data-action="quality"][data-id="16"]')
            page.wait_for_function("window.lastChange?.action==='quality' && lastChange.value===16 && lastChange.id==='v'")
            assert "stage" not in page.evaluate("operations")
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
    if entry == "link":
        page.wait_for_function("operations.includes('updatecheck')")
        expect(page.locator("#updates")).not_to_be_visible()
        page.click("#checkUpdate")
        expect(page.locator("#updates")).to_contain_text("已是最新版本")
        page.click("#dismissUpdate")
        page.evaluate("upgrade=true")
        page.click("#checkUpdate")
        expect(page.locator("#updates")).to_contain_text("0.3.1")
        expect(page.locator("#updates b")).to_have_count(0)
        assert "updateinstall" not in page.evaluate("operations")
        page.click("#installUpdate")
        expect(page.locator("#updates")).to_contain_text("45%")
        expect(page.locator("#updates")).to_contain_text("已启动")
        assert page.evaluate("operations.filter(op => op==='updateinstall').length") == 1
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for device in (True, False):
            test_bridge(browser, device)
        for entry in ("recent", "number", "scan", "lobbyScan"):
            test_bridge(browser, False, entry)
        browser.close()
        print("Native UI OK")
