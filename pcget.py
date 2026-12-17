#!/usr/bin/env python3
import base64, hashlib, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
PCRUN = os.path.join(HERE, "pcrun.py")

def pcrun(cmd, timeout=50):
    r = subprocess.run([sys.executable, PCRUN, "-t", str(timeout), cmd],
                       capture_output=True, text=True)
    return r.stdout

def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print("pcget [--force] 'C:\\path' [dest]"); return 0
    force = args[0] == "--force"
    if force: args = args[1:]
    remote = args[0]; dest = args[1] if len(args) > 1 else os.path.basename(remote.replace("\\", "/"))
    if os.path.exists(dest) and not force:
        print(f"pcget: {dest} exists; --force", file=sys.stderr); return 64
    rq = remote.replace("'", "''")
    meta = pcrun(f"powershell -NoProfile -Command \"if (Test-Path -LiteralPath '{rq}') {{ $i=Get-Item -LiteralPath '{rq}'; 'SIZE='+$i.Length; 'SHA='+(Get-FileHash -Algorithm SHA256 -LiteralPath '{rq}').Hash.ToLower() }} else {{ 'MISSING=1' }}\"", 50)
    if "MISSING=1" in meta:
        print(f"pcget: no such file: {remote}", file=sys.stderr); return 66
    size = sha_pc = None
    for line in meta.splitlines():
        if line.startswith("SIZE="): size = int(line[5:])
        elif line.startswith("SHA="): sha_pc = line[4:]
    if size is None or sha_pc is None or size > 1048576:
        print("pcget: bad size/hash", file=sys.stderr); return 65
    raw = pcrun(f"powershell -NoProfile -Command \"$b=[IO.File]::ReadAllBytes('{rq}'); 'B64START'; [Convert]::ToBase64String($b); 'B64END'\"", 110)
    lines = raw.replace("\r", "").split("\n")
    try:
        i0, i1 = lines.index("B64START"), lines.index("B64END")
    except ValueError:
        print("pcget: no payload", file=sys.stderr); return 65
    b64 = "".join(lines[i0 + 1:i1])
    if not b64:
        print("pcget: empty payload", file=sys.stderr); return 65
    data = base64.b64decode(b64)
    if hashlib.sha256(data).hexdigest() != sha_pc:
        print("pcget: sha256 mismatch", file=sys.stderr); return 65
    open(dest, "wb").write(data)
    print(f"pcget: {remote} -> {dest} ({size} B)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
