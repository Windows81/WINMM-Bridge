#!/usr/bin/env python3
# pcget - pull a file from the Windows PC to this machine over pcbridge.
#
# No RNDIS/USB dependency: everything goes through 127.0.0.1:2223.
import base64, hashlib, os, socket, sys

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
    return data

def usage():
    print(__doc__); sys.exit(0)

def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        usage()
    force = False
    if args[0] == "--force":
        force = True
        args = args[1:]
    if not args:
        usage()
    remote = args[0]
    dest = args[1] if len(args) > 1 else os.path.basename(remote.replace("\\", "/"))

    if os.path.exists(dest) and not force:
        print(f"pcget: {dest} exists; pass --force to overwrite", file=sys.stderr)
        return 64

    rq = remote.replace("'", "''")

    # Stage 1: existence, size, hash
    meta_cmd = (f"powershell -NoProfile -Command \"if (Test-Path -LiteralPath '{rq}') "
                f"{{ $i = Get-Item -LiteralPath '{rq}'; 'SIZE=' + $i.Length.ToString(); "
                f"'SHA=' + (Get-FileHash -Algorithm SHA256 -LiteralPath '{rq}').Hash.ToLower() }} "
                f"else {{ 'MISSING=1' }}\"")
    meta = run_on_pc(meta_cmd).decode("utf-8", "replace")
    if "MISSING=1" in meta:
        print(f"pcget: no such file on the PC: {remote}", file=sys.stderr); return 66
    size = None
    sha_pc = None
    for line in meta.splitlines():
        if line.startswith("SIZE="):
            size = int(line[5:].strip())
        elif line.startswith("SHA="):
            sha_pc = line[4:].strip()
    if size is None or sha_pc is None:
        print(f"pcget: could not read size/hash:\n{meta}", file=sys.stderr); return 65
    if size > 1048576:
        print(f"pcget: file is {size} bytes (>1 MiB)", file=sys.stderr); return 66

    # Stage 2: fetch base64
    body_cmd = (f"powershell -NoProfile -Command \"$b = [IO.File]::ReadAllBytes('{rq}'); "
                f"'B64START'; [Convert]::ToBase64String($b); 'B64END'\"")
    raw = run_on_pc(body_cmd).decode("utf-8", "replace")
    lines = raw.replace("\r", "").split("\n")
    try:
        i_start = lines.index("B64START")
        i_end = lines.index("B64END")
    except ValueError:
        print(f"pcget: no payload in PC output:\n{raw[-200:]}", file=sys.stderr); return 65
    b64 = "".join(lines[i_start + 1:i_end])
    if not b64:
        print("pcget: empty payload", file=sys.stderr); return 65
    try:
        data = base64.b64decode(b64)
    except Exception as e:
        print(f"pcget: base64 decode failed: {e}", file=sys.stderr); return 65

    sha_local = hashlib.sha256(data).hexdigest()
    if sha_local != sha_pc:
        print(f"pcget: SHA-256 mismatch (pc={sha_pc} local={sha_local})", file=sys.stderr)
        return 65

    with open(dest, "wb") as f:
        f.write(data)
    print(f"pcget: {remote} -> {dest} ({size} bytes, sha256 {sha_pc[:12]}… verified)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
