#!/usr/bin/env python3
import base64, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
PCRUN = os.path.join(HERE, "pcrun.py")

def ps_for(action, args):
    if action == "move":
        return f"[M]::SetCursorPos({args[0]},{args[1]})"
    if action == "click":
        s = f"if ({len(args)} -ge 2) {{ [M]::SetCursorPos({args[0]},{args[1]}) }}; "
        return s + "[M]::mouse_event(2,0,0,0,[UIntPtr]::Zero); [M]::mouse_event(4,0,0,0,[UIntPtr]::Zero)"
    if action == "rclick":
        s = (f"if ({len(args)} -ge 2) {{ [M]::SetCursorPos({args[0]},{args[1]}) }}; "
             if args else "")
        return s + "[M]::mouse_event(8,0,0,0,[UIntPtr]::Zero); [M]::mouse_event(16,0,0,0,[UIntPtr]::Zero)"
    if action == "drag":
        return (f"[M]::SetCursorPos({args[0]},{args[1]}); [M]::mouse_event(2,0,0,0,[UIntPtr]::Zero); "
                f"[M]::SetCursorPos({args[2]},{args[3]}); [M]::mouse_event(4,0,0,0,[UIntPtr]::Zero)")
    if action in ("type", "key"):
        t = args[0].replace("'", "''")
        return f"$w=New-Object -ComObject WScript.Shell; $w.SendKeys('{t}')"
    if action == "where":
        return "Add-Type -AssemblyName System.Windows.Forms; [Windows.Forms.Cursor]::Position | ConvertTo-Json -Compress"
    if action == "launch":
        return f"Start-Process '{args[0].replace(chr(39), chr(39)*2)}'"
    if action == "focus":
        return f"(New-Object -ComObject WScript.Shell).AppActivate('{args[0].replace(chr(39), chr(39)*2)}')"
    return ""

PREAMBLE = ("Add-Type @\"\nusing System; using System.Runtime.InteropServices;\n"
            "public class M {\n"
            "  [DllImport(\"user32.dll\")] public static extern bool SetCursorPos(int x,int y);\n"
            "  [DllImport(\"user32.dll\")] public static extern void mouse_event(uint f,int x,int y,uint d,UIntPtr e);\n"
            "}\n\"@\n")

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print("pcinput move X Y | click [X Y] | type 'text' | key '{ENTER}' | where"); return 0
    action = sys.argv[1]; args = sys.argv[2:]
    if action not in ("launch","focus","where","move","click","dclick","rclick","drag","key","type"):
        print(f"pcinput: unknown {action}", file=sys.stderr); return 64
    if action == "dclick":
        body = (f"if ({len(args)} -ge 2) {{ [M]::SetCursorPos({args[0]},{args[1]}) }}; "
                "[M]::mouse_event(2,0,0,0,[UIntPtr]::Zero); [M]::mouse_event(4,0,0,0,[UIntPtr]::Zero); "
                "Start-Sleep -m 80; [M]::mouse_event(2,0,0,0,[UIntPtr]::Zero); [M]::mouse_event(4,0,0,0,[UIntPtr]::Zero)")
    else:
        body = ps_for(action, args)
    script = PREAMBLE + body
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    r = __import__("subprocess").run([sys.executable, PCRUN, "-t", "30",
                                     "powershell -NoProfile -NonInteractive -EncodedCommand " + enc],
                                     capture_output=True, text=True)
    sys.stdout.write(r.stdout); sys.stderr.write(r.stderr)
    return r.returncode

if __name__ == "__main__":
    sys.exit(main())
