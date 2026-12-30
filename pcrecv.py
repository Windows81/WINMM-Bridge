#!/usr/bin/env python3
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
    out = pcrun.run(cmd)
    if out.startswith("ERROR:"):
        raise RuntimeError(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("-d", "--dest", default=".")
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
    size_raw = run_ps(ps).strip()
    if not size_raw.isdigit():
        raise RuntimeError("unexpected size response: " + size_raw)
    size = int(size_raw)
    if size < 0:
        raise RuntimeError("negative file size")

    # encode on PC, write b64 to temp file
    blob = remote + ".b64"
    ps = f"""
        $raw = [IO.File]::ReadAllBytes('{remote}')
        $ms = New-Object IO.MemoryStream(,$raw)
        $g = New-Object IO.Compression.GZipStream($ms, [IO.Compression.CompressionMode]::Compress)
        $o = New-Object IO.MemoryStream
        $g.CopyTo($o); $g.Close()
        [IO.File]::WriteAllText('{blob}', [Convert]::ToBase64String($o.ToArray()))
        (Get-Item '{blob}').Length
    """
    b64_len_raw = run_ps(ps).strip()
    if not b64_len_raw.isdigit():
        raise RuntimeError("unexpected b64 length response: " + b64_len_raw)
    b64_len = int(b64_len_raw)
    if b64_len < 0 or b64_len > 100_000_000:
        raise RuntimeError("implausible b64 length: " + str(b64_len))

    # receive chunks
    chunk_size = 2000
    num_chunks = (b64_len + chunk_size - 1) // chunk_size
    if num_chunks > 50000:
        raise RuntimeError("too many chunks: " + str(num_chunks))
    b64_parts = []
    for i in range(num_chunks):
        offset = i * chunk_size
        length = min(chunk_size, b64_len - offset)
        ps = f"[IO.File]::ReadAllText('{blob}').Substring({offset}, {length})"
        chunk = run_ps(ps).strip()
        if chunk.startswith("ERROR:"):
            raise RuntimeError(chunk)
        b64_parts.append(chunk)

    b64 = "".join(b64_parts)

    # decode, verify, write
    raw = gzip.decompress(base64.b64decode(b64))
    if len(raw) != size:
        raise RuntimeError("transfer corrupt: got " + str(len(raw)) + " of " + str(size) + " bytes")

    os.makedirs(dest, exist_ok=True)
    with open(local, "wb") as f:
        f.write(raw)
    print("pcrecv: received " + str(len(raw)) + " bytes -> " + local)

    # cleanup temp file on PC
    run_ps(f"Remove-Item '{blob}' -Force -ErrorAction SilentlyContinue")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print("pcrecv: " + str(e), file=sys.stderr)
        sys.exit(1)
