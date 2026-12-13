#!/usr/bin/env python3
"""The smallest server the App and the widgets can talk to. Standard library only.

    python3 server/demo_server.py            # listens on 0.0.0.0:8787

    GET  /status?wait=20      the App's long poll; answers at once on change, else after `wait` seconds
    GET  /widget              what the home and lock-screen widgets read (the island, below)
    POST /island  {"state":"happy","line":"今天挺好。"}      the panda's state and the line
    POST /island  {"scene":"night"}  / {"scene":null}        pin the sky and floor / back to automatic
    POST /island  {"fx":"snow"} / {"fx":null}                pin the floating bits / back to automatic
    POST /island  {"raining":true}                           rain falls instead (fx_for)
    POST /island  {"hide":true}                              end the Live Activity
    GET  /anim    POST /anim {"fx_lock":true,"offsets":{"lock_panda":{"dy":-3}}}
                              the animation switches and nudges (merged, cleaned, clamped)
    POST /say     {"text":"吃饭了吗","title":"demo"}          a message → local notification on the phone

    curl -X POST localhost:8787/island -d '{"state":"happy","line":"今天挺好。"}'

The island the phone gets:
    {"state", "line", "hide", "season", "scene", "fx", "hearts", "anim"}
season and scene are worked out from the date and time unless you pin a scene; fx follows the scene
(or the rain); hearts follow the state. Birthday and anniversary are two dates you can set below (or
in ISLAND_BIRTHDAY / ISLAND_ANNIVERSARY as MM-DD); left empty, they never happen.
"""
from __future__ import annotations

import json
import math
import os
import threading
import time
import uuid
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

MAX_WAIT = 25
KEEP = 50

# ---- your two dates (MM-DD); empty = never -------------------------------------------------------

BIRTHDAY = os.environ.get("ISLAND_BIRTHDAY", "")
ANNIVERSARY = os.environ.get("ISLAND_ANNIVERSARY", "")
# If set, GET /widget wants this in an X-Island-Token header (put the same in IslandWidgetHeaders).
WIDGET_TOKEN = os.environ.get("ISLAND_WIDGET_TOKEN", "")

# ---- the panda's states and a plain line for each --------------------------------------------------

STATES = ("calm", "happy", "upset", "missing", "worried", "naughty", "night", "morning", "rain", "cozy",
          "missed_call", "garden", "birthday", "anniversary", "spring_festival", "christmas")
LINES = {
    "calm": "在呢。", "happy": "今天挺好。", "upset": "有点闷。", "missing": "有点想念。",
    "worried": "有点担心。", "naughty": "嘿嘿。", "night": "晚安。", "morning": "早。",
    "rain": "下雨了，带伞。", "cozy": "天冷，想窝着。", "missed_call": "刚才没接到。", "garden": "在忙别的。",
    "birthday": "生日快乐。", "anniversary": "今天是个日子。", "spring_festival": "新年好。", "christmas": "圣诞快乐。",
}

# ---- the sky, the floor and what floats ---------------------------------------------------------------

SEASONS = ("spring", "summer", "autumn", "winter")
SCENES = SEASONS + ("night", "christmas", "spring_festival", "snow")
FX = ("rain", "snow", "petals", "seeds", "leaves", "stars", "fireworks")
SCENE_FX = {"snow": "snow", "christmas": "snow", "spring": "petals", "summer": "seeds", "autumn": "leaves",
            "night": "stars", "spring_festival": "fireworks"}
HEART_STATES = ("missing", "anniversary")
# The lunar new year by Gregorian year; the Spring Festival scene runs from the day before for eight
# days. Years not in the table simply have no Spring Festival scene; add the ones you need.
LUNAR_NEW_YEAR = {2026: date(2026, 2, 17), 2027: date(2027, 2, 6), 2028: date(2028, 1, 26),
                  2029: date(2029, 2, 13), 2030: date(2030, 2, 3)}


def season_of(day: date) -> str:
    """Northern hemisphere: December to February winter, March to May spring, June to August summer."""
    return ("winter" if day.month in (12, 1, 2) else "spring" if day.month <= 5
            else "summer" if day.month <= 8 else "autumn")


def scene_for(now: datetime, season: str, state: str) -> str:
    """The first that holds: Christmas (Dec 24 and 25), the Spring Festival, night (18:30 to 06:00),
    snow (winter and a happy panda), else the season."""
    day = now.date()
    if (day.month, day.day) in ((12, 24), (12, 25)):
        return "christmas"
    new_year = LUNAR_NEW_YEAR.get(day.year)
    if new_year is not None and -1 <= (day - new_year).days <= 6:
        return "spring_festival"
    if (now.hour, now.minute) >= (18, 30) or now.hour < 6:
        return "night"
    if season == "winter" and state == "happy":
        return "snow"
    return season


def fx_for(scene: str, raining: bool) -> str:
    """Rain when it rains; else the scene's own (snow, petals, seeds, leaves, stars, fireworks); else none."""
    if raining is True:
        return "rain"
    return SCENE_FX.get(scene, "none")


def day_state(day: date, birthday: str = "", anniversary: str = ""):
    """birthday / anniversary on those dates (MM-DD), when they are set; else None."""
    today = f"{day.month:02d}-{day.day:02d}"
    if birthday and today == birthday.strip():
        return "birthday"
    if anniversary and today == anniversary.strip():
        return "anniversary"
    return None


# ---- the animation switches -------------------------------------------------------------------------

# The lock card's and the open island's floating bits start off: they cost the most inside a Live
# Activity. Turn them on once the rest works on your phone.
ANIM_DEFAULT = {"panda": True, "fx_widget": True, "fx_lock": False, "fx_island": False, "hearts": True}
ANIM_FACES = ("widget_panda", "widget_fx", "lock_panda", "lock_fx", "island_panda", "island_fx",
              "compact_panda", "hearts")
ANIM_LIMITS = {"dx": (-60.0, 60.0), "dy": (-60.0, 60.0), "scale": (0.5, 2.0)}


def anim_from(data) -> dict:
    """A clean anim object: unknown keys and faces dropped, numbers clamped, missing switches default."""
    out = dict(ANIM_DEFAULT)
    out["offsets"] = {}
    if not isinstance(data, dict):
        return out
    for key in ANIM_DEFAULT:
        if isinstance(data.get(key), bool):
            out[key] = data[key]
    offsets = data.get("offsets")
    for face, nudge in (offsets.items() if isinstance(offsets, dict) else ()):
        if face not in ANIM_FACES or not isinstance(nudge, dict):
            continue
        clean = {}
        for name, (low, high) in ANIM_LIMITS.items():
            value = nudge.get(name)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                clean[name] = min(high, max(low, float(value)))
        if clean:
            out["offsets"][face] = clean
    return out


def merged_anim(current: dict, change) -> dict:
    """POST /anim: the change on top of the current one (offsets merged face by face), then cleaned."""
    if not isinstance(change, dict):
        return anim_from(current)
    merged = {**current, **{key: value for key, value in change.items() if key != "offsets"}}
    offsets = dict(current.get("offsets") or {})
    if isinstance(change.get("offsets"), dict):
        for face, nudge in change["offsets"].items():
            offsets[face] = {**offsets.get(face, {}), **nudge} if isinstance(nudge, dict) else nudge
    merged["offsets"] = offsets
    return anim_from(merged)


# ---- what the server keeps ----------------------------------------------------------------------------

LOCK = threading.Condition()
STATE = {
    "island": {"state": "calm", "line": LINES["calm"], "hide": False},
    "scene": None,       # a pinned scene, or None for automatic
    "fx": None,          # pinned floating bits, or None for automatic
    "raining": False,
    "anim": anim_from({}),
    "messages": [],
    "version": 0,
}


def bump():
    STATE["version"] += 1
    LOCK.notify_all()


def island_now(now: datetime | None = None) -> dict:
    """The island as the phone and the widgets get it."""
    now = now or datetime.now()
    island = dict(STATE["island"])
    special = day_state(now.date(), BIRTHDAY, ANNIVERSARY)
    if special and island["state"] == "calm":
        island["state"], island["line"] = special, LINES[special]
    season = season_of(now.date())
    scene = STATE["scene"] or scene_for(now, season, island["state"])
    island.update(season=season, scene=scene,
                  fx=STATE["fx"] or fx_for(scene, STATE["raining"]),
                  hearts=island["state"] in HEART_STATES,
                  anim=STATE["anim"])
    return island


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            parsed = json.loads(raw or b"{}")
        except ValueError:
            return None
        return parsed if isinstance(parsed, dict) else None

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/widget":
            if WIDGET_TOKEN and self.headers.get("X-Island-Token", "") != WIDGET_TOKEN:
                return self._json(403, {"error": "token"})
            with LOCK:
                island = island_now()
            return self._json(200, island)
        if url.path == "/anim":
            with LOCK:
                anim = dict(STATE["anim"])
            return self._json(200, anim)
        if url.path != "/status":
            return self._json(404, {"error": "not found"})
        wait = min(MAX_WAIT, max(0, int((parse_qs(url.query).get("wait") or ["0"])[0] or 0)))
        presence = self.headers.get("X-Presence", "?")
        standby = self.headers.get("X-Standby", "?")
        with LOCK:
            seen = STATE["version"]
            deadline = time.monotonic() + wait
            while STATE["version"] == seen and time.monotonic() < deadline:
                LOCK.wait(deadline - time.monotonic())
            body = {"island": island_now(), "messages": list(STATE["messages"])}
        print(f"poll from {presence} standby={standby} → {body['island']['state']} / {body['island']['scene']}"
              f" {len(body['messages'])} msgs", flush=True)
        self._json(200, body)

    def do_POST(self):
        body = self._body()
        if body is None:
            return self._json(400, {"error": "body must be a JSON object"})
        with LOCK:
            if self.path == "/island":
                island = STATE["island"]
                state = body.get("state")
                if isinstance(state, str) and state in STATES:
                    island["state"] = state
                    if not body.get("line"):
                        island["line"] = LINES[state]
                if isinstance(body.get("line"), str) and body["line"]:
                    island["line"] = body["line"][:30]
                if "hide" in body:
                    island["hide"] = bool(body["hide"])
                if "scene" in body:
                    STATE["scene"] = body["scene"] if body["scene"] in SCENES else None
                if "fx" in body:
                    STATE["fx"] = body["fx"] if body["fx"] in FX + ("none",) else None
                if "raining" in body:
                    STATE["raining"] = body["raining"] is True
                bump()
                answer = island_now()
            elif self.path == "/anim":
                STATE["anim"] = merged_anim(STATE["anim"], body)
                bump()
                answer = dict(STATE["anim"])
            elif self.path == "/say":
                text = body.get("text")
                if not isinstance(text, str) or not text.strip():
                    return self._json(400, {"error": "text required"})
                answer = {"id": uuid.uuid4().hex[:12], "text": text.strip()[:200]}
                if isinstance(body.get("title"), str) and body["title"]:
                    answer["title"] = body["title"][:24]
                STATE["messages"].append(answer)
                del STATE["messages"][:-KEEP]
                bump()
            else:
                answer = None
        if answer is None:
            return self._json(404, {"error": "not found"})
        self._json(200, answer)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8787), Handler)
    print("demo server on http://0.0.0.0:8787  (Ctrl-C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
