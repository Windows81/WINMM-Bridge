#!/usr/bin/env python3
# pcinput - drive the PC's mouse and keyboard over the pcbridge (port 2223).
#
# Everything goes through the pcbridge; no RNDIS/USB address resolution.
# Arguments are base64-encoded across the shell layers as before.
import base64, socket, subprocess, sys

HOST, PORT = "127.0.0.1", 2223
MARK = b"CAND:mspaint_winmm:"

def run_on_pc(cmd):
    s = socket.create_connection((HOST, PORT), timeout=5)
    s.settimeout(35)
    s.sendall(cmd.encode() + b"\n")
    buf = b""
    while not buf.endswith(b"\n") and len(buf) < 16_000_000:
        part = s.recv(65536)
        if not part:
            break
        buf += part
    s.close()
    reply = buf.decode("utf-8", "replace").rstrip("\n").rstrip("\r")
    data = reply.encode()
    if data.startswith(MARK):
        data = data[len(MARK):]
    if b"\n--stderr--\n" in data:
        data = data.split(b"\n--stderr--\n", 1)[0]
    return data.decode("utf-8", "replace")

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__); return 0
    cmd = sys.argv[1]
    if cmd not in ("launch", "focus", "where", "move", "click", "dclick",
                   "rclick", "drag", "key", "type"):
        print(f"pcinput: unknown subcommand {cmd}", file=sys.stderr); return 64
    args = sys.argv[2:]
    remote_dir = r"C:\Users\USER\Downloads\dlltest"
    remote = remote_dir + "\\pcinput.ps1"
    b64args = [base64.b64encode(a.encode()).decode() for a in args]
    if b64args:
        argstr = " " + " ".join(b64args)
        cmdline = (f'powershell -NoProfile -ExecutionPolicy Bypass -File {remote} '
                   f'{cmd} -B64{argstr}')
    else:
        cmdline = f'powershell -NoProfile -ExecutionPolicy Bypass -File {remote} {cmd}'
    out = run_on_pc(cmdline)
    print(out)
    return 0

if __name__ == "__main__":
    sys.exit(main())
