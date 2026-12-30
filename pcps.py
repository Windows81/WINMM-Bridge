#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_ps
# MCP-DESC: Run a PowerShell script on the Windows PC via pcbridge (EncodedCommand wrap)
# MCP-ARG: script string required "PowerShell script or one-liner to execute"
# MCP-ARG: timeout number optional "Timeout in seconds (default 15)"
# MCP-END
import argparse
import base64
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, '/root/opencode-workspace/WINMM-Bridge')
import pcrun


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script", nargs="?")
    ap.add_argument("-f", "--file")
    ap.add_argument("-t", "--timeout", type=int, default=15)
    a = ap.parse_args()

    script = a.script or ""
    if a.file:
        with open(a.file) as f:
            script = f.read()
    if not script.strip():
        print("pcps: no script given", file=sys.stderr)
        return 64

    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    if len(enc) > 7000:
        print("pcps: script too long for one encoded command", file=sys.stderr)
        return 1

    cmd = "powershell -NoProfile -NonInteractive -EncodedCommand " + enc
    try:
        out = pcrun.run(cmd, a.timeout)
        print(out)
        return 0
    except RuntimeError as e:
        print("pcps: " + str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
