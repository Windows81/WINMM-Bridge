#!/usr/bin/env python3
import base64, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
PCRUN = os.path.join(HERE, "pcrun.py")

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print("pcinput launch|focus|where|move|click|... args"); return 0
    cmd = sys.argv[1]; args = sys.argv[2:]
    remote = r"C:\Users\USER\Downloads\dlltest\pcinput.ps1"
    b64 = " ".join(base64.b64encode(a.encode()).decode() for a in args)
    if b64:
        cmdline = f"powershell -NoProfile -ExecutionPolicy Bypass -File {remote} {cmd} -B64 {b64}"
    else:
        cmdline = f"powershell -NoProfile -ExecutionPolicy Bypass -File {remote} {cmd}"
    r = subprocess.run([sys.executable, PCRUN, "-t", "30", cmdline],
                       capture_output=True, text=True)
    sys.stdout.write(r.stdout); sys.stderr.write(r.stderr)
    return r.returncode

if __name__ == "__main__":
    sys.exit(main())
