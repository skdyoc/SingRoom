"""在安装了 Xcode 的 Mac 上构建 iPhone 真机 IPA，或运行模拟器测试。"""
from pathlib import Path
import argparse
import json
import os
import platform
import plistlib
import shutil
import subprocess
import tempfile
import time
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text().strip()
BUNDLE = "io.github.skdyoc.singroom"
MIN_OS = "16.0"
ASSETS = ("index.html", "app.js", "cloud.js", "update.js", "style.css", "icon.png")


def run(*args, output=False):
    print("+", *args, flush=True)
    result = subprocess.run(args, cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE if output else None)
    return result.stdout.strip() if output else None


def icons(work, app, sdk):
    catalog = work / "Assets.xcassets"
    icon = catalog / "AppIcon.appiconset"
    icon.mkdir(parents=True)
    info = dict(version=1, author="xcode")
    (catalog / "Contents.json").write_text(json.dumps(dict(info=info)))
    (icon / "Contents.json").write_text(json.dumps(dict(info=info, images=[
        dict(filename="AppIcon.png", idiom="universal", platform="ios", size="1024x1024")
    ])))
    run("sips", "-z", "1024", "1024", "web/icon.png", "--out", icon / "AppIcon.png")
    part = work / "icons.plist"
    run("xcrun", "actool", catalog, "--platform", sdk, "--minimum-deployment-target", MIN_OS,
        "--target-device", "iphone", "--app-icon", "AppIcon", "--output-partial-info-plist", part,
        "--compile", app)
    return plistlib.loads(part.read_bytes())


def compile_app(work, simulator):
    app = work / "Payload/SingRoom.app"
    web = app / "web"
    web.mkdir(parents=True)
    sdk = "iphonesimulator" if simulator else "iphoneos"
    major, minor, patch = map(int, VERSION.split("."))
    info = dict(CFBundleDevelopmentRegion="zh_CN", CFBundleDisplayName="同唱",
                CFBundleIdentifier=BUNDLE, CFBundleExecutable="SingRoom", CFBundleName="SingRoom",
                CFBundleInfoDictionaryVersion="6.0", CFBundlePackageType="APPL",
                CFBundleShortVersionString=VERSION, CFBundleVersion=str(major*1000000+minor*1000+patch),
                CFBundleSupportedPlatforms=["iPhoneSimulator" if simulator else "iPhoneOS"],
                CFBundleURLTypes=[dict(CFBundleURLName=BUNDLE+".join", CFBundleURLSchemes=["singroom"])],
                MinimumOSVersion=MIN_OS, LSRequiresIPhoneOS=True, UIDeviceFamily=[1], UILaunchScreen={},
                UISupportedInterfaceOrientations=["UIInterfaceOrientationPortrait"],
                NSCameraUsageDescription="对准同唱大屏的房间二维码，识别后加入房间。画面只在手机本地处理。",
                UIUserInterfaceStyle="Dark")
    info.update(icons(work, app, sdk))
    (app / "Info.plist").write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
    for name in ASSETS:
        shutil.copyfile(ROOT/"web"/name, web/name)
    shutil.copyfile(ROOT/"cloud.json", app/"cloud.json")
    arch = platform.machine() if simulator else "arm64"
    target = arch+"-apple-ios"+MIN_OS+("-simulator" if simulator else "")
    sdk_path = run("xcrun", "--sdk", sdk, "--show-sdk-path", output=True)
    flags = ["-D", "IOS_SMOKE", "tests/IOSSmoke.swift"] if simulator else ["-O", "-Xlinker", "-no_adhoc_codesign"]
    run("xcrun", "--sdk", sdk, "swiftc", "-parse-as-library", "-swift-version", "5",
        "-target", target, "-sdk", sdk_path, "-module-name", "SingRoom",
        "ios/App.swift", "ios/Cloud.swift", "ios/RoomScanner.swift", *flags, "-o", app/"SingRoom")
    run("plutil", "-lint", app/"Info.plist")
    run("file", app/"SingRoom")
    return app


def smoke(app, check_server):
    devices = json.loads(run("xcrun", "simctl", "list", "devices", "available", "-j", output=True))["devices"]
    # 优先选择与使用的 SDK 匹配的运行时，避免跨版本模拟器首次启动过慢。
    sdk = run("xcrun", "--sdk", "iphonesimulator", "--show-sdk-version", output=True)
    preferred = ".iOS-" + "-".join(sdk.split(".")[:2])
    runtimes = sorted(devices, key=lambda name: preferred in name, reverse=True)
    device = next(d for runtime in runtimes if ".iOS-" in runtime
                  for d in devices[runtime] if d["name"].startswith("iPhone") and d["state"] == "Shutdown")
    udid = device["udid"]
    print("Testing", device["name"])
    sim = ("xcrun", "simctl")
    run(*sim, "boot", udid)
    try:
        run(*sim, "bootstatus", udid, "-b")
        run(*sim, "install", udid, app)
        folder = Path(run(*sim, "get_app_container", udid, BUNDLE, "data", output=True))
        status = folder/"Documents/smoke.txt"

        def wait_for(expected):
            for _ in range(100):
                result = status.read_text() if status.exists() else ""
                if result == expected:
                    print("iPhone WebKit OK:", result, flush=True)
                    return
                if result.startswith("failed"):
                    break
                time.sleep(1)
            raise RuntimeError(f"expected {expected}, got {result!r}")

        run(*sim, "launch", udid, BUNDLE, *(["--check-server"] if check_server else []))
        wait_for("room")
    finally:
        run(*sim, "shutdown", udid)


def package(app):
    out = ROOT/"dist"
    out.mkdir(exist_ok=True)
    path = out/f"SingRoom-{VERSION}-iOS-unsigned.ipa"
    assert (app/"Assets.car").is_file()
    assert not (app/"_CodeSignature").exists()
    assert os.access(app/"SingRoom", os.X_OK)
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as ipa:
        for source in sorted(app.rglob("*")):
            if source.is_file():
                ipa.write(source, source.relative_to(app.parents[1]))
    print(path.name, path.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulator", action="store_true")
    parser.add_argument("--check-server", action="store_true", help="模拟器额外验证预设云端的匿名 me 接口")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        bundle = compile_app(Path(folder), args.simulator)
        if args.simulator:
            smoke(bundle, args.check_server)
        else:
            package(bundle)
