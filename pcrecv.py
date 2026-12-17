#!/usr/bin/env python3
# pcrecv - phone-side listener for files pushed by the PC.
#
# No RNDIS/USB dependency: binds to 0.0.0.0 on PCRECV_PORT (default 2224).
# Every connection carries exactly one record:
#
#   header line 1, terminated by \\n:   PCPUSH1 <tag> <filename> <bytes> <sha256hex>
#   payload:                          <bytes> raw bytes
#
# Usage:
#   pcrecv start              start the daemon
#   pcrecv stop               stop the daemon
#   pcrecv status             report whether running
#   pcrecv -h
import hashlib
import json
import os
import signal
import socket
import sys
import threading
import time

PORT = int(os.environ.get("PCRECV_PORT", "2224"))
STATE = os.path.join(os.environ.get(
    "XDG_STATE_HOME", os.path.expanduser("~/.local/state")), "pcrecv")
os.makedirs(STATE, exist_ok=True)
CFG_DIR = os.path.expanduser("~/.config/pcrecv")
os.makedirs(CFG_DIR, exist_ok=True)
TARGETS_CONF = os.path.join(CFG_DIR, "targets.conf")
PCEDIT_STATE = os.path.join(os.environ.get(
    "XDG_STATE_HOME", os.path.expanduser("~/.local/state")), "pcedit", "state.json")


def pidfile():
    return os.path.join(STATE, "pid")


def logf(m):
    with open(os.path.join(STATE, "log"), "a") as f:
        f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} {m}\n")


def read_pid():
    try:
        return int(open(pidfile()).read().strip())
    except (OSError, ValueError):
        return None


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def load_targets():
    targets = {}
    try:
        with open(TARGETS_CONF) as f:
            for raw in f:
                t = raw.strip()
                if not t or t.startswith("#"):
                    continue
                parts = t.split(None, 1)
                if len(parts) != 2:
                    logf(f"targets.conf: ignoring malformed line: {t}")
                    continue
                tag, path = parts
                targets[tag] = os.path.expanduser(path.strip())
    except FileNotFoundError:
        pass
    if "default" not in targets:
        targets["default"] = os.path.join(STATE, "default-drop")
    os.makedirs(targets["default"], exist_ok=True)
    return targets


def safe_write(dest_path, data):
    os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
    tmp = dest_path + ".pcrecv.tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dest_path)


def handle(conn, targets):
    try:
        conn.settimeout(30)
        buf = b""
        while b"\n" not in buf and len(buf) < 4096:
            chunk = conn.recv(4096 - len(buf))
            if not chunk:
                conn.sendall(b"ERR missing header\n")
                return
            buf += chunk
        line, rest = buf.split(b"\n", 1)
        parts = line.decode("utf-8", "replace").split()
        if len(parts) < 4 or parts[0] != "PCPUSH1":
            conn.sendall(b"ERR bad record header\n")
            logf(f"rejected header: {line!r}")
            return
        _, tag, fname, nb = parts[:4]
        want_sha = parts[4] if len(parts) > 4 else None
        try:
            size = int(nb)
        except ValueError:
            conn.sendall(b"ERR bad byte count\n")
            return
        if "/" in fname or "\\" in fname or fname.startswith(".") or fname == "":
            conn.sendall(b"ERR unsafe filename\n")
            logf(f"rejected unsafe filename {fname!r}")
            return
        body = rest
        while len(body) < size:
            chunk = conn.recv(min(65536, size - len(body)))
            if not chunk:
                conn.sendall(b"ERR short payload\n")
                return
            body += chunk
        sha = hashlib.sha256(body).hexdigest()
        if want_sha and sha != want_sha:
            conn.sendall(f"ERR sha256 mismatch got {sha}\n".encode())
            logf(f"sha256 mismatch from {tag} on {fname}")
            return
        if tag == "pcedit":
            try:
                d = json.load(open(PCEDIT_STATE))
            except Exception:
                conn.sendall(b"ERR pcedit state unreadable\n")
                logf("pcedit state unreadable")
                return
            dest = None
            for k, v in d.items():
                if k == fname:
                    dest = v.get("local")
                    break
            if not dest:
                conn.sendall(
                    b"ERR pcedit: no recorded destination for " + fname.encode() + b"\n")
                logf(f"pcedit: no recorded dest for {fname}")
                return
            safe_write(dest, body)
            logf(f"pcedit delivered {fname} ({size} B) -> {dest}")
        else:
            dest_dir = targets.get(tag)
            if not dest_dir:
                conn.sendall(b"ERR unknown tag\n")
                logf(f"unknown tag {tag}")
                return
            os.makedirs(dest_dir, exist_ok=True)
            dest = os.path.join(dest_dir, fname)
            safe_write(dest, body)
            logf(f"delivered {fname} ({size} B) -> {dest}")
        conn.sendall(f"OK {sha}\n".encode())
    except Exception as e:
        try:
            conn.sendall(f"ERR {e}\n".encode())
        except Exception:
            pass
        logf(f"handler error: {e}")
    finally:
        try:
            conn.close()
        except Exception:
            pass


def serve():
    targets = load_targets()
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", PORT))
    srv.listen(16)
    logf(f"pcrecv listening on 0.0.0.0:{PORT}")
    while True:
        try:
            conn, _ = srv.accept()
            threading.Thread(target=handle, args=(
                conn, targets), daemon=True).start()
        except Exception as e:
            logf(f"accept error: {e}")
            time.sleep(0.5)


def start():
    pid = read_pid()
    if pid and alive(pid):
        print(f"already running pid={pid}")
        return 0
    try:
        os.remove(pidfile())
    except FileNotFoundError:
        pass
    pid = os.fork()
    if pid > 0:
        open(pidfile(), "w").write(str(pid))
        print(f"started pid={pid} port={PORT}")
        return 0
    os.setsid()
    fd = os.open("/dev/null", os.O_RDWR)
    os.dup2(fd, 0)
    os.dup2(fd, 1)
    os.dup2(fd, 2)
    serve()


def stop():
    pid = read_pid()
    if pid and alive(pid):
        os.kill(pid, signal.SIGTERM)
        try:
            os.remove(pidfile())
        except FileNotFoundError:
            pass
        print(f"stopped {pid}")
    else:
        print("not running")
    return 0


def status():
    pid = read_pid()
    print(f"pid: {pid if (pid and alive(pid)) else 'none'}")
    print(f"port: {PORT}")
    print(f"targets: {TARGETS_CONF}")
    return 0


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "start":
        return start()
    if cmd == "stop":
        return stop()
    if cmd == "status":
        return status()
    if cmd in ("-h", "--help"):
        print(__doc__)
        return 0
    print(f"usage: pcrecv start|stop|status", file=sys.stderr)
    return 64


if __name__ == "__main__":
    sys.exit(main())
