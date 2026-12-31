import asyncio
import base64
from contextlib import AsyncExitStack

from aiohttp import CookieJar
from aiohttp.test_utils import TestClient, TestServer

from server.main import create_app
from server.rooms import Problem, change, new_room, track
import pytest


def song(i):
    return dict(bv=f"BV{i:010}", p=1, title=f"测试视频 {i}")


def test_queue_capacity():
    room = new_room("聚会", "123456")

    def add(i, user="甲甲"):
        change(room, user, dict(action="add", **song(i)))

    for i in range(1001):
        add(i)
    assert room["current"]["bv"] == song(0)["bv"]
    assert len(room["queue"]) == 1000
    version = room["version"]
    for user in ("甲甲", "乙乙"):
        with pytest.raises(Problem, match="1000"):
            add(1001, user)
    assert room["version"] == version
    assert len(room["queue"]) == 1000
    change(room, "乙乙", dict(action="skip", id=room["current"]["id"]))
    add(1001, "乙乙")
    assert room["current"]["bv"] == song(1)["bv"]
    assert len(room["queue"]) == 1000 and room["queue"][-1]["by"] == "乙乙"
    change(room, "甲甲", dict(action="remove", id=room["queue"][0]["id"]))
    with pytest.raises(Problem, match="已在歌单"):
        add(1001)
    add(1002)
    assert len(room["queue"]) == 1000


def test_remote_quality():
    room = new_room("大屏", "123456")
    change(room, "甲甲", dict(action="add", **song(1)))
    current = room["current"]["id"]
    with pytest.raises(Problem):
        change(room, "手机", dict(action="quality", id=current, value=80))
    change(room, "电脑", dict(action="qualities", id=current, revision=[0, False],
                             options=[0, 16, 64, 80], selected=16))
    change(room, "手机", dict(action="quality", id=current, value=80))
    assert room["quality"] == 80 and room["selected"] == 16
    with pytest.raises(Problem):
        change(room, "手机", dict(action="quality", id=current, value=120))
    change(room, "电脑", dict(action="qualities", id=current, revision=[0, False],
                             options=[0, 16, 64, 80], selected=80))
    assert room["selected"] == 80
    change(room, "手机", dict(action="replay", id=current))
    assert not room["qualities"]
    with pytest.raises(Problem):
        change(room, "电脑", dict(action="qualities", id=current, revision=[0, False],
                                 options=[0], selected=0))


@pytest.mark.parametrize("bad", [dict(bv="bad"), dict(p=0), dict(p=True), dict(alt=song(1)), dict(title="")])
def test_invalid_track(bad):
    with pytest.raises(Problem):
        track({**song(1), **bad})


async def call(client, op, status=200, **data):
    res = await client.post("/ktv/api/"+op, headers={"X-SingRoom": "1"}, json=data)
    body = await res.json()
    assert res.status == status, body
    return body


async def connect(stack, folder):
    server = await stack.enter_async_context(TestServer(create_app(folder)))
    clients = []
    for _ in range(2):
        clients.append(await stack.enter_async_context(TestClient(server, cookie_jar=CookieJar(unsafe=True))))
    return clients


def test_same_account_on_two_devices(tmp_path):
    async def party():
        async with AsyncExitStack() as stack:
            pc, phone = await connect(stack, tmp_path)
            account = dict(name="同唱测试", password="12345678")
            await call(pc, "register", invite=(tmp_path / "invite.txt").read_text(), **account)
            code = (await call(pc, "create", name="周末"))["room"]["code"]
            await call(phone, "login", **account)
            assert (await call(phone, "me"))["rooms"][0]["code"] == code
            await call(phone, "join", code=code)
            watch = asyncio.create_task(call(pc, "watch", code=code, version=1))
            await call(phone, "change", code=code, action="add", **song(1))
            assert (await asyncio.wait_for(watch, 2))["room"]["current"]["bv"] == song(1)["bv"]
            await call(phone, "logout")
            assert (await call(pc, "me"))["name"] == account["name"]
    asyncio.run(party())


def test_party(tmp_path):
    async def party():
        async with AsyncExitStack() as stack:
            a, b = await connect(stack, tmp_path)
            invite = (tmp_path / "invite.txt").read_text()
            await call(b, "create", 401, name="匿名房间")
            await call(a, "register", 403, name="甲甲", password="12345678", invite="wrong")
            for who, name in [(a, "甲甲"), (b, "乙乙")]:
                await call(who, "register", name=name, password="12345678", invite=invite)
            assert (await a.post("/ktv/api/create", json={})).status == 403
            code = (await call(a, "create", name="周末"))["room"]["code"]
            await call(b, "change", 403, code=code, action="add", **song(1))
            await call(b, "join", code=code)
            qr = await a.get("/ktv/qr/"+code)
            assert qr.status == 200 and "<svg" in await qr.text()
            invite_qr = await call(b, "invite", code=code)
            assert b"<svg" in base64.b64decode(invite_qr["svg"])

            async def act(user, action, status=200, **data):
                body = await call(user, "change", status, code=code, action=action, **data)
                return body.get("room")

            watch = asyncio.create_task(call(b, "watch", code=code, version=1))
            r = await act(a, "add", **song(1), alt=song(42))
            assert (await asyncio.wait_for(watch, 2))["room"]["current"]["bv"] == song(1)["bv"]
            assert "owner" not in r
            await act(b, "add", 400, **song(1))
            current = r["current"]["id"]
            await asyncio.gather(act(a, "add", **song(2)), act(b, "add", **song(3)), act(a, "add", **song(4)))
            r = await act(b, "pause", id=current)
            assert not r["playing"] and len(r["queue"]) == 3
            assert (await act(b, "replay", id=current))["restart"] == 1
            assert (await act(b, "backing", id=current))["backing"]
            assert (await act(b, "volume", value=39))["volume"] == 39
            key = next(s["id"] for s in r["queue"] if s["by"] == "甲甲")
            assert (await act(b, "top", id=key))["queue"][0]["id"] == key
            await act(b, "remove", id=key)
            await act(b, "ended", 409, id=current, revision=[0, False])
            r = await act(b, "ended", id=current, revision=[1, True])
            await act(a, "ended", 409, id=current, revision=[1, True])
            assert len(r["history"]) == 1 and len(r["queue"]) == 1
            await act(b, "skip", id=r["current"]["id"])
            await call(a, "save", **song(1))
            assert not (await call(b, "favorites"))["songs"]
            await call(a, "logout")
            await call(a, "watch", 401, code=code)
        async with AsyncExitStack() as stack:
            a, b = await connect(stack, tmp_path)
            await call(a, "login", 403, name="甲甲", password="wrong-password")
            await call(a, "login", name="甲甲", password="12345678")
            assert (await call(a, "favorites"))["songs"] == [song(1)]
            assert len((await call(a, "join", code=code))["room"]["history"]) == 2
    asyncio.run(party())
