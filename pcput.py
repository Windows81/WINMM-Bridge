#!/usr/bin/env python3
import argparse, base64, gzip, os, sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import pcrun

PS_ENC = lambda ps: base64.b64encode(ps.encode("utf-16-le")).decode()

def run_ps(ps, timeout=60):
    cmd = "powershell -NoProfile -NonInteractive -EncodedCommand " + PS_ENC(ps)
    return pcrun.run(cmd, timeout)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("-d", "--dest", default=r"C:\Users\USER\Downloads\procmon")
    ap.add_argument("-r", "--run", default="")
    ap.add_argument("-t", "--timeout", type=int, default=60)
    a = ap.parse_args()

    src = a.src
    if not os.path.isfile(src):
        print(f"pcput: no such file: {src}", file=sys.stderr); return 1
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
    run_ps(f"New-Item -ItemType Directory -Force -Path '{dest}' | Out-Null", 30)

    # chunk and push
    chunks = [b64[i:i+2000] for i in range(0, len(b64), 2000)]
    for idx, chunk in enumerate(chunks):
        if idx == 0:
            ps = f"[IO.File]::WriteAllText('{blob}', '{chunk}')"
        else:
            ps = f"[IO.File]::AppendAllText('{blob}', '{chunk}')"
        run_ps(ps, 60)
    print(f"pcput: pushed {len(chunks)} chunks ({len(b64)} b64 chars)")

    # decode, verify, write
    ps = f"""$b = [IO.File]::ReadAllText('{blob}')
$raw = [Convert]::FromBase64String($b)
$g = New-Object IO.Compression.GZipStream((New-Object IO.MemoryStream(,$raw)), [IO.Compression.CompressionMode]::Decompress)
$o = New-Object IO.MemoryStream
$g.CopyTo($o); $g.Close()
if ($o.Length -ne {size}) {{ Remove-Item '{remote}' -Force -ErrorAction SilentlyContinue; Remove-Item '{blob}' -Force -ErrorAction SilentlyContinue; throw ('transfer corrupt: got ' + $o.Length + ' of {size} bytes') }}
[IO.File]::WriteAllBytes('{remote}', $o.ToArray())
Remove-Item '{blob}' -Force -ErrorAction SilentlyContinue
'pushed {remote} ' + (Get-Item '{remote}').Length + ' bytes'"""
    out = run_ps(ps, 60)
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
        out = run_ps(ps, a.timeout)
        print(out)
    return 0

if __name__ == "__main__":
    sys.exit(main())
