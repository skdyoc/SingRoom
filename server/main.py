"""同唱。每个实例使用单个事件循环，SQLite 操作期间不跨越 await。"""
import argparse
import asyncio
import base64
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlsplit

import qrcode
import qrcode.image.svg
from aiohttp import web

from .bili import Catalog
from .rooms import Problem, change, field, new_room, track

BASE = Path(__file__).resolve().parents[1]
VERSION = (BASE / "VERSION").read_text().strip()
COOKIE = "singroom_session"
PATH = "/ktv/"
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,salt BLOB,verifier BLOB);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,name TEXT,expires INTEGER);
CREATE TABLE IF NOT EXISTS rooms(code TEXT PRIMARY KEY,state TEXT);
CREATE TABLE IF NOT EXISTS visits(name TEXT,code TEXT,seen INTEGER,PRIMARY KEY(name,code));
CREATE TABLE IF NOT EXISTS favorites(name TEXT,bv TEXT,p INTEGER,song TEXT,PRIMARY KEY(name,bv,p));
"""


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=2, maxmem=64*1024**2)


def reply(**kwargs):
    return web.json_response(kwargs)


class Service:
    def __init__(self, folder, secure):
        self.secure = secure
        folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(folder / "singroom.db")
        self.db.executescript(SCHEMA)
        invite = folder / "invite.txt"
        if not invite.exists():
            invite.write_text(secrets.token_hex(6))
        self.invite = invite.read_text().strip()
        if len(self.invite) < 8:
            raise ValueError("邀请码至少 8 位")
        self.catalog = Catalog()
        self.events = {}
        self.attempts = {}
        self.hashers = asyncio.Semaphore(2)

    def limit(self, key, count):
        now = int(time.time() // 60)
        if len(self.attempts) > 1024:
            self.attempts = {k: v for k, v in self.attempts.items() if v[0] == now}
        start, used = self.attempts.get(key, (now, 0))
        self.attempts[key] = now, (used+1 if now == start else 1)
        if self.attempts[key][1] > count:
            raise Problem("操作频繁，请稍后再试", 429)

    def who(self, request):
        key = digest(request.cookies.get(COOKIE, ""))
        row = self.db.execute("SELECT name FROM sessions WHERE token=? AND expires>?",
                              (key, time.time())).fetchone()
        return row[0] if row else None

    async def auth(self, request, data, register):
        source = request.remote
        if self.secure and source == "127.0.0.1":
            source = request.headers.get("X-Real-IP", source)
        self.limit(("auth", source), 45)
        name = field(data, "name", 20)
        password = data.get("password")
        if not re.fullmatch(r"[\w-]{2,20}", name) or not isinstance(password, str) or not 8 <= len(password) <= 128:
            raise Problem("账号为 2–20 位中文、字母、数字、下划线或短横线，密码至少 8 位")
        if register and not hmac.compare_digest(str(data.get("invite")).strip().encode(), self.invite.encode()):
            raise Problem("注册邀请码错误", 403)
        row = self.db.execute("SELECT salt,verifier FROM users WHERE name=?", (name,)).fetchone()
        salt = row[0] if row else secrets.token_bytes(16)
        async with self.hashers:
            verifier = await asyncio.to_thread(derive, password, salt)
        token = secrets.token_urlsafe(32)
        lifetime = 30 * 86400
        with self.db:
            if register:
                try:
                    self.db.execute("INSERT INTO users VALUES(?,?,?)", (name, salt, verifier))
                except sqlite3.IntegrityError:
                    raise Problem("账号已被使用", 409) from None
            elif not row or not hmac.compare_digest(row[1], verifier):
                raise Problem("账号或密码错误", 403)
            self.db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
            self.db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), name, int(time.time())+lifetime))
        res = reply(name=name)
        res.set_cookie(COOKIE, token, path=PATH, httponly=True, secure=self.secure,
                       samesite="Strict", max_age=lifetime)
        return res

    def load(self, code):
        row = self.db.execute("SELECT state FROM rooms WHERE code=?", (code,)).fetchone()
        if not row:
            raise Problem("未找到这个房间，请检查房间号", 404)
        return json.loads(row[0])

    def visit(self, user, room):
        self.db.execute("INSERT OR REPLACE INTO visits VALUES(?,?,?)", (user, room["code"], time.time_ns()))

    def lobby(self, user):
        visits = self.db.execute("""SELECT code,json_extract(state,'$.name') FROM visits JOIN rooms USING(code)
                                  WHERE name=? ORDER BY seen DESC LIMIT 8""", (user,))
        return reply(name=user, rooms=[dict(code=row[0], name=row[1]) for row in visits])

    async def api(self, request):
        if request.headers.get("X-SingRoom") != "1" or request.content_type != "application/json":
            raise Problem("请求格式错误", 403)
        origin = request.headers.get("Origin")
        if origin and urlsplit(origin).netloc != request.host:
            raise Problem("来源不匹配", 403)
        data = await request.json()
        if not isinstance(data, dict):
            raise Problem("无效请求")
        op = request.match_info["op"]
        if op in ("register", "login"):
            return await self.auth(request, data, op == "register")
        user = self.who(request)
        if op == "me":
            return self.lobby(user) if user else reply(name=None)
        if not user:
            raise Problem("请先登录", 401)
        if op == "logout":
            with self.db:
                self.db.execute("DELETE FROM sessions WHERE token=?", (digest(request.cookies[COOKIE]),))
            res = reply(ok=True)
            res.del_cookie(COOKIE, path=PATH)
            return res
        if op == "search":
            self.limit(("search", user), 30)
            return reply(songs=await self.catalog.search(field(data, "query", 500)))
        if op in ("favorites", "save", "unsave"):
            with self.db:
                if op != "favorites":
                    s = track(data)
                    key = (user, s["bv"], s["p"])
                    if op == "save":
                        self.db.execute("INSERT OR REPLACE INTO favorites VALUES(?,?,?,?)", (*key, json.dumps(s)))
                    else:
                        self.db.execute("DELETE FROM favorites WHERE name=? AND bv=? AND p=?", key)
                rows = self.db.execute("SELECT song FROM favorites WHERE name=? ORDER BY rowid DESC", (user,))
                return reply(songs=[json.loads(row[0]) for row in rows])
        if op == "create":
            self.limit(("create", user), 8)
            with self.db:
                code = str(secrets.randbelow(900000)+100000)
                while self.db.execute("SELECT 1 FROM rooms WHERE code=?", (code,)).fetchone():
                    code = str(secrets.randbelow(900000)+100000)
                room = new_room(field(data, "name", 28), code)
                self.db.execute("INSERT INTO rooms VALUES(?,?)", (code, json.dumps(room)))
                self.visit(user, room)
            return reply(room=room)
        code = field(data, "code", 6)
        if op == "join":
            self.limit(("join", user), 30)
            with self.db:
                room = self.load(code)
                self.visit(user, room)
            return reply(room=room)
        if not self.db.execute("SELECT 1 FROM visits WHERE name=? AND code=?", (user, code)).fetchone():
            raise Problem("请先加入房间", 403)
        if op == "invite":
            self.limit(("invite", user), 30)
            img = qrcode.make("singroom://join/"+code, image_factory=qrcode.image.svg.SvgPathImage, border=3)
            return reply(svg=base64.b64encode(img.to_string()).decode("ascii"))
        if op == "watch":
            room = self.load(code)
            if data.get("version") == room["version"]:
                event = self.events.setdefault(code, asyncio.Event())
                try:
                    await asyncio.wait_for(event.wait(), 20)
                except asyncio.TimeoutError:
                    return reply(room=None)
                room = self.load(code)
            return reply(room=room)
        if op == "change":
            self.limit(("change", user), 150)
            with self.db:
                room = self.load(code)
                change(room, user, data)
                self.db.execute("UPDATE rooms SET state=? WHERE code=?", (json.dumps(room), code))
            if code in self.events:
                self.events.pop(code).set()
            return reply(room=room)
        raise Problem("未知操作", 404)

    async def qr(self, request):
        code = request.match_info["code"]
        if not self.who(request) or not re.fullmatch("[0-9]{6}", code):
            raise Problem("请登录并加入房间", 403)
        link = f"{'https' if self.secure else request.scheme}://{request.host}{PATH}?room={code}"
        img = qrcode.make(link, image_factory=qrcode.image.svg.SvgPathImage, border=3)
        return web.Response(body=img.to_string(), content_type="image/svg+xml")


@web.middleware
async def protect(request, handler):
    try:
        response = await handler(request)
    except Problem as e:
        response = web.json_response({"error": str(e)}, status=e.status)
    except (ValueError, UnicodeError, RecursionError):
        response = web.json_response({"error": "无效请求"}, status=400)
    response.headers.update({
        "Content-Security-Policy": "default-src 'self'; frame-src https://player.bilibili.com; "
                                   "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store"
    })
    return response


def create_app(folder, secure=False):
    service = Service(folder, secure)
    app = web.Application(middlewares=[protect], client_max_size=8192)
    app.cleanup_ctx.append(service.catalog.start)

    async def close(_):
        service.db.close()

    async def static(request):
        return web.FileResponse(BASE / "web" / request.match_info.get("file", "index.html"))

    async def health(request):
        service.db.execute("SELECT 1").fetchone()
        return reply(ok=True, version=VERSION)

    app.on_cleanup.append(close)
    app.router.add_get(PATH, static)
    app.router.add_get(PATH+r"{file:app\.js|cloud\.js|update\.js|style\.css|icon\.png|icon\.svg}", static)
    app.router.add_get(PATH+"healthz", health)
    app.router.add_get(PATH+"qr/{code}", service.qr)
    app.router.add_post(PATH+"api/{op}", service.api)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="同唱 SingRoom")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8786, type=int)
    parser.add_argument("--data", default=Path("data"), type=Path)
    parser.add_argument("--secure", action="store_true", help="仅在 HTTPS 反向代理后启用")
    config = parser.parse_args()
    app = create_app(config.data, config.secure)
    print(f"SingRoom {VERSION} | http://{config.host}:{config.port}{PATH}", flush=True)
    print(f"邀请码文件 / Invite: {(config.data/'invite.txt').resolve()}", flush=True)
    web.run_app(app, host=config.host, port=config.port, access_log=None, shutdown_timeout=2)
