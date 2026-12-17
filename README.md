# WINMM.dll Command Bridge

**Run a reverse shell on your own Windows PC using another device which has Bash and Python.**

Releases include a small `WINMM.dll` that a portable `mspaint.exe` loads in place of the system one.

The DLL starts a worker thread, dials a TCP listener, and serves one command per line, returning the captured output as base64.

## Build `WINMM.dll`

```sh
cargo build
```

The result is `target/debug/WINMM.dll`.

## Protocol

- The host dials the address in `dest.txt`, or the default gateway when that
  file is absent.
- Every request is one base64-encoded command line.
- Every reply is one base64-encoded block: the marker `CAND:mspaint_winmm:`,
  then stdout, then `\n--stderr--\n`, then stderr.

## Deploy

1. Execute `pcbridge` to run a server on the guest device.
2. On the Windows PC (host), put `WINMM.dll` next to `mspaint.exe` and start `mspaint.exe` from that folder.

The DLL creates `./tmp` for its scratch files, so the working directory must be writable.
