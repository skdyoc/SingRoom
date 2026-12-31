"""房间状态变更在单个 SQLite 事务中执行。"""
import re
import secrets
import time

QUEUE_LIMIT = 1000
QUALITIES = {0, 6, 16, 32, 64, 74, 80, 112, 116, 120, 125, 126, 127}


class Problem(Exception):
    def __init__(self, message, status=400):
        self.status = status
        super().__init__(message)


def field(data, key, limit=80):
    value = data.get(key)
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
        raise Problem(f"请填写有效内容（1 至 {limit} 字）")
    return value.strip()


def number(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Problem("数值超出范围")
    return value


def video(data):
    if not isinstance(data, dict) or not re.fullmatch(r"BV[a-zA-Z0-9]{10}", str(data.get("bv"))):
        raise Problem("请提供有效的 BV 号")
    return dict(bv=data["bv"], p=number(data.get("p", 1), 1, 9999))


def track(data):
    song = dict(**video(data), title=field(data, "title", 150))
    if data.get("alt"):
        song["alt"] = video(data["alt"])
        if song["alt"] == video(data):
            raise Problem("原唱与伴奏请选择不同的视频或分 P")
    return song


def new_room(name, code):
    return dict(code=code, name=name, current=None, queue=[], history=[],
                version=1, volume=75, playing=False, backing=False, restart=0, seek=0)


def advance(room):
    if room["current"]:
        room["history"] = [room["current"], *room["history"][:49]]
    room["current"] = room["queue"].pop(0) if room["queue"] else None
    room.update(playing=bool(room["current"]), backing=False, restart=0, seek=0)
    reset_quality(room)


def reset_quality(room):
    room.update(qualities=[], locked=[], selected=None, quality=None, qualityRequest=0)


def report_quality(room, data):
    if data.get("revision") != [room["restart"], room["backing"]]:
        raise Problem("播放版本已变化", 409)
    options, locked, selected = data.get("options"), data.get("locked", []), data.get("selected")
    if not all(isinstance(values, list) and len(values) <= len(QUALITIES) and
               all(type(q) is int and q in QUALITIES for q in values) for values in (options, locked)):
        raise Problem("无效的画质列表")
    if not set(locked) <= set(options) or (selected is not None and
                                          (type(selected) is not int or selected not in options)):
        raise Problem("无效的画质状态")
    room.update(qualities=list(dict.fromkeys(options)), locked=list(dict.fromkeys(locked)), selected=selected)
    if data.get("ack") == room.get("qualityRequest"):
        room["quality"] = None


def change(room, user, data):
    action = data.get("action")
    current = room["current"]
    queue = room["queue"]
    if action == "add":
        song = track(data)
        if len(queue) >= QUEUE_LIMIT:
            raise Problem(f"待唱已满（{QUEUE_LIMIT} 首），请先切歌或移除待唱歌曲")
        if any(s["bv"] == song["bv"] and s["p"] == song["p"] for s in queue + ([current] if current else [])):
            raise Problem("这首歌已在歌单里")
        queue.append(dict(**song, by=user, id=secrets.token_hex(8), at=int(time.time())))
        if not current:
            advance(room)
    elif action in ("remove", "top", "up", "down"):
        i = next((i for i, s in enumerate(queue) if s["id"] == data.get("id")), None)
        if i is None:
            raise Problem("待唱列表已变化", 409)
        song = queue.pop(i)
        if action != "remove":
            queue.insert({"top": 0, "up": max(0, i-1), "down": i+1}[action], song)
    elif action == "volume":
        room["volume"] = number(data.get("value"), 0, 100)
    else:
        if not current or data.get("id") != current["id"]:
            raise Problem("正在播放的歌曲已变化", 409)
        if action in ("skip", "ended"):
            if action == "ended" and data.get("revision") != [room["restart"], room["backing"]]:
                raise Problem("播放版本已变化", 409)
            advance(room)
        elif action in ("pause", "play"):
            room["playing"] = action == "play"
        elif action == "replay":
            room.update(restart=room["restart"]+1, playing=True, seek=0)
            reset_quality(room)
        elif action in ("forward", "rewind"):
            room["seek"] = room.get("seek", 0) + (10 if action == "forward" else -10)
        elif action == "backing" and current.get("alt"):
            room.update(backing=not room["backing"], playing=True, seek=0)
            reset_quality(room)
        elif action == "qualities":
            report_quality(room, data)
        elif action == "quality":
            value = data.get("value")
            if type(value) is not int or value not in room.get("qualities", []):
                raise Problem("请先在电脑打开高清大屏，等待画质列表同步")
            if value in room.get("locked", []):
                raise Problem("请先在电脑端登录 B 站并确认观看权限")
            room.update(quality=value, qualityRequest=room.get("qualityRequest", 0)+1)
        else:
            raise Problem("此操作不可用")
    room["version"] += 1
