"""Windows 上构建本机安装包和签名 APK；不更改全局开发环境。"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import secrets
import shutil
import subprocess
from urllib.request import urlretrieve
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
WORK = ROOT / ".build"
VERSION = (ROOT / "VERSION").read_text().strip()
SDK_VERSION = "1.0.3650.58"
SDK_HASH = "911a472128c82ac8baa0c486c23342cc9dd6e7dc50d754e676726642ca065c60"
ASSETS = ("index.html", "style.css", "icon.png", "app.js", "cloud.js", "update.js")
CONFIG = json.loads((ROOT / "cloud.json").read_text())
ENDPOINT = CONFIG["endpoint"]
PIN = CONFIG["certificate_sha256"].upper()
UPDATE_KEY = (ROOT / "update-key.txt").read_text().strip()
if not re.fullmatch(r"[A-Za-z0-9+/]{512}", UPDATE_KEY):
    raise ValueError("更新公钥无效")
if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(:[0-9]+)?/ktv/api/", ENDPOINT) or not re.fullmatch("[A-F0-9]{64}", PIN):
    raise ValueError("请检查 cloud.json 的地址及证书指纹")


def run(*args):
    subprocess.run([str(arg) for arg in args], check=True, cwd=ROOT)


def windows(iscc):
    sdk = WORK / "wv"
    package = WORK / "webview.zip"
    if not package.exists():
        urlretrieve(f"https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{SDK_VERSION}/"
                    f"microsoft.web.webview2.{SDK_VERSION}.nupkg", package)
    if hashlib.sha256(package.read_bytes()).hexdigest() != SDK_HASH:
        raise ValueError("WebView2 包完整性校验失败")
    if not sdk.is_dir():
        with ZipFile(package) as z:
            z.extractall(sdk)
    stage = WORK / ("desktop-"+VERSION)
    stage.mkdir(exist_ok=True)
    (stage/"web").mkdir(exist_ok=True)
    for name in ASSETS:
        shutil.copyfile(ROOT/"web"/name, stage/"web"/name)
    for path in [sdk/"lib/net462/Microsoft.Web.WebView2.Core.dll",
                 sdk/"lib/net462/Microsoft.Web.WebView2.WinForms.dll",
                 sdk/"runtimes/win-x64/native/WebView2Loader.dll", sdk/"LICENSE.txt",
                 sdk/"NOTICE.txt", ROOT/"windows/Player.js", ROOT/"windows/Stage.js"]:
        shutil.copyfile(path, stage/path.name)
    (WORK/"version.cs").write_text(f'[assembly:System.Reflection.AssemblyVersion("{VERSION}.0")]')
    (WORK/"CloudConfig.cs").write_text(
        f'static class CloudConfig {{ public const string Endpoint="{ENDPOINT}", Pin="{PIN}", '
        f'Version="{VERSION}", UpdateKey="{UPDATE_KEY}"; }}')
    run(Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe",
        "/nologo", "/target:winexe", "/platform:x64", "/codepage:65001", "/optimize+",
        "/reference:System.Windows.Forms.dll", "/reference:System.Drawing.dll", "/reference:System.Web.Extensions.dll",
        "/win32icon:windows/SingRoom.ico",
        *[f"/reference:{p}" for p in stage.glob("Microsoft.*.dll")],
        f"/out:{stage/'SingRoom.exe'}", ROOT/"windows/Program.cs", ROOT/"windows/Cloud.cs", ROOT/"windows/Stage.cs",
        ROOT/"windows/Updates.cs", WORK/"version.cs", WORK/"CloudConfig.cs")
    run(iscc, "/Qp", f"/DVersion={VERSION}", ROOT/"windows/setup.iss")


def android(jdk, tools, platform):
    java = jdk / "bin/java.exe"
    build = WORK / "mobile"
    zxing = build/"core-3.5.3.jar"
    classes, dex = build/("classes-"+VERSION), build/"dex"
    classes.mkdir(exist_ok=True, parents=True)
    dex.mkdir(exist_ok=True)
    if not zxing.exists():
        urlretrieve("https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.3/core-3.5.3.jar", zxing)
    if hashlib.sha256(zxing.read_bytes()).hexdigest() != "8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82":
        raise ValueError("ZXing 包完整性校验失败")
    (build/"CloudConfig.java").write_text(
        'package io.github.skdyoc.singroom; final class CloudConfig { '
        f'static final String ENDPOINT="{ENDPOINT}", PIN="{PIN}", '
        f'VERSION="{VERSION}", UPDATE_KEY="{UPDATE_KEY}"; }}')
    run(jdk/"bin/javac.exe", "--release", "8", "-encoding", "UTF-8",
        "-classpath", os.pathsep.join(map(str, (platform,zxing))), "-d", classes, "android/MainActivity.java",
        "android/RoomScanner.java", "android/RoomCode.java",
        "android/Cloud.java", "android/Updates.java", "android/UpdateProvider.java", build/"CloudConfig.java")
    run(java, "-cp", tools/"lib/d8.jar", "com.android.tools.r8.D8", "--release",
        "--lib", platform, "--min-api", 26, "--output", dex, zxing, *classes.rglob("*.class"))
    major, minor, patch = map(int, VERSION.split("."))
    code = major * 1000000 + minor * 1000 + patch
    apk = build/"unsigned.apk"
    # aapt、zipalign 在 Windows 上对非 ASCII 绝对路径的支持有限。
    platform_arg = platform.relative_to(ROOT) if platform.is_relative_to(ROOT) else platform
    run(tools/"aapt.exe", "package", "-f", "-M", "android/AndroidManifest.xml",
        "-S", "android/res", "-I", platform_arg, "--version-code", code, "--version-name", VERSION,
        "-F", apk.relative_to(ROOT))
    with ZipFile(apk, "a") as z:
        z.write(dex/"classes.dex", "classes.dex")
        z.write(ROOT/"android/Apache-2.0.txt", "assets/licenses/ZXing-Apache-2.0.txt")
        for name in ASSETS:
            z.write(ROOT/"web"/name, "assets/"+name)
    aligned = build/"aligned.apk"
    run(tools/"zipalign.exe", "-f", "4", apk.relative_to(ROOT), aligned.relative_to(ROOT))
    folder = Path(os.environ["LOCALAPPDATA"])/"SingRoomSigning"
    folder.mkdir(exist_ok=True)
    key, password = folder/"release.p12", folder/"store.secret"
    if not key.exists():
        if password.exists():
            raise RuntimeError("缺少签名密钥，请从备份恢复")
        password.write_text(secrets.token_urlsafe(32), encoding="ascii")
        run(jdk/"bin/keytool.exe", "-genkeypair", "-keystore", key, "-storetype", "PKCS12",
            "-storepass:file", password, "-alias", "singroom", "-keyalg", "RSA", "-keysize", 3072,
            "-validity", 10000, "-dname", "CN=SingRoom")
    out = OUT/f"SingRoom-{VERSION}.apk"
    signer = [java, "-jar", tools/"lib/apksigner.jar"]
    run(*signer, "sign", "--ks", key, "--ks-pass", f"file:{password}",
        "--v4-signing-enabled", "false", "--out", out, aligned)
    run(*signer, "verify", "--verbose", "--print-certs", out)


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("target", choices=["windows", "android", "all"])
    options.add_argument("--jdk", type=Path, default=Path(os.getenv("JAVA_HOME",".")))
    options.add_argument("--tools", type=Path, default=WORK/"sdk/android-15")
    options.add_argument("--platform", type=Path, default=WORK/"sdk/android-35/android.jar")
    options.add_argument("--iscc", type=Path, default=Path(os.environ["LOCALAPPDATA"])/"Programs/Inno Setup 6/ISCC.exe")
    args = options.parse_args()
    WORK.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if args.target in ("windows", "all"):
        windows(args.iscc)
    if args.target in ("android", "all"):
        android(args.jdk, args.tools, args.platform)
    assets = [OUT/f"SingRoom-{VERSION}.apk", OUT/f"SingRoom-Setup-{VERSION}-x64.exe"]
    if all(p.exists() for p in assets):
        (OUT/"SHA256SUMS.txt").write_text("".join(
            f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in assets), encoding="ascii")
