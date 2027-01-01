"""回归大屏页面遮挡和播放器被隐藏的情况。只使用本地页面。"""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        url = "https://www.bilibili.com/video/BV0000000000/"
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body="""
            <style>
            header, aside {position:fixed;z-index:2147483647;top:0;right:0;background:white}
            header {left:0;height:90px} aside {width:330px;height:100vh}
            video, .bpx-docker {width:100%;height:100%;background:lime}
            </style>
            <div id="app"><header id="biliMainHeader">导航</header>
              <main><section><div id="bilibili-player">
                <div class="bpx-docker"><video></video><button id="quality">清晰度</button></div>
              </div></section><aside>推荐</aside></main>
            </div>
        """))
        page.goto(url)
        script = Path("windows/Stage.js").read_text(encoding="utf8")
        control = dict(bv="BV0000000000", playing=False, volume=0, seek=0, request=0, quality=None)
        for step in range(3):
            if step == 1:
                page.evaluate("""() => {
                  document.body.insertAdjacentHTML("beforeend","<header>后加载的导航</header>");
                  const node=document.querySelector("#bilibili-player");
                  node.replaceWith(node.cloneNode(true));
                }""")
            if step == 2:
                page.set_viewport_size({"width": 965, "height": 611})
            assert page.evaluate(script, control)["ready"]
            expect(page.locator("video")).to_be_visible()
            expect(page.locator("#quality")).to_be_visible()
            assert page.evaluate("""() => {
              const box=document.querySelector("#bilibili-player");
              const rect=box.querySelector("video").getBoundingClientRect();
              return rect.width===innerWidth && rect.height===innerHeight &&
                [...document.querySelectorAll("header,aside")].every(n=>!n.getClientRects().length) &&
                [[5,5],[innerWidth-5,5],[innerWidth-5,innerHeight/2]].every(
                  ([x,y])=>box.contains(document.elementFromPoint(x,y)));
            }"""), "导航或侧栏遮挡画面，或视频未填满窗口"
        browser.close()
        print("Stage video and header isolation OK")


if __name__ == "__main__":
    run()
