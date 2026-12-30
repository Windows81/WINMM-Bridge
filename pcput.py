#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_put
# MCP-DESC: Push a local file from the phone to the Windows PC via pcbridge. Verifies size on decode.
# MCP-ARG: src string required "Local file path on the phone"
# MCP-ARG: dest string optional "Destination directory on the PC"
# MCP-ARG: run string optional "Run the pushed file: powershell/pwsh runs as PS1, otherwise command prefix"
# MCP-ARG: timeout number optional "Timeout in seconds for the run step"
# MCP-END
import pcrun
import argparse
import base64
import gzip
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))


def PS_ENC(ps): return base64.b64encode(ps.encode("utf-16-le")).decode()


def run_ps(ps):
    cmd = "powershell -NoProfile -NonInteractive -EncodedCommand " + PS_ENC(ps)
    return pcrun.run(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("-d", "--dest", default=r"%localappdata%\Temp")
    ap.add_argument("-r", "--run", default="")
    a = ap.parse_args()

    src = a.src
    if not os.path.isfile(src):
        print(f"pcput: no such file: {src}", file=sys.stderr)
        return 1
    dest = a.dest
    name = os.path.basename(src)
    size = os.path.getsize(src)
    remote = dest + "\\" + name
    blob = dest + "\\" + name + ".b64"

    # gzip + base64
    with open(src, "rb") as f:
        raw = f.read()
    b64 = base64.b64encode(gzip.compress(raw, 9)).decode()

    # create dest dir
    run_ps(
        f"New-Item -ItemType Directory -Force -Path '{dest}' | Out-Null"
    )

    # chunk and push
    chunks = [b64[i:i+2000] for i in range(0, len(b64), 2000)]
    for idx, chunk in enumerate(chunks):
        if idx == 0:
            ps = f"[IO.File]::WriteAllText('{blob}', '{chunk}')"
        else:
            ps = f"[IO.File]::AppendAllText('{blob}', '{chunk}')"
        run_ps(ps)
    print(f"pcput: pushed {len(chunks)} chunks ({len(b64)} b64 chars)")

    # decode, verify, write
    ps = f"""
        $b = [IO.File]::ReadAllText('{blob}')
        $raw = [Convert]::FromBase64String($b)
        $g = New-Object IO.Compression.GZipStream((New-Object IO.MemoryStream(,$raw)), [IO.Compression.CompressionMode]::Decompress)
        $o = New-Object IO.MemoryStream
        $g.CopyTo($o); $g.Close()
        if ($o.Length -ne {size}) {{
            Remove-Item '{remote}' -Force -ErrorAction SilentlyContinue;
            Remove-Item '{blob}' -Force -ErrorAction SilentlyContinue;
            throw ('transfer corrupt: got ' + $o.Length + ' of {size} bytes')
        }}
        [IO.File]::WriteAllBytes('{remote}', $o.ToArray())
        Remove-Item '{blob}' -Force -ErrorAction SilentlyContinue 'pushed {remote} ' + (Get-Item '{remote}').Length + ' bytes'
    """
    out = run_ps(ps)
    print(out)

    if a.run:
        run_cmd = a.run
        if run_cmd in ("powershell", "pwsh"):
            cmd = f"powershell -NoProfile -File '{remote}'"
        else:
            cmd = f"{run_cmd} '{remote}'"
        ps = f"""$log = '{remote}.out'
& {cmd} *> $log
'rc=' + $LASTEXITCODE
Get-Content $log -Tail 400"""
        out = run_ps(ps)
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
