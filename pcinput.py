#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_input
# MCP-DESC: Send mouse/keyboard input to the Windows PC
# MCP-ARG: action string required "Action: move or click"
# MCP-ARG: x string optional "X coordinate"
# MCP-ARG: y string optional "Y coordinate"
# MCP-END
import pcrun
import base64
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

PREAMBLE = """Add-Type @"
using System;
using System.Runtime.InteropServices;
public class M {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int x, int y, uint d, UIntPtr e);
}
"@
"""


def ps_for(action: str, args: list[str]) -> str | None:
    if action == "move":
        return f"[M]::SetCursorPos({args[0]}, {args[1]})"

    if action == "click":
        return '\n'.join([
            f"if ({len(args)} -ge 2) {{ [M]::SetCursorPos({args[0]}, {args[1]}) }};",
            "[M]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero);",
            "[M]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero);",
        ])

    if action == "rclick":
        return '\n'.join([
            f"if ({len(args)} -ge 2) {{ [M]::SetCursorPos({args[0]}, {args[1]}) }}; " if args else "",
            "[M]::mouse_event(8, 0, 0, 0, [UIntPtr]::Zero); [M]::mouse_event(16, 0, 0, 0, [UIntPtr]::Zero)",
        ])

    if action == "drag":
        return '\n'.join([
            f"[M]::SetCursorPos({args[0]}, {args[1]});",
            f"[M]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero);",
            f"[M]::SetCursorPos({args[2]}, {args[3]});",
            f"[M]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero);",
        ])

    if action in ("type", "key"):
        t = args[0].replace("'", "''")
        return ''.join([
            f"$w = New-Object -ComObject WScript.Shell;",
            f"$w.SendKeys('{t}')",
        ])

    if action == "where":
        return '\n'.join([
            "Add-Type -AssemblyName System.Windows.Forms;",
            "[Windows.Forms.Cursor]::Position | ConvertTo-Json -Compress"
        ])

    if action == "launch":
        t = args[0].replace("'", "''")
        return f"Start-Process '{t}'"

    if action == "focus":
        return f"(New-Object -ComObject WScript.Shell).AppActivate('{args[0].replace(chr(39), chr(39) * 2)}')"

    if action == "dclick":
        return '\n'.join([
            f"if ({len(args)} -ge 2) {{ [M]::SetCursorPos({args[0]}, {args[1]}) }};",
            "[M]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero);",
            "[M]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero);",
            "Start-Sleep -m 80;",
            "[M]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero);",
            "[M]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)"
        ])


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(
            "pcinput move X Y | click [X Y] | type 'text' | key '{ENTER}' | where"
        )
        return 0
    _, action, *args = sys.argv

    body = ps_for(action, args)
    if body is None:
        print(f"pcinput: unknown {action}", file=sys.stderr)
        return 64

    script = PREAMBLE + body
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    try:
        out = pcrun.run(
            f"powershell -NoProfile -NonInteractive -EncodedCommand {enc}",
        )
    except RuntimeError as e:
        sys.stderr.write("pcinput: " + str(e) + "\n")
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
