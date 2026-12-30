#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_dirs
# MCP-DESC: List directories on the Windows PC
# MCP-ARG: path string optional "Directory path to list (default C:\\)"
# MCP-ARG: filter string optional "Filter pattern (e.g. *.txt)"
# MCP-END
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, '/root/opencode-workspace/WINMM-Bridge')
import pcrun


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default="C:\\")
    ap.add_argument("-f", "--filter", default="")
    a = ap.parse_args()

    if a.filter:
        ps = f"Get-ChildItem -Path '{a.path}' -Directory -Filter '{a.filter}' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName"
    else:
        ps = f"Get-ChildItem -Path '{a.path}' -Directory -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName"
    cmd = "powershell -NoProfile -NonInteractive -Command \"" + ps + "\""
    try:
        out = pcrun.run(cmd)
        print(out)
        return 0
    except RuntimeError as e:
        print("pcdirs: " + str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
