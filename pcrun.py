#!/usr/bin/env python3
# pcrun - send one command to the Windows PC through the pcbridge helper and
#         print its output.  Companion to the mspaint.exe/WINMM.dll payload.
#
# The pcbridge daemon connects on 127.0.0.1:2222.
#
# Usage:
#   pcrun "command"                           print text output
#   pcrun -o out.bin "command"                save decoded binary output
#   pcrun -h                                  show this help
#
# -t seconds is accepted for compatibility but ignored: the PC-side DLL caps
# every command at 30 s, so this client waits at most 35 s.
#
# The bridge protocol is one base64 command line in, one base64 reply line out.
import base64
import socket
import sys

HOST = '127.0.0.1'
PORT = 2223


def usage():
    with open(sys.argv[0]) as f:
        for line in f.readlines()[1:]:
            stripped = line.lstrip()
            if stripped.startswith('#'):
                text = stripped[1:].lstrip()
                if text:
                    print(text)
            else:
                break


def main():
    args = sys.argv[1:]
    timeout = 120
    out = None
    cmd = None
    i = 0
    while i < len(args):
        a = args[i]
        if a in ('-h', '--help'):
            usage()
            return 0
        if a == '-t':
            i += 1
            if i >= len(args):
                sys.stderr.write('pcrun: -t needs seconds\n')
                return 64
            try:
                timeout = int(args[i])
            except ValueError:
                sys.stderr.write('pcrun: bad timeout\n')
                return 64
        elif a == '-o':
            i += 1
            if i >= len(args):
                sys.stderr.write('pcrun: -o needs a file\n')
                return 64
            out = args[i]
        elif a in ('-l', '-p'):
            sys.stderr.write('pcrun: option ' + a +
                             ' is not supported by the pcbridge transport\n')
            return 64
        else:
            cmd = a
        i += 1
    if cmd is None:
        sys.stderr.write('pcrun: missing command\n')
        return 64

    buf = b''
    try:
        s = socket.create_connection((HOST, PORT), timeout=5)
        s.settimeout(35)
        s.sendall(base64.b64encode(cmd.encode('utf-8')) + b'\n')
        while not buf.endswith(b'\n') and len(buf) < 16_000_000:
            part = s.recv(65536)
            if not part:
                break
            buf += part
        s.close()
    except Exception as e:
        sys.stderr.write('pcrun: bridge: ' + str(e) + '\n')
        return 64

    reply = buf.decode('utf-8', 'replace').strip()
    if not reply:
        sys.stderr.write('pcrun: no reply from bridge\n')
        return 64
    try:
        data = base64.b64decode(reply, validate=True)
    except Exception:
        sys.stdout.write(reply + '\n')
        return 0

    if data.startswith(b'ERROR:'):
        err = data.decode('utf-8', 'replace').strip()
        sys.stderr.write('pcrun: ' + err + '\n')
        return 64
    if data.startswith(b'CAND:'):
        marker_end = data.find(b':', 5)
        if marker_end != -1:
            data = data[marker_end + 1:]

    if b'\n--stderr--\n' in data:
        data = data.split(b'\n--stderr--\n', 1)[0].strip()

    if out:
        try:
            with open(out, 'wb') as f:
                f.write(data)
        except OSError as e:
            sys.stderr.write('pcrun: write ' + out + ': ' + str(e) + '\n')
            return 64
    else:
        sys.stdout.write(data.decode('utf-8', 'replace'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
