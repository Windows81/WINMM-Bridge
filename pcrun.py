#!/usr/bin/env python3
import socket
import sys
HOST, PORT = "127.0.0.1", 2223
MARK = b"CAND:mspaint_winmm:"


def run(cmd, timeout=35) -> str:
    '''Helper function for other python scripts which import pcrun.py'''
    s = socket.create_connection((HOST, PORT), timeout=5)
    s.settimeout(timeout)
    s.sendall(cmd.encode() + b"\n")
    buf = b""
    while not buf.endswith(b"\n") and len(buf) < 16_000_000:
        part = s.recv(65536)
        if not part:
            break
        buf += part
    s.close()
    data = buf.decode("utf-8", "replace").rstrip("\n").rstrip("\r").encode()
    if data.startswith(MARK):
        data = data[len(MARK):]
    if b"--stderr--" in data:
        data = data.split(b"--stderr--", 1)[0]
    data = data.strip()
    if data.startswith(b"ERROR:"):
        raise RuntimeError(data.decode())
    return data.decode("utf-8", "replace")


def main():
    args = sys.argv[1:]
    out = None
    cmd = None
    i = 0
    timeout = 35
    while i < len(args):
        a = args[i]
        if a in ("-h", "--help"):
            print("pcrun \"command\" [-o file] [-t sec]")
            return 0
        if a == "-o":
            i += 1
            out = args[i]
        elif a == "-t":
            i += 1
            timeout = int(args[i])
        else:
            cmd = a
        i += 1
    if cmd is None:
        sys.stderr.write("pcrun: missing command\n")
        return 64
    try:
        data = run(cmd, timeout).encode()
    except RuntimeError as e:
        sys.stderr.write("pcrun: " + str(e) + "\n")
        return 64
    if out:
        open(out, "wb").write(data)
    else:
        sys.stdout.write(data.decode("utf-8", "replace"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
