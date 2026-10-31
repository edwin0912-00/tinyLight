"""Core checks without hardware: easing, sunset math, alarm rules, and the bridge on the dummy driver.
Run: python3 -m pytest tests  (or python3 tests/test_core.py)"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date

HOME = tempfile.mkdtemp()
os.environ["TINYLIGHT_HOME"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tinylight import alarm, schedule  # noqa: E402


def test_bezier_ends_and_linear():
    assert schedule.bezier(0, 0.5, 0.5) < 0.01
    assert schedule.bezier(1, 0.5, 0.5) > 0.99
    assert abs(schedule.bezier(0.25, 0, 1) - 0.25) < 0.01      # 0/0 influence = linear


def test_sunset_london():
    # London: about 21:21 on 21 June (BST) and 15:53 on 21 December (GMT), local clock
    os.environ["TZ"] = "Europe/London"
    time.tzset()
    assert abs(schedule.sun_minutes(date(2026, 6, 21), 51.507, -0.128) - (21 * 60 + 21)) <= 3
    assert abs(schedule.sun_minutes(date(2026, 12, 21), 51.507, -0.128) - (15 * 60 + 53)) <= 3


def test_alarm_morning_only():
    d = {"alarms": [{"id": "a", "time": "12:30", "mode": "gentle", "days": [0]}], "modes": alarm.MODES}
    try:
        alarm.validate(d)
        assert False, "afternoon alarm accepted"
    except ValueError:
        pass


def test_alarm_dawn_starts_amber():
    v = alarm.light_at(alarm.MODES["gentle"], -30)
    assert "hue" in v and v["level"] <= 2


def test_local_name_free_taken_saved():
    from tinylight import localname, paths
    cfg = paths.config()
    cfg.pop("local_name", None)
    paths.save_config(cfg)
    assert localname.choose("key", "10.0.0.5", taken=lambda h: ["10.0.0.5"]) == "tinylight"  # our own echo
    paths.save_config(cfg)  # forget the saved name
    name = localname.choose("key", "10.0.0.5", taken=lambda h: ["10.0.0.9"])
    assert name.startswith("tinylight-") and len(name) == 14
    assert localname.choose("key", "10.0.0.5", taken=lambda h: []) == name   # saved: the link never changes


def test_bridge_with_dummy_driver():
    with open(os.path.join(HOME, "config.json"), "w") as f:
        json.dump({"driver": "dummy"}, f)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    env = {**os.environ, "TINYLIGHT_HOST": "0.0.0.0", "TINYLIGHT_PORT": str(port), "TINYLIGHT_LOCALNAME": "0"}
    p = subprocess.Popen([sys.executable, "-m", "tinylight.server"], env=env,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        url = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                urllib.request.urlopen(url + "/time", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        st = json.load(urllib.request.urlopen(url + "/set?brightness=40&cct=3000"))
        assert st["brightness"] == 40 and st["mode"] == "cct"
        st = json.load(urllib.request.urlopen(url + "/set?hue=200&sat=90"))
        assert st["mode"] == "hsi"
        tools = json.load(urllib.request.urlopen(urllib.request.Request(
            url + "/mcp", data=b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}')))
        assert len(tools["result"]["tools"]) >= 12
        assert urllib.request.urlopen(url + "/app").status == 200
        assert urllib.request.urlopen(url + "/alarm").read() == urllib.request.urlopen(url + "/app").read()
        # Another device on the Wi-Fi: no key = hint page; ?k= = the page plus a cookie that works alone.
        from tinylight.localname import own_ip
        lan = f"http://{own_ip()}:{port}"
        token = open(os.path.join(HOME, "token")).read().strip()
        try:
            urllib.request.urlopen(lan + "/app")
            assert False, "page served without a key"
        except urllib.error.HTTPError as e:
            assert e.code == 401 and b"Scan the QR" in e.read()
        r = urllib.request.urlopen(lan + "/app?k=" + token)
        cookie = r.headers["Set-Cookie"].split(";")[0]
        page = r.read()
        assert cookie == "tlk=" + token and b"<main id=\"ui\">" in page
        # iOS shortcuts open the manifest start_url without Safari cookies: the key must ride in it.
        assert f'href="manifest.webmanifest?k={token}"'.encode() in page
        m = json.load(urllib.request.urlopen(lan + "/manifest.webmanifest?k=" + token))
        assert m["start_url"] == "./app?k=" + token
        assert json.load(urllib.request.urlopen(lan + "/manifest.webmanifest?k=wrong"))["start_url"] == "./app"
        st = json.load(urllib.request.urlopen(urllib.request.Request(lan + "/state", headers={"Cookie": cookie})))
        assert "brightness" in st
        # Snooze in a 20 s test alarm (x60): 5 min = 5 s, dimmed, then the last 3 s rise again.
        get = lambda p: json.load(urllib.request.urlopen(url + p))
        get("/alarm/test?mode=quick&seconds=20")
        time.sleep(8)
        before = get("/state")["brightness"]
        get("/alarm/snooze?minutes=5")
        time.sleep(1.5)
        a = get("/alarms")["active"]
        assert a["state"] == "snoozed" and abs(a["wake_at"] - a["snooze_at"] - 5) < 0.1
        after = get("/state")["brightness"]
        assert after < before, (before, after)
        time.sleep(3)
        a = get("/alarms")["active"]
        assert a["state"] in ("dawn", "ringing") and a["resume_at"] and a["fade_in"] == 3
        get("/alarm/stop")
    finally:
        p.terminate()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
