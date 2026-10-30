"""Permanent home-network address: announce <name>.local over mDNS, so the phone link survives a new IP.

The name comes from config.json "local_name". First start picks "tinylight", or "tinylight-xxxx" when another
device already answers that name, and saves it. Announcers: dns-sd (macOS), avahi-publish (Linux) or
python-zeroconf. Without any of them there is no name and the caller keeps the IP link.
"""

import atexit
import hashlib
import shutil
import signal
import socket
import subprocess
import threading
import time

from . import paths

PROCS: list = []


def own_ip():
    """The address other devices on the LAN reach us at (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None
    finally:
        s.close()


def resolve(host: str, timeout: float = 3):
    """IPv4 addresses for host, or [] when nobody answers within timeout."""
    out = []
    def run():
        try:
            out.extend({a[4][0] for a in socket.getaddrinfo(host, None, socket.AF_INET)})
        except OSError:
            pass
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(timeout)
    return list(out)


def choose(key: str, ip, taken=resolve) -> str:
    """Saved name, else "tinylight" when free, else "tinylight-<4 hex of the key>". Saved for good."""
    cfg = paths.config()
    if cfg.get("local_name"):
        return cfg["local_name"]
    other = [a for a in taken("tinylight.local") if a != ip]
    name = "tinylight-" + hashlib.sha1(key.encode()).hexdigest()[:4] if other else "tinylight"
    paths.save_config({**cfg, "local_name": name})
    return name


def _commands(name: str, ip: str, port: int):
    if shutil.which("dns-sd"):
        return [["dns-sd", "-P", name, "_http._tcp", "local", str(port), f"{name}.local", ip, "path=/app"]]
    if shutil.which("avahi-publish"):
        return [["avahi-publish", "-a", "-R", f"{name}.local", ip],
                ["avahi-publish", "-s", name, "_http._tcp", str(port), "path=/app"]]
    return None


def _zeroconf(name: str, ip: str, port: int):
    try:
        from zeroconf import ServiceInfo, Zeroconf
    except ImportError:
        return None
    zc = Zeroconf()
    zc.register_service(ServiceInfo("_http._tcp.local.", f"{name}._http._tcp.local.", port=port,
                                    addresses=[socket.inet_aton(ip)], server=f"{name}.local.",
                                    properties={"path": "/app"}))
    return zc


def _announce(name: str, ip: str, port: int) -> bool:
    stop()
    cmds = _commands(name, ip, port)
    if cmds:
        PROCS.extend(subprocess.Popen(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for c in cmds)
        return True
    zc = _zeroconf(name, ip, port)
    if zc:
        PROCS.append(zc)
    return bool(zc)


def stop():
    while PROCS:
        p = PROCS.pop()
        p.close() if hasattr(p, "register_service") else p.terminate()


def start(port: int, key: str):
    """Announce the name and keep it pointing at our current IP. Returns "http://<name>.local[:port]" or None."""
    ip = own_ip()
    if not ip:
        return None
    name = choose(key, ip)
    if not _announce(name, ip, port):
        return None
    atexit.register(stop)
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM, lambda *_: (stop(), exit(0)))  # launchd stops us with SIGTERM

    def watch(ip=ip):  # a new IP from the router: same name, new address
        while True:
            time.sleep(30)
            now = own_ip()
            if now and now != ip:
                ip = now
                _announce(name, ip, port)
    threading.Thread(target=watch, daemon=True).start()
    return f"http://{name}.local" + ("" if port == 80 else f":{port}")
