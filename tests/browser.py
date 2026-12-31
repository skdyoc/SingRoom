"""在隔离数据目录和两个浏览器会话中验证手机与大屏。"""
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

base = "http://127.0.0.1:18796/ktv/"


def run():
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        server = subprocess.Popen([sys.executable, "-m", "server.main", "--port", "18796", "--data", tmp])
        try:
            for _ in range(60):
                try:
                    if urlopen(base+"healthz", timeout=1).status == 200:
                        break
                except OSError:
                    time.sleep(.1)
            invite = (Path(tmp) / "invite.txt").read_text()
            browser = pw.chromium.launch()
            errors = []
            pc, mobile = [browser.new_page(viewport={"width": w, "height": h}) for w,h in [(1366,820),(390,844)]]
            for page, name in [(pc, "电脑用户"), (mobile, "手机用户")]:
                page.set_default_timeout(10000)
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.add_init_script(path="windows/Player.js")
                page.route("https://player.bilibili.com/**", lambda route: route.fulfill(
                    content_type="text/html; charset=utf-8", body="""<body>静默测试页面<video></video>
                    <button id="videoFull" onclick="document.querySelector('video').requestFullscreen()">全屏</button>
                    <script>
                    const testVideo=document.querySelector("video");
                    testVideo.play=()=>{window.started=true;return Promise.resolve()};
                    testVideo.pause=()=>{window.started=false};
                    </script></body>"""))
                page.goto(base)
                page.locator('[data-action="register"]').click()
                page.locator('[name="name"]').fill(name)
                page.locator('[name="password"]').fill("local-test-only")
                page.locator('[name="invite"]').fill(invite)
                page.locator('#register button').click()
                page.wait_for_selector("#join")
            pc.locator("#create input").fill("一起唱")
            pc.locator("#create button").click()
            pc.wait_for_selector("#playing")
            code = pc.url.split("=")[-1]
            mobile.locator("#join input").fill(code)
            mobile.locator("#join button").click()
            pc.locator('[data-action="screen"]').click()
            for i in (1, 2, 3, 4):
                mobile.locator('[data-action="manual"]').click()
                mobile.locator('[name="title"]').fill("测试视频 "+str(i))
                mobile.locator('[name="bv"]').fill("BV000000000"+str(i))
                mobile.locator('#custom [value="add"]').click()
                mobile.locator("#custom").wait_for(state="hidden")
            expect(pc.locator("#now")).to_contain_text("测试视频 2")
            expect(pc.locator("#hint")).to_contain_text("大屏已连接")
            pc.bring_to_front()
            player = pc.locator("#frame").element_handle().content_frame()
            player.wait_for_function("() => window.started === true")
            pc.locator('[data-action="pause"]').click()
            expect(mobile.locator("#playing")).to_contain_text("继续")
            # 跨窗口消息异步到达，手机刷新不代表大屏已经处理完毕。
            player.wait_for_function("() => window.started === false")
            mobile.locator('[data-action="play"]').click()
            expect(pc.locator("#desk")).to_contain_text("暂停")
            expect(pc.locator("#frame")).to_have_attribute("title", "B 站播放器")
            player.wait_for_function("() => window.started === true")
            mobile.locator('[data-action="forward"]').click()
            player.wait_for_function("() => testVideo.currentTime === 10")
            pc.locator('[data-action="rewind"]').click()
            player.wait_for_function("() => testVideo.currentTime === 0")
            # 从播放器自己的全屏按钮进入，自动播放下一首后仍由外层大屏保持全屏。
            player.click("#videoFull")
            expect(pc.locator("#screen:fullscreen")).to_have_count(1)
            expect(pc.locator("#screen .qr")).to_be_visible()
            expect(pc.locator("#screen .qr")).to_have_count(1)
            player.evaluate("testVideo.dispatchEvent(new Event('ended'))")
            expect(mobile.locator("#playing")).to_contain_text("测试视频 2")
            expect(pc.locator("#now h3")).to_contain_text("测试视频 2")
            assert pc.evaluate("document.fullscreenElement?.id === 'screen'")
            assert pc.evaluate("document.querySelector('#frame').clientHeight === innerHeight")
            pc.mouse.move(500, 10)
            pc.locator('[data-action="fullscreen"]').click()
            expect(pc.locator(":fullscreen")).to_have_count(0)
            pc.locator('[data-action="fullscreen"]').click()
            expect(pc.locator("#screen:fullscreen")).to_have_count(1)
            mobile.locator('[data-action="skip"]').click()
            expect(pc.locator("#now h3")).to_contain_text("测试视频 3")
            assert pc.evaluate("document.fullscreenElement?.id === 'screen'")
            pc.bring_to_front()
            pc.mouse.move(550, 10)
            pc.locator('#desk [data-action="skip"]').click()
            expect(pc.locator("#now h3")).to_contain_text("测试视频 4")
            assert pc.evaluate("document.fullscreenElement?.id === 'screen'")
            pc.evaluate("document.exitFullscreen()")
            mobile.locator('[data-action="invite"]').click()
            mobile.locator(".qr").wait_for()
            mobile.locator(".qr").evaluate("img => img.decode()")
            mobile.locator('[data-action="close"]').click()
            for page, tag in [(mobile, "mobile"), (pc, "stage")]:
                assert page.evaluate("document.body.scrollWidth<=innerWidth")
                Path(".build").mkdir(exist_ok=True)
                page.screenshot(path=".build/"+tag+".png",full_page=True)
            assert not errors, errors
            browser.close()
            print("browser OK")
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    run()
