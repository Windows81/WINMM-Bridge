#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_recv
# MCP-DESC: Pull a file from the Windows PC to the phone (gzip compressed)
# MCP-ARG: src string required "Remote file path on the PC"
# MCP-ARG: dest string optional "Local destination directory on the phone"
# MCP-END
import argparse
import base64
import gzip
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, '/root/opencode-workspace/WINMM-Bridge')
import pcrun


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("-d", "--dest", default=".")
    a = ap.parse_args()

    remote = a.src
    name = os.path.basename(remote.replace("\\", "/"))
    dest = a.dest
    local = os.path.join(dest, name)

    # Read, compress, base64 encode in one shot
    ps = (
        "$raw = [IO.File]::ReadAllBytes('" + remote + "'); "
        "$ms = New-Object IO.MemoryStream(,$raw); "
        "$o = New-Object IO.MemoryStream; "
        "$g = New-Object IO.Compression.GZipStream($o, [IO.Compression.CompressionMode]::Compress); "
        "$ms.CopyTo($g); $g.Close(); "
        "[Convert]::ToBase64String($o.ToArray())"
    )
    cmd = "powershell -NoProfile -NonInteractive -EncodedCommand " + __import__("base64").b64encode(ps.encode("utf-16-le")).decode()
    try:
        b64 = pcrun.run(cmd)
    except RuntimeError as e:
        print("pcrecv: " + str(e), file=sys.stderr)
        return 1

    raw = gzip.decompress(base64.b64decode(b64))
    os.makedirs(dest, exist_ok=True)
    with open(local, "wb") as f:
        f.write(raw)
    print(f"pcrecv: received {len(raw)} bytes -> {local}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
