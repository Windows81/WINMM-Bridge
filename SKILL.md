---
name: Windows Host
description: Load before doing anything on the Windows PC (DESKTOP-0676767) — running commands over pcps/pcput/pcrun, the PC bridge (pcbridge) command channel, finding installed software, and the "not on PATH does not mean not installed" rule that mitmproxy taught the hard way.
---

# Windows host (portable)

Facts here are about the our primary Windows system.

| Fact | Value |
|---|---|
| Name | `DESKTOP-0676767` |
| User | `USER` |
| Python | `C:\Program Files\PyManager\python.exe` (a real exe, not a Store alias) |

## Installed programs on `DESKTOP-0676767` (verified 2026-12-08 via pcrun)

| Program | Version | Location | Notes |
|---|---|---|---|
| Python | 3.14.8 | `C:\Program Files\PyManager\python.exe` | Real exe, not Store alias |
| PyTorch | 2.15.0+cu132 | pip (system) | varies, e.g. CUDA 13.2, RTX 3090 |
| transformers | 5.22.2 | pip (system) | Hugging Face |
| PyAudio | 0.2.14 | pip (system) | |
| soundfile | 0.14.0 | pip (system) | |
| sounddevice | 0.5.5 | pip (system) | |
| ffmpeg | (via ffmpeg-python) | pip (system) | |
| nvidia-smi | 591.44 | system | varies, e.g. CUDA 13.1, RTX 3090 24GB |
| VSCodium | latest | `C:\Program Files\VSCodium` | Code editor |
| VLC | latest | `C:\Program Files\VideoLAN\VLC` | Media player |
| Thorium | latest | `C:\Users\USER\AppData\Local\Thorium\Application\thorium.exe` | Browser (in AppData, not Program Files) |
| komorebi | latest | `C:\Users\USER\.cargo\bin\komorebi.exe` | Window manager |
| MS Paint | system | `C:\Users\USER\Projects\sideload\target\debug\mspaint.exe` | Used for pcbridge payload |

## MCP tool shape

Use `./pcbridge-mcp.mjs` for MCP over stdio.

| Component | Location | Port |
|---|---|---|
| Phone daemon | `./pcbridge.py` | helper 2222, CLI 2223 |
| Python clients | `./pcrun.py`, `pcget.py`, `pcput.py`, `pcinput.py`, `pcshot.py`, `pcaddr.py`, `pcrecv.py`, `gen_payload.py` | all use 127.0.0.1:2223, no RNDIS |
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

## PC work means PC eyes and ears (user rule, 2026-11-18)

When the user asks for something on the Windows PC, assume the PC is part of the agent's sensory surface as well as the phone: the PC's screen and speakers can show and play the result, and reading them back is part of verification. For "speak to me", play audio on the PC if the request is about the PC; for "show me", put the image or window on the PC screen or using its web browser. Use the PC shell to confirm what actually happened rather than assuming the phone-side command was enough.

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

```
powershell.exe Start-Process -NoNewWindow "tool.exe" ...args
```

Note that output is ignored unless you manually pipe it.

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


## If the PC is unbooted/rebooted/off, kill your own PC state (logged 2026-11-13)

When the user tells you the PC is unbooted/rebooted/asleep/off (or you notice it by pcrun/pcps failing), do not just note it — kill the PC-side state you left behind on your own initiative, before the next task:

- **Kill the stale PC processes I made:** list candidates with `ps -eo pid,args | grep -E '[p]c(dict|opencode|oc|ps|run|addr|put|get|shot|hub|note|recover|recv)'`, verify each candidate via `/proc/<pid>/cmdline`, then `kill <pid>` only those. Never `pkill -f` — that pattern matches the invoking shell and wedges the harness PTY. These are `pcdict`, `pcopencode`, `pcoc`, `pcrecover`, `pcps`, `pcrun`, `pcaddr`, `pcdict-sync`, `pcnote`, `pc shot`, `pcput`, any future ones. If a PC reboots, these all came from a boot that no longer exists; leaving them running just pollutes the next boot against a PC that never sent those packets again. Specifically examples you've already seen: `pcdict` (the dictation forwarder on rndis0:8792), `pcopencode` (the opencode-web forwarder).
- PC-side `fwd.py` and the Thorium tabs from your own earlier runs all died with the PC session; nothing to kill here.
- Phone-side `adb connect` entries and any `exec pcdict`/`exec pcopencode` background shells I started stay stale against the new boot — kill them too.
- MacroDroid/other background things the user installed: leave alone.

Gate: silent no-op kills are fine; loud kills (killing the user's own files/tools/macrodroyd) ask first. Only kill PIDs you verified — they are debris I made, not user artifacts.

Then re-verify with `pcps -t 4 'hostname'` / `pcaddr pc` before any PC task: to avoid working on assumptions about a fresh boot.
