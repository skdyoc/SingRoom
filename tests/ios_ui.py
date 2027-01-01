"""用本地文件和异步 WebKit 通道验证 iPhone 点歌，不访问外部网站。"""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.set_default_timeout(4500)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script("""
          window.singroomRoom = "123456";
          window.ops = [];
          let signedIn = false;
          const room = {name:"周末",code:"123456",current:null,queue:[],history:[],version:1,volume:75};
          window.webkit = {messageHandlers:{singroom:{postMessage: async message => {
            const [id,op,body] = message.split("|");
            ops.push(op);
            let result;
            if (op==="me") result=signedIn ? {name:"同唱",rooms:[room]} : {name:null};
            if (op==="login") { signedIn=true; result={name:"同唱"}; }
            if (op==="join" && signedIn && JSON.parse(body).code===room.code) result={room};
            if (op==="watch") return new Promise(()=>{});
            if (op==="cancel") return "";
            if (op==="scan") result={code:"123456"};
            if (op==="logout") { signedIn=false; result={ok:true}; }
            if (op==="search") {
              if (JSON.parse(body).query==="延迟") await new Promise(resolve=>window.finishSearch=resolve);
              result={songs:[{title:"点歌测试",bv:"BV17h411B7Zq",p:1}]};
            }
            if (op==="change") {
              room.current={...JSON.parse(body),id:"1",by:"同唱"};
              room.playing=true; room.version++; result={room};
            }
            if (!result) throw Error("未预期的操作 "+op);
            return id+"|200|"+JSON.stringify(result);
          }}}};
        """)
        page.goto(Path("web/index.html").resolve().as_uri())
        expect(page.locator(".welcome")).to_contain_text("加入房间 123456")
        page.fill("#login [name=name]", "同唱")
        page.fill("#login [name=password]", "local-only")
        page.click("#login button")
        expect(page.locator(".roomtop")).to_contain_text("周末")
        expect(page.locator('[data-action="screen"]')).to_have_count(0)
        expect(page.locator("#checkUpdate")).not_to_be_visible()
        page.fill("#search input", "点歌测试")
        page.click("#search .primary")
        page.click('[data-action="add"]')
        expect(page.locator("#playing")).to_contain_text("点歌测试")
        page.click('#clearSearch')
        expect(page.locator("#search input")).to_have_value("")
        expect(page.locator("#search input")).to_be_focused()
        expect(page.locator("#clearSearch")).not_to_be_visible()
        expect(page.locator("#results .song")).to_have_count(0)
        page.fill("#search input", "延迟")
        page.click("#search .primary")
        page.wait_for_function("!!window.finishSearch")
        page.click("#clearSearch")
        page.evaluate("finishSearch()")
        expect(page.locator("#search .primary")).to_be_enabled()
        expect(page.locator("#results")).not_to_contain_text("点歌测试")
        expect(page.locator("#search input")).to_be_focused()
        page.click('[data-action="home"].flat')
        page.click('[data-action="scan"]')
        expect(page.locator("#playing")).to_contain_text("点歌测试")
        assert page.evaluate("document.body.scrollWidth<=innerWidth")
        assert page.evaluate("ops.filter(op=>op==='join').length===2 && !ops.includes('updatecheck')")
        page.click('[data-action="logout"]')
        expect(page.locator("#login")).to_be_visible()
        assert not errors, errors
        browser.close()
        print("iOS interface OK")


if __name__ == "__main__":
    run()
