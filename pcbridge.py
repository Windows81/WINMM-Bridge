#!/usr/bin/env python3
# pcbridge - two-way command bridge over plain IP (phone side).
# Usage: pcbridge start|stop|status|help
#   start  : launch the bridge daemon in the background
#   stop   : stop the daemon and the helper HTTP server by exact pid files
#   status : show helper/CLI/http listener state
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
TOKEN = 'ocbridge-lab-2026'


def log(msg):
    print('pcbridge: ' + str(msg), file=sys.stderr)


def recv_line(conn, timeout=12):
    conn.settimeout(timeout)
    buf = b''
    while not buf.endswith(b'\n') and len(buf) < 4_000_000:
        part = conn.recv(65536)
        if not part:
            return None
        buf += part
    return buf.decode('utf-8', 'replace').strip()


class Bridge:
    def __init__(self):
        self.lock = threading.Lock()
        self.helper = None
        self.gen = 0

    def accept_helper(self, conn):
        line = recv_line(conn, 5)
        if line != TOKEN:
            log('helper rejected bad token')
            conn.close()
            return
        with self.lock:
            if self.helper:
                try:
                    self.helper.close()
                except Exception:
                    pass
            self.helper = conn
            self.gen += 1
        log('helper connected gen=%d' % self.gen)

    def serve_helpers(self):
        while True:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(('0.0.0.0', HELPER_PORT))
                s.listen(8)
                while True:
                    try:
                        conn, _ = s.accept()
                        threading.Thread(target=self.accept_helper, args=(
                            conn,), daemon=True).start()
                    except Exception as e:
                        log('accept error: ' + str(e))
            except Exception as e:
                log('helper listener error: ' + str(e) + '; retrying')
            finally:
                try:
                    s.close()
                except Exception:
                    pass
            time.sleep(1)

    def handle_cli(self, conn):
        try:
            line = recv_line(conn, 5)
            if not line:
                return
            reply = ''
            for attempt in range(3):
                with self.lock:
                    helper = self.helper
                    if helper is None:
                        reply = 'ERROR: PC helper offline'
                        break
                    try:
                        # The shim kills a hung command at 12 s and only then
                        # sends its TIMEOUT line, so this wait must outlast 12 s
                        # or the reply always loses the race and the caller sees
                        # a client-side timeout instead of the TIMEOUT text.
                        helper.settimeout(30)
                        helper.sendall((line + '\n').encode())
                        got = recv_line(helper, 30)
                        if got is None:
                            if self.helper is helper:
                                self.helper = None
                                self.gen += 1
                            # Close the socket, not only the slot. The shim sits
                            # in recv on this connection and never learns the
                            # phone gave up, so without the close the bridge
                            # stays dead until mspaint restarts.
                            try:
                                helper.close()
                            except Exception:
                                pass
                            reply = 'ERROR: helper disconnected'
                        else:
                            reply = got

                    except Exception as e:
                        if self.helper is helper:
                            self.helper = None
                            self.gen += 1
                        # Same reason as above: a timed-out helper is a stuck
                        # helper, and the close is what makes the shim reconnect.
                        try:
                            helper.close()
                        except Exception:
                            pass
                        reply = 'ERROR: ' + str(e)

                if reply and not reply.startswith('ERROR: helper disconnected'):
                    break
                time.sleep(0.1)
            conn.sendall((reply + '\n').encode())

        except Exception as e:
            try:
                conn.sendall(('ERROR: ' + str(e) + '\n').encode())
            except Exception:
                pass
        finally:
            conn.close()

    def serve_cli(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(('127.0.0.1', CLI_PORT))
        s.listen(16)
        while True:
            try:
                conn, _ = s.accept()
                threading.Thread(
                    target=self.handle_cli,
                    args=(conn,), daemon=True,
                ).start()
            except Exception as e:
                log('cli accept error: ' + str(e))
                time.sleep(0.2)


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
    b = Bridge()

    threading.Thread(target=b.serve_helpers, daemon=True).start()
    b.serve_cli()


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
        s.settimeout(1)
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
    print('usage: pcbridge start|stop|status')
    sys.exit(1)
