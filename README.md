# WINMM.dll command bridge

A small `WINMM.dll` that a portable `mspaint.exe` loads in place of the system
one. The DLL starts a worker thread, dials a TCP listener, and serves one
command per line, returning the captured output as base64.

## Build

```sh
cmake -S . -B build -G "MinGW Makefiles"
cmake --build build
```

The result is `build/WINMM.dll`. It is linked with `-static-libgcc
-static-libstdc++` so the host process does not need the MSYS2 runtime DLLs.

## Protocol

- The host dials the address in `dest.txt`, or the default gateway when that
  file is absent.
- Every request is one base64-encoded command line.
- Every reply is one base64-encoded block: the marker `CAND:mspaint_winmm:`,
  then stdout, then `\n--stderr--\n`, then stderr.
- A command that runs longer than 12 seconds is killed together with the job
  it created, and the reply says `TIMEOUT`.

## Deploy

Put `WINMM.dll` next to `mspaint.exe` and start `mspaint.exe` from that folder.
The DLL creates `.\tmp` for its scratch files, so the working directory must be
writable.
