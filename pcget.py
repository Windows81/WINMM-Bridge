#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_get
# MCP-DESC: Pull a file from the Windows PC to the phone via pcbridge. Verifies SHA-256.
# MCP-ARG: remote string required "Absolute path on the PC"
# MCP-ARG: dest string optional "Local destination path on the phone"
# MCP-ARG: force boolean optional "Overwrite if dest exists"
# MCP-END
import base64
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import pcrun


def ps_enc(ps):
    return base64.b64encode(ps.encode("utf-16-le")).decode()


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print("pcget [--force] 'C:\\path' [dest]")
        return 0
    force = args[0] == "--force"
    if force:
        args = args[1:]
    remote = args[0]
    dest = args[1] if len(args) > 1 else os.path.basename(remote.replace("\\", "/"))
    if os.path.exists(dest) and not force:
        print(f"pcget: {dest} exists; --force", file=sys.stderr)
        return 64

    ps_meta = f"""
if (Test-Path -LiteralPath '{remote}') {{
    $i = Get-Item -LiteralPath '{remote}'
    'SIZE=' + $i.Length
    'SHA=' + (Get-FileHash -Algorithm SHA256 -LiteralPath '{remote}').Hash.ToLower()
}} else {{
    'MISSING=1'
}}
"""
    meta = pcrun.run("powershell -NoProfile -NonInteractive -EncodedCommand " + ps_enc(ps_meta), 50)
    if "MISSING=1" in meta:
        print(f"pcget: no such file: {remote}", file=sys.stderr)
        return 66
    size = sha_pc = None
    for line in meta.splitlines():
        if line.startswith("SIZE="):
            size = int(line[5:])
        elif line.startswith("SHA="):
            sha_pc = line[4:]
    if size is None or sha_pc is None or size > 16 * 1024 * 1024:
        print("pcget: bad size/hash", file=sys.stderr)
        return 65

    ps_body = f"""
$b = [IO.File]::ReadAllBytes('{remote}')
'B64START'
[Convert]::ToBase64String($b)
'B64END'
"""
    raw = pcrun.run("powershell -NoProfile -NonInteractive -EncodedCommand " + ps_enc(ps_body), 110)
    lines = raw.replace("\r", "").split("\n")
    try:
        i0, i1 = lines.index("B64START"), lines.index("B64END")
    except ValueError:
        print("pcget: no payload", file=sys.stderr)
        return 65
    b64 = "".join(lines[i0 + 1:i1])
    if not b64:
        print("pcget: empty payload", file=sys.stderr)
        return 65

    data = base64.b64decode(b64)
    if hashlib.sha256(data).hexdigest() != sha_pc:
        print("pcget: sha256 mismatch", file=sys.stderr)
        return 65

    open(dest, "wb").write(data)
    print(f"pcget: {remote} -> {dest} ({size} B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
