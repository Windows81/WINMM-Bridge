---
name: mcp-client-connect-ida-x64dbg
description: Use this when connecting a CLI MCP client (mcpc) to IDA Pro or x64dbg MCP servers on a Windows PC over pcbridge, including bearer token retrieval and endpoint paths.
metadata:
  provenance: self-improving-skills
  origin: distilled
---

# MCP Client Connection to IDA Pro and x64dbg

## When this applies

Connecting a command-line MCP client (`mcpc`) to reverse engineering tools (IDA Pro MCP, x64dbg MCP) running on a Windows PC, reached over the pcbridge phone-to-PC link.

## The technique

### IDA Pro MCP
- Plugin: `ida_mcp.py` + `ida_mcp/` package in `C:\Program Files\IDA Professional 9.3\plugins\`
- Auto-starts HTTP server on port 13337 when IDA opens a database
- Endpoint: `http://127.0.0.1:13337/mcp`
- No authentication required
- IDA must be running with a loaded binary; no database means no server

### x64dbg MCP
- Plugin: `x64dbg-MCP-Server.dp64` in `C:\Program Files\x96dbg\release\x64\plugins\`
- HTTP server on port 9094 (configurable in `mcp_config.json`)
- Endpoint: `http://127.0.0.1:9094/mcp`
- Bearer token required: read from `C:\Program Files\x96dbg\release\x64\mcp_config.json` → `AuthToken` field
- x64dbg must be running with the plugin loaded

### mcpc connection
```
mcpc connect http://127.0.0.1:13337/mcp @ida
mcpc connect http://127.0.0.1:9094/mcp @x64dbg -H "Authorization: Bearer <token>"
```
- mcpc is at `C:\Program Files\msys64\mingw64\bin\mcpc.CMD`
- Use Python subprocess to avoid quoting issues through pcbridge
- Sessions persist; check status with `mcpc @session`

### Verifying servers are alive

Prefer mcpc over Python socket calls for all MCP interactions. mcpc handles JSON-RPC framing, headers, and session management.
```python
import socket
s = socket.socket(); s.settimeout(3); s.connect(('127.0.0.1', PORT))
s.send(b'GET / HTTP/1.0\r\n\r\n'); print(s.recv(200)); s.close()
```
IDA returns 404 on `/` (expected). x64dbg returns 401 (needs auth). Both confirm the server is up.

## Gotchas
- IDA MCP only starts when a database is open; launching IDA without a file gives no server
- x64dbg MCP token changes if `mcp_config.json` is regenerated
- mcpc quoting through pcbridge is unreliable; use Python `subprocess.run` with list args
- x64dbg must be restarted after installing the plugin for it to load
- Both servers use streamable HTTP transport (POST to `/mcp`), not SSE by default