---
name: Windows Host
description: Load before doing anything on the Windows PC (DESKTOP-0676767) — running commands over pcps/pcput/pcrun, the PC bridge (pcbridge) command channel, finding installed software, and the "not on PATH does not mean not installed" rule that mitmproxy taught the hard way.
---

# Windows host — Proteus (`DESKTOP-0676767` — Greek sea-god who changes shape; portable boot drive inhabiting different machines)

The PC on the other end of the USB tether. Facts here are about the machine,
not about any one exploit.

| Fact | Value |
|---|---|
| Name | `DESKTOP-0676767` |
| User | `USER` |
| Address over RNDIS | **legacy** — `pcaddr` now reports 127.0.0.1 (no USB/RNDIS dependency); the bridge uses localhost:2223 |
| Shell | `pcps` (PowerShell) and `pcput` (push file, run it); both resolve the host with **`pcaddr pc`** — a helper that reads the phone's address from `rndis0` and the PC's from the kernel neighbour table. Never hardcode an RNDIS address again |
| Python | `C:\Program Files\PyManager\python.exe` (a real exe, not a Store alias) |

## Installed programs (verified 2026-12-08 via pcrun)

| Program | Version | Location | Notes |
|---|---|---|---|
| Python | 3.14.8 | `C:\Program Files\PyManager\python.exe` | Real exe, not Store alias |
| PyTorch | 2.15.0+cu132 | pip (system) | CUDA 13.2, RTX 3090 |
| transformers | 5.22.2 | pip (system) | Hugging Face |
| huggingface_hub | 2.4.0 | pip (system) | |
| onnxruntime | 1.31.1 | pip (system) | |
| silero-vad | 6.2.3 | pip (system) | Voice activity detection |
| kokoro | 0.7.16 | pip (system) | TTS (import may fail) |
| PyAudio | 0.2.14 | pip (system) | |
| soundfile | 0.14.0 | pip (system) | |
| sounddevice | 0.5.5 | pip (system) | |
| ffmpeg | (via ffmpeg-python) | pip (system) | |
| nvidia-smi | 591.44 | system | CUDA 13.1, RTX 3090 24GB |
| VSCodium | latest | `C:\Program Files\VSCodium` | Code editor |
| VLC | latest | `C:\Program Files\VideoLAN\VLC` | Media player |
| Thorium | latest | `C:\Users\USER\AppData\Local\Thorium\Application\thorium.exe` | Browser (in AppData, not Program Files) |
| komorebi | latest | `~\.cargo\bin\komorebi.exe` | Window manager |
| MS Paint | system | `C:\Windows\System32\mspaint.exe` | Used for pcbridge payload |

**Not installed:** diffusers, whisper, faster-whisper, TTS (Coqui), bark, piper, stable-diffusion.

## Absence from PATH does not mean absence from the machine

This cost a wrong answer already. `Get-Command mitmproxy`, `py -m pip show
mitmproxy`, and a scan of `uv`/`pipx`/MSYS2 all said no — and mitmproxy was
installed the whole time, at `C:\Program Files\mitmproxy`, launched by a Start
Menu shortcut.

Modern Windows installers ship **self-contained bundles**: their own Python,
their own `bin\`, and a shortcut that points at `powershell.exe -File
C:\Program Files\<vendor>\run.ps1 <tool>`. Nothing lands on `PATH`, nothing is
importable by the system Python, and `Get-Command` will confidently say it is
missing.

Before declaring any program absent on this PC, check, in this order:

1. **Start Menu shortcuts, both scopes** — the target path is the answer:
   ```powershell
   $sh = New-Object -ComObject WScript.Shell
   Get-ChildItem 'C:\ProgramData\Microsoft\Windows\Start Menu\Programs',
                 "$env:APPDATA\Microsoft\Windows\Start Menu\Programs" -Recurse -Filter *.lnk |
     ForEach-Object { $s = $sh.CreateShortcut($_.FullName); "$($_.Name) -> $($s.TargetPath) $($s.Arguments)" }
   ```
2. **`C:\Program Files` and `C:\Program Files (x86)`**, one folder per product.
3. **The vendor's launcher** (`run.ps1`, `*.cmd`) — read it; it names the real
   executable, usually `<install>\bin\<tool>.exe`.

Only after those three come up empty is "not installed" a fair conclusion.

### Case: mitmproxy

| Field | Value |
|---|---|
| Install | `C:\Program Files\mitmproxy` |
| Executables | `bin\mitmproxy.exe`, `bin\mitmdump.exe`, `bin\mitmweb.exe` |
| Version | 12.2.3, bundled Python 3.14.4, OpenSSL 3.5.5 |
| Launcher | `run.ps1 <tool>`, called by the Start Menu shortcut |

It runs fine with arguments of your own; `run.ps1` exists only to open a
console window. For a background capture, call `bin\mitmdump.exe` directly.

Raw TCP proxying for a self-to-self VNC capture:

```powershell
mitmdump.exe -q --mode reverse:tcp://127.0.0.1:5900 --listen-port 5901 -s capture.py
```

## Running something that must outlive the call

`Start-Process` with redirection has failed here with
`ParameterArgumentValidationError`. `Invoke-CimMethod Win32_Process Create` is
the reliable detach, and it takes the whole command line as one string:

```powershell
$cmd = 'cmd /c ""C:\path\tool.exe" args > C:\path\out.txt 2> C:\path\err.txt"'
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd}
```

Then verify by effect (`Get-NetTCPConnection -LocalPort N -State Listen`), not by
the return value.

## Dictation pad on the Windows PC

The pad, end to end, is a four-hop chain across the phone and the PC. Each
hop must be verified in order — a failure further down the chain cannot see
ahead of it:

1. **Phone-side pad** — `node /usr/local/lib/dictate/mcp.mjs` must serve
   `http://127.0.0.1:8791/`. After a phone reboot or any `dictate restart`,
   the pad often comes back dead or stuck; `dictate start` is the recovery.
   (This MCP is usually tied to OpenCode's lifetime; a phone reboot or
   OpenCode stop can orphan it.)
2. **Phone-side relay** — `/usr/local/bin/pcdict` must be running on the
   phone, binding `rndis0:8792` and forwarding to `127.0.0.1:8791`.
   `pcdict` in the foreground blocks forever — that is its job; start it with
   the harness background mechanism (`background: true`), never inline `&`. Before re-starting, kill orphan forwarders by finding
   the listener with `ss -ltnp | grep 8792`, verifying `/proc/<pid>/cmdline`,
   then `kill <pid>`; never `pkill -f` (self-match wedges the PTY). After the PC reboots, the phone-side relay may keep the pid
   alive but hold a socket bound to a vanished interface (seen as
   `0.0.0.0%if33:8792` after `rndis0` re-enumerates); those sockets are dead.
   Look for `%if` + every number; verify the PID via `/proc/<pid>/cmdline`, then `kill <pid>`, restart `pcdict`.
3. **PC-side `fwd.py`** — listens on `127.0.0.1:8792` and forwards to the phone.
   Launched via `C:\Users\USER\Downloads\dlltest\pad.ps1`, which resolves
   the phone's IP by scanning the NDIS-style adapter's `NextHop`.
4. **Thorium** — opens a tab to `http://127.0.0.1:8792/`. The pad runs on
   `127.0.0.1:8792` solely so Thorium treats it as a secure origin for
   `getUserMedia`.

### Cold start / "nothing works" troubleshooting tree

Always go in order:

1. `dictate status` — is the phone pad up? If not, `dictate start`.
2. `ss -tnlp | grep 8791` — pad listening?
3. `ss -tnlp | grep 8792` — phone relay listening on `%rndis0`, or on a stale
   `%ifN`? Stale: find the listener with `ss -ltnp | grep 8792`, verify
   `/proc/<pid>/cmdline`, then `kill <pid>`; never `pkill -f` (self-match
   wedges the PTY). Restart `pcdict` via the harness background mechanism
   (no timeout), not with an inline `nohup ... &`.
4. `pcaddr pc` and `pcaddr phone` — does the shell still answer?
   `pcps -t 4 hostname` — must return `DESKTOP-0676767`.
   `pcps` refused = PC's reverse shell is dead after reboot → `PC_GADGET=g6 pcrecover`.
5. `pcps -t 6 'Get-NetTCPConnection -LocalPort 8792 -State Listen'` — PC-side forwarder up?
   Empty = re-run `pad.ps1` (`pcput /root/opencode-workspace/pad/pad.ps1 -d 'C:\Users\USER\Downloads\dlltest' -r powershell -t 30`).
6. `pcps -t 6 '(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8792/api/status -TimeoutSec 5).Content'`
   — must return JSON. If it times out, the relay end-to-end failed.
7. `pcshot` — see what the PC is actually showing.
   The tab may have reloaded to failure; force reload or open a new tab to
   `http://127.0.0.1:8792/?mic=Communications%20-%20Jack%20Mic%20(4-%20Realtek(R)%20Audio)`.

### What broke (2026-11-11)

- The MCP child serving the phone pad (pid 19666, Feb-build of the same
  `mcp.mjs`) was killed and not auto-respawned by OpenCode; tool calls into
  OpenCode would silently mismatch the port.
- The pad page served stale history (`?ts=` buster with `no-store` worked,
  but the `#title` read had been stale for a day).
- `pad.ps1` originally launched Thorium with `--app=URL`. Thorium, like
  Chrome, is a **single-profile singleton**: an already-open Thorium window
  owns the app; `--app=URL` then routes into the *existing* process and does
  not create a new window with the page's `Dictate` title restored. The
  `Find-PadWindow` PowerShell routine polled for a window titled exactly
  `Dictate` for 25 s; saw none; exhausted the deadline; **killed the forwarder**
  (`fwd.py`) and returned.
- After rebooting the PC, the phone-side relay kept running but held a socket
  bound to the now-gone interface (`%if33:8792`). `pcps` refused because the
  PC reverse-shell wasn't listening; restoring it is `pcrecover`, not
  blind retry.

### How the script is now written

`pad.ps1` does three things only:

1. Resolve phone IP via the NDIS adapter's `NextHop`.
2. Start `fwd.py` hidden, log pid to `%TEMP%\padwrap.log`.
3. `Start-Process $Thor -ArgumentList $url` — a **normal Thorium tab**, no
   `--app=`, no window polling, no kill-on-close.

The forwarder is deliberately **kept running** after the script returns.
Chromium still works; the pad keeps delivering mic input to the chain.

### Verify by effect, not by return code

- `dictate status` on the phone: `running on port 8791` is the answer.
- `ss -tnlp | grep -E '8791|8792'` shows the phone listeners.
- `pcps -t 6 'Get-NetTCPConnection -LocalPort 8792 -State Listen'` shows the
  PC-side forwarder listening. `LocalPort` in the Non-Listening state means
  `fwd.py` died.
- `pcps -t 6 'Get-NetTCPConnection -LocalPort 8792'` every few seconds tells
  you whether anything is actually streaming through the hop. A completed hop
  shows `Established`.

### Common false-positives

- **"pad.ps1 started, Thorium opened, but nothing works."** Almost always
  the forwarder didn't survive. Check `Get-NetTCPConnection -LocalPort 8792`;
  if it's empty, `fwd.py` exited with an error — tail `%TEMP%\padwrap.log` to
  see the trace.
- **"Ran `dictate restart`, but `dictate start` reports it."** Stale MCP child
  of an earlier OpenCode service never respawned; `dictate status` is your
  friend. Beats guessing PID.
- **"pcdict hangs forever."** It's not hung, it's blocking on purpose.
  Start it with the harness background mechanism (`background: true`), never inline `&`, instead of killing it.
- **"The relay listens on `%if33` and everything timed-out."** The interface
  was removed (USB gadget re-enumerate). Find the pid with `ss -ltnp | grep
  8792`, verify `/proc/<pid>/cmdline`, then `kill <pid>`; never `pkill -f`
  (self-match wedges the PTY). Re-run `pcdict` via the harness background
  mechanism; the new socket binds the live interface.
- **"PC responded to pings, pcps timed out."** PC reverse shell died at the
  reboot. Use `PC_GADGET=g6 pcrecover` — that's the exact recipe for it.

## Quoting and limits of the channel itself (2026-11-13)

**`cmd.exe /c` quoting breaks `-File script.ps1 -Arg 'value'`.** The PC peer
runs every command through `cmd.exe /c`, which passes single quotes through
*literally*. For `-Command "..."` strings it works out (the inner string is
re-parsed by PowerShell, single quotes are literals and are stripped as such).
But for `-File script.ps1 -Arg 'value'` the script binds `$Arg` to the string
**including** the quote characters, and a `Start-Process $Arg` then dies with
"The system cannot find the file specified". Fix in the script, not at the
call site: `$Arg = $Arg.Trim("'", '"', ' ')` — survives any future caller.
This was the root cause of the OpenCode window never opening from
`pcopencode` (2026-11-13); the fix is in `pocopencode.ps1`.

**`[ordered]@{}` is an OrderedDictionary.** Its int indexer is *position*, not
*key*: `$map[intKey]` throws OutOfRangeException ("Parameter name: index").
Use a plain `@{}` for int-keyed maps (or use string keys). This ate
`pcproxy.ps1 -Action add` silently on 2026-11-13.

**Never run recursive scans over the user profile through pcrun/pcps.** A
`Get-ChildItem C:\Users\USER -Recurse` saturated the 2006 channel for ~10
minutes while 4444 stayed up (2026-11-13). Target specific paths; if breadth
is genuinely needed, enumerate a narrow directory first.

**The 12 s command kill and the phone's wait must not be equal.** The shim
(`WINMM.dll`) terminates a command after 12 s and only then sends `TIMEOUT`.
`pcbridge` used to wait exactly 12 s for that reply, so the phone gave up first,
cleared its helper slot without closing the socket, and the PC side stayed
connected but unreachable until mspaint restarted. `pcbridge` now waits 30 s and
closes the abandoned socket, which is what makes the shim reconnect
(2026-12-04).

**A timed-out command leaves its grandchildren alive.** `TerminateProcess` on
`cmd.exe` does not kill `ping.exe` or anything else the command started; the
orphan keeps running for its full duration. A job object with
`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` is the fix, not yet in the shim.

## Code sync between phone and PC (user rule, 2026-12-20)

When the user says they modified, refactored, or updated code, assume the
changes were made on the PC, not on the phone. The PC is the primary
development machine; the phone is the controller. Pull changes from the PC
with `pcget` or `pcrun` before assuming the phone copy is current.

If the user says "I just refactored X" or "I changed Y", the phone-side copy
is stale until explicitly synced. Always pull from the PC before building or
deploying.

pcbridge is the two-way command bridge that powers `pcps`, `pcrun`, `pcput` and the
rest of the `pc-` tooling. The phone runs the daemon; the PC runs `mspaint.exe`
with a `WINMM.dll` payload that dials back to the phone.

| Component | Location | Port |
|---|---|---|
| Phone daemon | `/root/opencode-workspace/WINMM-Bridge/pcbridge.py` | helper 2222, CLI 2223 |
| Python clients | `/root/opencode-workspace/WINMM-Bridge/pcrun.py`, `pcget.py`, `pcput.py`, `pcinput.py`, `pcshot.py`, `pcaddr.py`, `pcrecv.py`, `gen_payload.py` | all use 127.0.0.1:2223, no RNDIS |
| PC payload | `WINMM.dll` next to `mspaint.exe` | connects outbound to phone:2222 |
| MCP tools | `pcbridge_start`, `pcbridge_stop`, `pcbridge_status`, `pcbridge_run` | — |

Start the phone daemon with `pcbridge start` (or the `pcbridge_start` MCP tool).
The PC side starts when `mspaint.exe` runs from the folder containing `WINMM.dll`.
Verify with `pcbridge_status` — the probe must return `DESKTOP-0676767`.

The DLL reads `dest.txt` next to `mspaint.exe` for the phone's IP; if absent
it falls back to the default gateway. Commands are split with shlex and executed
directly (no cmd.exe), so use full binary names. Output is returned as
`CAND:mspaint_winmm:` + stdout + `--stderr--` + stderr.

The DLL caps each command at 30 seconds. `pcbridge` waits 30 seconds for the
reply. Long-running commands must be launched detached (see `pclong`).

## pc- prefix rule (2026-11-13)

**Every command that connects to the PC carries the `pc` prefix.** This is a
hard rule, not a suggestion — the prefix marks a distinct class of tooling:
commands that dial or get dialed over the USB RNDIS link, or that exist only to
drive the PC. `pcput`, `pcget`, `pcedit`, `pcrecv`, `pchub`, `pcdict`,
`pcopencode`, `pcshot`, `pcrun`, `pcps`, `pcaddr`, `pcdict-sync`, `pcrecover` —
all of them. Any new tool in this lane gets the prefix without asking; any tool
that doesn't belong here doesn't get it. Internal engines still follow it
(`pchub.ps1`, `pcedit`'s embedded child daemon).

## PC-side file watch & push from this PC (2026-11-13)

- **BOM-less UTF-8 is read as Windows-1252 by PowerShell 5.1.** An em dash
  (`E2 80 94`) decodes as `â€"` — and `0x94` IS a right double quote — silently
  swallowing the rest of the string and causing unterminated-string parse
  errors. Keep PC-bound scripts pure ASCII; no em dashes, no curly quotes.
- **Raw %TEMP% overflows a FileSystemWatcher's 4 KiB buffer in seconds**;
  events drop silently with no exception. Raise `InternalBufferSize` (256 KiB+)
  AND watch a dedicated quiet subdirectory
  (`Temp\pcedit-watch\`), never the raw %TEMP% root.
- **`"$env:TEMP\foo"` is one env-var name, not a path.** PowerShell
  concatenates with `'` quotes: `Write-Output ($env:TEMP + '\foo')`. A bare
  `$env:TEMP\foo` evaluates to empty string with no output — watch for it when
  a grep for a drive letter prints nothing and the variable stays empty.
- Verify PC file-watch layers by: start watchdog → two spaced saves (sleep 4+)
  → PC log lists events → phone sha matches PC. If only one of the two events
  shows anything, suspect buffer overflow first.

## Safe directory listing (avoiding truncation) (user rule, 2026-12-05)

PC listings through `pcps` get truncated by the bridge's output cap, so a
`Get-ChildItem` over a folder with many entries silently drops items (the
`egec540` folder was missed this way on 2026-12-05). Safe methods:

- Filter first: `Get-ChildItem -Path <dir> -Filter "egec*" -Name` or
  `-Filter "*.v"` — never list a whole folder when a pattern will do.
- If breadth is genuinely needed, write to a file and read it in chunks:
  `Get-ChildItem <dir> | Out-File C:\\Users\\USER\\Downloads\\listing.txt`
  then `pclong --read C:\\Users\\USER\\Downloads\\listing.txt`.
- Verify a specific path with `Test-Path` before assuming it is absent — a
  missing entry in a truncated listing is not proof of absence.
- Prefer `Get-ChildItem -Name` over the full object form to keep output small.

## PC file round-trip (user rule, 2026-12-05)

When the user asks to modify a file on the PC, the file must end up back in its
original place on the PC. Pulling it to the phone, editing it locally, and
forgetting the push is the failure mode this rule exists to stop.

- Pull with `pcget`, edit, then push back with `pcput` (or `pcedit`) in the
  same task — never leave the edited copy only on the phone.
- Verify the push landed: re-read the file on the PC (`pcps 'Get-Content ...'`
  or `pcget` back) and confirm the change is there.
- If the push fails or is interrupted, say so and retry; do not claim the edit
  is done while the PC copy is still the old one.

## Do not

- Do not report software as missing from `Get-Command` alone.
- Do not launch a self-contained tool by its Start Menu shortcut when you need
  arguments: the shortcut opens a window and passes only the tool name.
- Do not trust `pad.ps1`'s self-reported `pid` output; always verify the
  forwarder is actually listening on `127.0.0.1:8792` on the PC side.

# Moved from working-style.md

## Windows file placement

- Files I write on a Windows host (scratch scripts, logs, payloads, probes) go in
  **`%TEMP%`** (`%LOCALAPPDATA%\Temp`), not in `Downloads` or `Documents`.
- Exception: when we are working on a project together on **DESKTOP-0676767**,
  keep the files in **`C:\Users\USER\Projects`** — that folder is the project
  home there.
- Installed utilities meant to outlive the session are still installed to a
  durable path (e.g. `C:\ProgramData\<name>`), not to `%TEMP%`.


## PC work means PC eyes and ears (user rule, 2026-11-18)

When the user asks for something on the Windows PC, assume the PC is part of the agent's sensory surface as well as the phone: the PC's screen and speakers can show and play the result, and reading them back is part of verification. For "speak to me", play audio on the PC if the request is about the PC; for "show me", put the image or window on the PC screen. Use the PC shell to confirm what actually happened rather than assuming the phone-side command was enough.


## If the PC is unbooted/rebooted/off, kill your own PC state (logged 2026-11-13)

When the user tells you the PC is unbooted/rebooted/asleep/off (or you notice it by pcrun/pcps failing), do not just note it — kill the PC-side state you left behind on your own initiative, before the next task:

- **Kill the stale PC processes I made:** list candidates with `ps -eo pid,args | grep -E '[p]c(dict|opencode|oc|ps|run|addr|put|get|shot|hub|note|recover|recv)'`, verify each candidate via `/proc/<pid>/cmdline`, then `kill <pid>` only those. Never `pkill -f` — that pattern matches the invoking shell and wedges the harness PTY. These are `pcdict`, `pcopencode`, `pcoc`, `pcrecover`, `pcps`, `pcrun`, `pcaddr`, `pcdict-sync`, `pcnote`, `pc shot`, `pcput`, any future ones. If a PC reboots, these all came from a boot that no longer exists; leaving them running just pollutes the next boot against a PC that never sent those packets again. Specifically examples you've already seen: `pcdict` (the dictation forwarder on rndis0:8792), `pcopencode` (the opencode-web forwarder).
- PC-side `fwd.py` and the Thorium tabs from your own earlier runs all died with the PC session; nothing to kill here.
- Phone-side `adb connect` entries and any `exec pcdict`/`exec pcopencode` background shells I started stay stale against the new boot — kill them too.
- MacroDroid/other background things the user installed: leave alone.

Gate: silent no-op kills are fine; loud kills (killing the user's own files/tools/macrodroyd) ask first. Only kill PIDs you verified — they are debris I made, not user artifacts.

Then re-verify with `pcps -t 4 'hostname'` / `pcaddr pc` before any PC task: to avoid working on assumptions about a fresh boot.


## Long-running PC commands go to files (user rule, 2026-11-24)
The PC-side DLL caps a command at 30 seconds and `pcrun` waits at most 35, so anything that runs longer must be launched detached with stdout and stderr redirected to files on the PC, then read back with short commands.

- Use `pclong "command"` to start it; it prints `OUT=`, `ERR=` and `PID=` paths.
- Read the result with `pclong --read <OUT path>` and check `pclong --status <PID>`; never hold a single bridge request open waiting for a long job.
