#!/usr/bin/env python3
import pcrun
import argparse
import base64
import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
PS = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
      "$b=[Windows.Forms.Screen]::PrimaryScreen.Bounds;"
      "$bmp=New-Object Drawing.Bitmap $b.Width,$b.Height;"
      "$g=[Drawing.Graphics]::FromImage($bmp);"
      "$g.CopyFromScreen($b.Location,[Drawing.Point]::Empty,$b.Size);"
      "$ms=New-Object IO.MemoryStream;"
      "$bmp.Save($ms,[Drawing.Imaging.ImageFormat]::Png);"
      "[Convert]::ToBase64String($ms.ToArray())")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out")
    ap.add_argument("-t", "--timeout", type=int, default=45)
    ap.add_argument("--probe", action="store_true")
    a = ap.parse_args()
    out = a.out or os.path.join(
        "/tmp/opencode/pcshot", time.strftime("pc-%Y%m%d-%H%M%S.png"))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if a.probe:
        try:
            print(pcrun.run("hostname", a.timeout))
        except RuntimeError as e:
            sys.stderr.write("pcshot: " + str(e) + "\n")
            return 1
        return 0
    enc = base64.b64encode(PS.encode("utf-16-le")).decode()
    try:
        text = pcrun.run(
            "powershell -NoProfile -NonInteractive -EncodedCommand " + enc, a.timeout)
    except RuntimeError as e:
        sys.stderr.write("pcshot: " + str(e) + "\n")
        return 1
    try:
        blob = base64.b64decode(text, validate=True)
    except Exception:
        sys.stderr.write("pcshot: bad base64\n")
        return 1
    if not blob.startswith(PNG_MAGIC):
        sys.stderr.write("pcshot: not a PNG\n")
        return 1
    open(out, "wb").write(blob)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
