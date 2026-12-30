#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_start
# MCP-DESC: Start the phone-side pcbridge daemon (idempotent)
# MCP-DEFAULT-ARGS: start
# MCP-END
# MCP-BEGIN
# MCP-TOOL: pcbridge_stop
# MCP-DESC: Stop the phone-side pcbridge daemon by pid file
# MCP-DEFAULT-ARGS: stop
# MCP-END
# MCP-BEGIN
# MCP-TOOL: pcbridge_status
# MCP-DESC: Report pcbridge daemon state and probe the PC helper
# MCP-DEFAULT-ARGS: status
# MCP-END
# pcbridge - two-way command bridge over plain IP (phone side).
# Usage: pcbridge start|stop|status|help
#   start  : launch the bridge daemon in the background
#   stop   : stop the daemon by exact pid file
#   status : show helper/CLI listener state
import os
import sys
import socket
import threading
import time
import signal

BASE = '/root/.local/state/pcbridge'
PID_PATH = os.path.join(BASE, 'daemon.pid')
HELPER_PORT = 2222
CLI_PORT = 2223
TOKEN = b'ocbridge-lab-2026\n'


def log(msg: str):
    print('pcbridge: ' + str(msg), file=sys.stderr)


def recv_all(conn: socket.socket, timeout: float = 0.5) -> bytes | None:
    """Read whatever the helper sends (no trailing newline in the new protocol)."""
    conn.settimeout(timeout)
    buf = []
    try:
        while True:
            part = conn.recv(0x1000000)
            if not part:
                break
            buf.append(part)
    except socket.timeout:
        pass
    except Exception:
        pass
    return b''.join(buf)


class Bridge:
    def __init__(self):
        self.lock = threading.Lock()
        self.helper = None
        self.gen = 0

    def accept_helper(self, helper_conn: socket.socket):
        line = recv_all(helper_conn)
        if line != TOKEN:
            log('helper rejected bad token')
            helper_conn.close()
            return
        with self.lock:
            if self.helper:
                try:
                    self.helper.close()
                except Exception:
                    pass
            self.helper = helper_conn
            self.gen += 1
        log('helper connected gen=%d' % self.gen)

    def serve_helpers(self):
        while True:
            helper_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            helper_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            helper_sock.bind(('0.0.0.0', HELPER_PORT))
            helper_sock.setblocking(True)
            helper_sock.listen(8)
            try:
                while True:
                    try:
                        helper_conn, _ = helper_sock.accept()
                        threading.Thread(
                            target=self.accept_helper,
                            args=(helper_conn,), daemon=True,
                        ).start()
                    except Exception as e:
                        log('accept error: ' + str(e))
            except Exception as e:
                log('helper listener error: ' + str(e) + '; retrying')
            finally:
                helper_sock.close()
            time.sleep(1)

    def _drop_helper(self, helper: socket.socket):
        with self.lock:
            if self.helper is helper:
                self.helper = None
                self.gen += 1
        try:
            helper.close()
        except Exception:
            pass

    def _forward(self, helper: socket.socket, cmd: bytes):
        helper.sendall(cmd)
        got = recv_all(helper)
        if not got:
            self._drop_helper(helper)
            return b'ERROR: helper disconnected'
        return got

    def handle_cli(self, cli_conn: socket.socket):
        try:
            cmd = recv_all(cli_conn)
            if not cmd:
                return
            with self.lock:
                if self.helper is None:
                    cli_conn.sendall(b'ERROR: PC helper offline')
                    return
                try:
                    reply = self._forward(self.helper, cmd)
                except Exception as e:
                    cli_conn.sendall(b'ERROR: ' + str(e).encode())
                    return

            cli_conn.sendall(reply)
        except Exception as e:
            try:
                cli_conn.sendall(b'ERROR: ' + str(e).encode())
            except Exception:
                pass
        finally:
            cli_conn.close()

    def serve_cli(self):
        cli_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        cli_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        cli_sock.bind(('127.0.0.1', CLI_PORT))
        cli_sock.setblocking(True)
        cli_sock.listen(16)
        while True:
            try:
                cli_conn, _ = cli_sock.accept()
                threading.Thread(
                    target=self.handle_cli,
                    args=(cli_conn,), daemon=True,
                ).start()

            except Exception as e:
                log('cli accept error: ' + str(e))
            time.sleep(0.2)


def make_threads():
    bridge = Bridge()
    threading.Thread(target=bridge.serve_helpers, daemon=True).start()
    bridge.serve_cli()


def start():
    os.makedirs(BASE, exist_ok=True)
    if os.path.exists(PID_PATH):
        try:
            pid = int(open(PID_PATH).read().strip())
            os.kill(pid, 0)
            print('already running pid=%d' % pid)
            return 0
        except Exception:
            try:
                os.remove(PID_PATH)
            except Exception:
                pass

    pid = os.fork()
    if pid > 0:
        open(PID_PATH, 'w').write(str(pid))
        print('started pid=%d helper=%d cli=%d' % (pid, HELPER_PORT, CLI_PORT))
        return 0

    os.setsid()
    fd = os.open('/dev/null', os.O_RDWR)
    os.dup2(fd, 0)
    os.dup2(fd, 1)
    os.dup2(fd, 2)
    make_threads()


def stop():
    try:
        pid = int(open(PID_PATH).read().strip())
        os.kill(pid, signal.SIGTERM)
        os.remove(PID_PATH)
        print('daemon stopped ' + str(pid))
    except Exception:
        pass
    return 0


def status():
    for port in (HELPER_PORT, CLI_PORT):
        s = socket.socket()
        rc = s.connect_ex(('127.0.0.1', port))
        print('port %d: %s' % (port, 'listening' if rc == 0 else 'closed'))
        s.close()
    return 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'help'
    if cmd == 'start':
        sys.exit(start())
    if cmd == 'stop':
        sys.exit(stop())
    if cmd == 'status':
        sys.exit(status())
    if cmd == 'make_threads':
        sys.exit(make_threads())
    print('usage: pcbridge start|stop|status|make_threads')
    sys.exit(1)
