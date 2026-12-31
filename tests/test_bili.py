import asyncio

import pytest

from server.bili import lookup
from server.rooms import Problem


class FakeClient:
    cookie_jar = True

    def __init__(self, payload):
        self.payload = payload
        self.calls = []
        self.headers = {"Location": "https://www.bilibili.com/video/BV1234567890?p=2"}

    def get(self, url, **kwargs):
        assert kwargs["allow_redirects"] is False
        self.calls.append(url)
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def json(self, **kwargs):
        return self.payload


def test_search():
    client = FakeClient({"code":0, "data":{"result":[
        {"bvid":"BV1234567890", "title":"<em>白屏</em> &amp; 黑屏"}]}})
    result = asyncio.run(lookup(client, "白屏"))
    assert result[0]["title"] == "白屏 & 黑屏"
    assert client.calls == ["https://api.bilibili.com/x/web-interface/search/type"]


def test_short_link():
    client = FakeClient({"code":0, "data":{"title":"测试", "owner":{"name":"测试账号"},
                       "pages":[{"page":1,"part":"第一段"},{"page":2,"part":"第二段"}]}})
    result = asyncio.run(lookup(client, "分享 https://b23.tv/abc123"))
    assert result[0]["parts"][1]["title"] == "第二段"
    assert result[0]["p"] == 2
    assert client.calls == ["https://b23.tv/abc123", "https://api.bilibili.com/x/web-interface/view"]


def test_invalid_link():
    client = FakeClient(None)
    with pytest.raises(Problem):
        asyncio.run(lookup(client, "https://invalid.example.com"))
    assert not client.calls
