#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_recvdir
# MCP-DESC: Pull an entire directory from the Windows PC to the phone (file by file)
# MCP-ARG: src string required "Remote directory path on the PC"
# MCP-ARG: dest string optional "Local destination directory on the phone"
# MCP-END
import argparse
import os
import sys
import base64

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, '/root/opencode-workspace/WINMM-Bridge')
import pcrun


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("-d", "--dest", default=".")
    a = ap.parse_args()

    remote = a.src.rstrip("\\/")
    name = remote.replace("\\", "/").rstrip("/").split("/")[-1]
    dest = a.dest
    local_dir = os.path.join(dest, name)

    # Get file list from PC
    ps = "Get-ChildItem -Path '" + remote + "' -Recurse -File | ForEach-Object { $_.FullName }"
    cmd = "powershell -NoProfile -NonInteractive -Command \"" + ps + "\""
    try:
        out = pcrun.run(cmd)
    except RuntimeError as e:
        print("pcrecvdir: " + str(e), file=sys.stderr)
        return 1

    files = [f.strip() for f in out.splitlines() if f.strip()]
    if not files:
        print("pcrecvdir: no files found", file=sys.stderr)
        return 1

    os.makedirs(local_dir, exist_ok=True)
    count = 0
    for remote_file in files:
        rel = remote_file[len(remote):].lstrip("\\/")
        local_file = os.path.join(local_dir, rel.replace("\\", "/"))
        os.makedirs(os.path.dirname(local_file), exist_ok=True)

        # Receive file using pcrecv logic
        ps2 = (
            "$raw = [IO.File]::ReadAllBytes('" + remote_file + "'); "
            "$ms = New-Object IO.MemoryStream(,$raw); "
            "$o = New-Object IO.MemoryStream; "
            "$g = New-Object IO.Compression.GZipStream($o, [IO.Compression.CompressionMode]::Compress); "
            "$ms.CopyTo($g); $g.Close(); "
            "[Convert]::ToBase64String($o.ToArray())"
        )
        cmd2 = "powershell -NoProfile -NonInteractive -EncodedCommand " + base64.b64encode(ps2.encode("utf-16-le")).decode()
        try:
            b64 = pcrun.run(cmd2)
            import gzip
            raw = gzip.decompress(base64.b64decode(b64))
            with open(local_file, "wb") as f:
                f.write(raw)
            count += 1
        except Exception as e:
            print("pcrecvdir: failed " + remote_file + ": " + str(e), file=sys.stderr)

    print(f"pcrecvdir: received {count}/{len(files)} files -> {local_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
