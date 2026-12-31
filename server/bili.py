"""只读取公开的视频元数据。播放器和音视频数据均不经过本服务。"""
import asyncio
import html
import re
import time
from urllib.parse import parse_qs, urlparse

import aiohttp

from .rooms import Problem

ROOT = "https://www.bilibili.com/"
API = "https://api.bilibili.com/x/web-interface/"
BV = re.compile(r"BV[a-zA-Z0-9]{10}(?![a-zA-Z0-9])")
SHORT = re.compile(r"https?://b23\.tv/([a-zA-Z0-9_-]{2,50})")
ERROR = "B 站暂未返回结果。可在 B 站搜索后粘贴 BV 号或完整链接。"


def clean(title):
    return html.unescape(re.sub(r"<[^>]*>", "", title)).strip()[:150]


async def lookup(client, query):
    short = SHORT.search(query)
    if short:
        async with client.get("https://b23.tv/"+short[1], allow_redirects=False) as r:
            query = r.headers.get("Location", "")
        if not BV.search(query):
            raise Problem("短链接无法解析，请粘贴 B 站完整视频链接")
    match = BV.search(query)
    if match:
        path, params = "view", {"bvid": match[0]}
    else:
        if not query or len(query) > 70 or "://" in query:
            raise Problem("请填写歌名或 B 站视频链接")
        path, params = "search/type", {"search_type": "video", "keyword": query}
        if not client.cookie_jar:
            async with client.get(ROOT, allow_redirects=False) as r:
                await r.read()
    async with client.get(API+path, params=params, allow_redirects=False) as r:
        result = await r.json(content_type=None)
    if result["code"] != 0:
        raise Problem(ERROR, 502)
    data = result["data"]
    if match:
        page = parse_qs(urlparse(query).query).get("p", ["1"])[0]
        parts = [dict(p=x["page"], title=clean(x["part"])) for x in data["pages"]]
        return [dict(bv=match[0], title=clean(data["title"]), by=data["owner"]["name"],
                     parts=parts, p=int(page) if page.isdigit() and 0 < int(page) <= len(parts) else 1)]
    return [dict(bv=x["bvid"], title=clean(x["title"]), by=x.get("author", ""),
                 duration=x.get("duration", ""), p=1)
            for x in (data.get("result") or [])[:20] if BV.fullmatch(x.get("bvid", ""))]


class Catalog:
    def __init__(self):
        self.cache = {}
        self.slots = asyncio.Semaphore(3)

    async def start(self, app):
        async with aiohttp.ClientSession(headers={"Referer": ROOT, "User-Agent": "SingRoom/0.1"},
                                         timeout=aiohttp.ClientTimeout(total=6)) as self.client:
            yield

    async def search(self, query):
        async with self.slots:
            when, result = self.cache.get(query, (0, None))
            if time.monotonic() - when < 300 and result is not None:
                return result
            try:
                result = await lookup(self.client, query)
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError, KeyError, AttributeError):
                raise Problem(ERROR, 502) from None
            if len(self.cache) >= 128:
                self.cache.pop(next(iter(self.cache)))
            self.cache[query] = (time.monotonic(), result)
            return result
