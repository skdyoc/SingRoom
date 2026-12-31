"""离线签署更新清单。只在发布机上安装 cryptography，密钥不参与客户端构建。"""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "update-key.txt"
FILES = {"windows": "SingRoom-Setup-{}-x64.exe", "android": "SingRoom-{}.apk"}


def b64(data):
    return b64encode(data).decode("ascii")


def modulus(key):
    return b64(key.public_key().public_numbers().n.to_bytes(384, "big"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init", *FILES])
    parser.add_argument("--notes")
    args = parser.parse_args()
    folder = Path(os.environ["LOCALAPPDATA"]) / "SingRoomSigning"
    private, password = folder / "updates.pem", folder / "updates.secret"
    if args.action == "init":
        if any(p.exists() for p in (private, password, PUBLIC)):
            raise SystemExit("已有发布密钥或公钥，请先核实备份，不能覆盖。")
        folder.mkdir(exist_ok=True)
        key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        password.write_bytes(os.urandom(32).hex().encode("ascii"))
        private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                              serialization.BestAvailableEncryption(password.read_bytes())))
        PUBLIC.write_text(modulus(key)+"\n", encoding="ascii")
        return
    key = serialization.load_pem_private_key(private.read_bytes(), password=password.read_bytes())
    if modulus(key) != PUBLIC.read_text().strip():
        raise SystemExit("本机签名密钥和客户端公钥不匹配")
    version = (ROOT / "VERSION").read_text().strip()
    if not re.fullmatch(r"(0|[1-9][0-9]{0,2})(\.(0|[1-9][0-9]{0,2})){2}", version):
        raise SystemExit("版本号无效")
    if not args.notes or len(args.notes) > 600:
        raise SystemExit("请填写 1–600 字更新说明")
    dist = ROOT / "dist"
    file = dist / FILES[args.action].format(version)
    if not 0 < file.stat().st_size <= 128*1024*1024:
        raise SystemExit("安装包大小不符合要求")
    payload = json.dumps(dict(platform=args.action, version=version, notes=args.notes,
                              size=file.stat().st_size, sha256=sha256(file.read_bytes()).hexdigest()),
                         ensure_ascii=False, separators=(",", ":")).encode()
    signature = key.sign(payload, padding.PKCS1v15(), hashes.SHA256())
    out = dist / (args.action+".json")
    out.write_text(json.dumps(dict(payload=b64(payload), signature=b64(signature))), encoding="ascii")
    print(out.name, file.name)


if __name__ == "__main__":
    main()
