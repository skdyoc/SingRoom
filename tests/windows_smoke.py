"""仅在独立 Windows 构建环境中检查 WebView2 是否能显示自建登录页。"""
from pathlib import Path
from subprocess import Popen, run
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen


def smoke():
    url = "http://127.0.0.1:18798/ktv/"
    with TemporaryDirectory() as folder:
        service = Popen([sys.executable, "-X", "utf8", "-m", "server.main",
                         "--port", "18798", "--data", folder])
        try:
            for _ in range(12):
                if service.poll() is not None:
                    raise RuntimeError(f"测试服务提前退出，退出码 {service.returncode}")
                try:
                    with urlopen(url + "healthz", timeout=1) as r:
                        if r.status == 200:
                            break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("测试服务器启动超时")
            version = Path("VERSION").read_text().strip()
            run([str(Path(f".build/desktop-{version}/SingRoom.exe").resolve()), "--selftest", url],
                timeout=40, check=True)
            print("WebView2 login page OK")
        finally:
            service.terminate()
            service.wait(timeout=10)


if __name__ == "__main__":
    smoke()
