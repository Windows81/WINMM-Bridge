#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_recv
# MCP-DESC: Pull a file from the Windows PC to the phone via pcbridge (gzip compressed)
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


def PS_ENC(ps): return base64.b64encode(ps.encode("utf-16-le")).decode()


def run_ps(ps):
    cmd = "powershell -NoProfile -NonInteractive -EncodedCommand " + PS_ENC(ps)
    return pcrun.run(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")  # remote file path on PC
    ap.add_argument("-d", "--dest", default=".")
    ap.add_argument("-r", "--run", default="")
    a = ap.parse_args()

    remote = a.src
    name = os.path.basename(remote.replace("\\", "/"))
    dest = a.dest
    local = os.path.join(dest, name)

    # verify remote file exists, get size
    ps = f"""
        if (-not (Test-Path '{remote}')) {{ throw 'file not found: {remote}' }}
        (Get-Item '{remote}').Length
    """
    size = int(run_ps(ps).strip())

    # encode on PC, write b64 to temp file (receive payload writes encoded data)
    blob = remote + ".b64"
    ps = f"""
        $raw = [IO.File]::ReadAllBytes('{remote}')
        $ms = New-Object IO.MemoryStream(,$raw)
        $o = New-Object IO.MemoryStream
        $g = New-Object IO.Compression.GZipStream($o, [IO.Compression.CompressionMode]::Compress)
        $ms.CopyTo($g); $g.Close()
        [IO.File]::WriteAllText('{blob}', [Convert]::ToBase64String($o.ToArray()))
        (Get-Item '{blob}').Length
    """
    b64_len = int(run_ps(ps).strip())

    # receive chunks (ps reads data from PC, phone receives it)
    chunk_size = 2000
    num_chunks = (b64_len + chunk_size - 1) // chunk_size
    b64_parts = []
    for i in range(num_chunks):
        offset = i * chunk_size
        length = min(chunk_size, b64_len - offset)
        ps = f"[IO.File]::ReadAllText('{blob}').Substring({offset}, {length})"
        chunk = run_ps(ps).strip()
        b64_parts.append(chunk)
    b64 = "".join(b64_parts)

    # decode, verify, write
    raw = gzip.decompress(base64.b64decode(b64))
    if len(raw) != size:
        raise RuntimeError(f"transfer corrupt: got {len(raw)} of {size} bytes")

    os.makedirs(dest, exist_ok=True)
    with open(local, "wb") as f:
        f.write(raw)
    print(f"pcrecv: received {len(raw)} bytes -> {local}")

    # cleanup temp file on PC
    run_ps(f"Remove-Item '{blob}' -Force -ErrorAction SilentlyContinue")

    if a.run:
        import subprocess
        subprocess.run([a.run, local])
    return 0


if __name__ == "__main__":
    sys.exit(main())
