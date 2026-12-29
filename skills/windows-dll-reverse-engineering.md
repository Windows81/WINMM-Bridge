---
name: windows-dll-reverse-engineering
description: Use this when reverse engineering a Windows DLL or EXE using a proxy DLL for in-process code execution, IDA MCP for disassembly, and x64dbg for memory reads.
metadata:
  provenance: self-improving-skills
  origin: distilled
---

# Windows DLL Reverse Engineering via Proxy Injection

## When this applies

Reverse engineering a Windows application's internals by injecting a proxy DLL to run code in-process, using IDA Pro MCP for disassembly and x64dbg for live memory inspection.

## The technique

### Proxy DLL injection
Build a proxy DLL (e.g. winmm.dll) that forwards all exports to the real DLL (winmm_real.dll) via a .def file. The proxy's DllMain runs in the target process. Use Rust with a build.rs and .def forwarding. DllMain must return 1 (success).

### IDA MCP setup
- Install mrexodia/ida-pro-mcp via pip
- Copy ida_mcp.py and ida_mcp/ package to IDA's plugins directory
- IDA must be open with a database loaded; server auto-starts on port 13337
- Connect via mcpc: `mcpc connect http://127.0.0.1:13337/mcp @ida`
- Disassemble by RVA offset (IDA base is 0): `mcpc @ida tools-call disasm addr:="0xB77590"`

### x64dbg MCP setup
- Install x64dbg-MCP-Server.dp64 plugin
- Config in mcp_config.json (port 9094, bearer token)
- Connect via mcpc with Authorization header

### Dispatch table parsing
Many Windows apps have action dispatch tables: arrays of [length-prefixed string][function pointer] pairs. Walk sequentially: read 1 byte length, read N bytes string, skip 2-byte field, read 8-byte function pointer. IDA base is 0, so offsets map directly.

### Vtable/global tracing pattern
Context menu handlers often follow this pattern:
1. Extract an ID from the object: `[rcx+0x18]+0xA0`
2. Go through a global pointer: `global → deref → +0x10 → object`
3. Call a vtable method: `[object vtable]+offset`
Consecutive vtable slots often correspond to related actions (Clone, Delete, Move).

### Dispatch table and handler reference
Full dispatch table (71+ entries), vtable slot map, global list structure, and all handler decompilations are in `references/dispatch-table.md`.

### Key principle
Offsets are stable across runs (ASLR changes base but not offsets). Always work in offsets, never absolute addresses.

## Gotchas
- IDA MCP only starts when a database is open
- x64dbg must be restarted after plugin installation
- mcpc quoting through pcbridge is unreliable; use Python subprocess with list args
- Anti-debug: many apps scan for 0xCC breakpoints; use ScyllaHide or hardware breakpoints