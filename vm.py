"""
Kali lab orchestration for the HackStreet CTF platform.

States a user's lab can be in:
  none     - never launched, or just reset          -> next launch builds from the FRESH image
  running  - "In action": desktop is live in the browser
  stopped  - "Saved": container stopped; its disk (writable layer + home volume) is kept

Actions:
  start  -> create from ctf-kali:fresh (first time) or restart the saved container
  stop   -> docker stop  (this IS the auto-save: nothing on disk is lost)
  reset  -> delete container + home volume + network, then launch a fresh one
"""
import threading
import time

import docker
from docker.errors import APIError, NotFound
from docker.types import IPAMConfig, IPAMPool
from flask import Blueprint, abort, jsonify, request, session

bp = Blueprint("vm", __name__)

IMAGE = "ctf-kali:fresh"
GATEWAY = "ctf-gateway"
IDLE_LIMIT_SECONDS = 60 * 60          # FR-08: idle sessions end after 60 min
REAP_EVERY_SECONDS = 5 * 60
MAX_RUNNING = 4                        # NFR-06: tune to your Mac mini's RAM

_client = None
_last_seen = {}                        # user_id(str) -> epoch seconds
_lock = threading.Lock()


def client():
    global _client
    if _client is None:
        _client = docker.from_env()
    return _client


# ---------- naming ----------
def names(uid):
    return {"container": f"kali-u{uid}", "volume": f"kali-home-u{uid}", "network": f"ctf-lab-u{uid}"}


def subnet_for(uid):
    """Deterministic /28 inside 10.77.0.0/16 (room for 4096 users)."""
    uid = int(uid) % 4096
    return f"10.77.{uid // 16}.{(uid % 16) * 16}/28"


def vm_url(uid):
    n = names(uid)["container"]
    return f"/vm/{n}/vnc.html?autoconnect=1&reconnect=1&resize=scale&path=vm/{n}/websockify"


def _get(kind, name):
    try:
        return getattr(client(), kind).get(name)
    except NotFound:
        return None


def current_uid():
    uid = session.get("user_id")
    if not uid:
        abort(401)
    return uid


# ---------- docker operations ----------
def ensure_network(uid):
    n = names(uid)["network"]
    net = _get("networks", n)
    if net is None:
        net = client().networks.create(
            n,
            driver="bridge",
            internal=True,  # no default route: no internet, no Mac
            ipam=IPAMConfig(pool_configs=[IPAMPool(subnet=subnet_for(uid))]),
            labels={"ctf.lab": "1", "ctf.user": str(uid)},
        )
    gw = client().containers.get(GATEWAY)
    gw.reload()
    if n not in gw.attrs["NetworkSettings"]["Networks"]:
        net.connect(gw)
    return net


def create_container(uid):
    n = names(uid)
    ensure_network(uid)
    return client().containers.run(
        IMAGE,
        name=n["container"],
        hostname="kali",
        detach=True,
        init=True,
        network=n["network"],
        # Named volume (lives inside Docker's Linux VM, NOT on your Mac's disk).
        # First mount copies the image's /home/kali in = the fresh home folder.
        volumes={n["volume"]: {"bind": "/home/kali", "mode": "rw"}},
        mem_limit="2g",
        nano_cpus=2_000_000_000,
        pids_limit=512,
        shm_size="512m",
        privileged=False,
        labels={"ctf.lab": "1", "ctf.user": str(uid)},
    )


def running_count():
    return len(client().containers.list(filters={"label": "ctf.lab=1", "status": "running"}))


def touch(uid):
    with _lock:
        _last_seen[str(uid)] = time.time()


def state_of(c):
    if c is None:
        return "none"
    c.reload()
    return "running" if c.status == "running" else "stopped"


# ---------- API used by the HTML front end ----------
@bp.get("/api/vm/status")
def status():
    uid = current_uid()
    c = _get("containers", names(uid)["container"])
    st = state_of(c)
    return jsonify(state=st, url=vm_url(uid) if st == "running" else None)


@bp.post("/api/vm/start")
def start():
    uid = current_uid()
    c = _get("containers", names(uid)["container"])
    if state_of(c) != "running" and running_count() >= MAX_RUNNING:
        return jsonify(error="All lab machines are busy. Please try again in a few minutes."), 503
    try:
        if c is None:
            create_container(uid)
        else:
            ensure_network(uid)
            if state_of(c) != "running":
                c.start()
    except APIError as e:
        return jsonify(error=f"Could not start lab: {e.explanation}"), 500
    touch(uid)
    return jsonify(state="running", url=vm_url(uid))


@bp.post("/api/vm/stop")
def stop():
    """Save & leave. Also called by navigator.sendBeacon when the tab closes."""
    uid = current_uid()
    c = _get("containers", names(uid)["container"])
    if c is not None and state_of(c) == "running":
        c.stop(timeout=10)
    return jsonify(state=state_of(c))


@bp.post("/api/vm/reset")
def reset():
    uid = current_uid()
    destroy(uid)
    create_container(uid)
    touch(uid)
    return jsonify(state="running", url=vm_url(uid))


@bp.post("/api/vm/heartbeat")
def heartbeat():
    touch(current_uid())
    return jsonify(ok=True)


def destroy(uid):
    n = names(uid)
    c = _get("containers", n["container"])
    if c is not None:
        c.remove(force=True)
    v = _get("volumes", n["volume"])
    if v is not None:
        v.remove(force=True)
    # network is kept (cheap, reusable); gateway stays attached


# ---------- called by nginx (auth_request) before every /vm/... request ----------
@bp.get("/vm/authorize")
def authorize():
    uid = session.get("user_id")
    original = request.headers.get("X-Original-URI", "")
    if uid and original.startswith(f"/vm/{names(uid)['container']}/"):
        return "", 204
    return "", 403


# ---------- idle reaper (FR-08): stop = save, never delete ----------
def _reaper():
    while True:
        time.sleep(REAP_EVERY_SECONDS)
        try:
            now = time.time()
            for c in client().containers.list(filters={"label": "ctf.lab=1", "status": "running"}):
                uid = c.labels.get("ctf.user")
                with _lock:
                    seen = _last_seen.setdefault(uid, now)
                if now - seen > IDLE_LIMIT_SECONDS:
                    c.stop(timeout=10)
        except Exception as exc:  # keep the thread alive
            print("vm reaper:", exc)


def init_app(app):
    app.register_blueprint(bp)
    if not app.config.get("TESTING"):
        threading.Thread(target=_reaper, daemon=True, name="vm-reaper").start()
