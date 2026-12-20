#!/usr/bin/env node
// pcbridge-mcp - MCP server exposing the Windows PC bridge (pcbridge) to OpenCode.
//
// Wraps the phone-side pcbridge daemon (127.0.0.1:2223 CLI port) so commands
// can be run on the PC without shelling out to pcrun. The daemon itself must be
// running (pcbridge start) and the PC helper (mspaint.exe/WINMM.dll) must be
// connected; pcbridge_status reports both.
//
// Register in ~/.config/opencode/opencode.json:
//   "mcp": { "servers": { "pcbridge": {
//     "type": "local",
//     "command": ["node", "/root/.config/opencode/mcp/pcbridge-mcp.mjs"] } } }

import net from "node:net";
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const NAME = "pcbridge-mcp";
const VERSION = "1.2.0";
const HOST = process.env.PCBRIDGE_HOST || "127.0.0.1";
const PORT = Number(process.env.PCBRIDGE_CLI_PORT || 2223);
const HELPER_PORT = Number(process.env.PCBRIDGE_HELPER_PORT || 2222);
const BIN = process.env.PCBRIDGE_BIN || "/usr/local/bin/pcbridge";
const REPO = process.env.PCBRIDGE_REPO || "/root/opencode-workspace/WINMM-Bridge";

function portOpen(port, host = HOST, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const s = net.createConnection({ host, port, timeout: timeoutMs }, () => {
      s.end();
      resolve(true);
    });
    s.on("error", () => resolve(false));
    s.on("timeout", () => { s.destroy(); resolve(false); });
  });
}

function sendLine(command) {
  return new Promise((resolve, reject) => {
    const sock = net.createConnection({ host: HOST, port: PORT, timeout: 5000 }, () => {
      sock.write(Buffer.from(command, "utf8") + "\n");
    });
    let buf = "";
    sock.setEncoding("utf8");
    sock.on("data", (c) => {
      buf += c;
      const idx = buf.indexOf("\n");
      if (idx >= 0) {
        const line = buf.slice(0, idx);
        try { sock.end(); } catch {}
        resolve(line);
      }
    });
    sock.on("end", () => {
      if (buf && !buf.includes("\n")) resolve(buf);
    });
    sock.on("error", (e) => reject(e));
    sock.setTimeout(40000, () => {
      try { sock.destroy(new Error("timeout")); } catch {}
      reject(new Error("timeout waiting for bridge reply"));
    });
  });
}

async function pcRun(command, outPath) {
  if (typeof command !== "string" || !command.trim()) throw new Error("command is required");
  const line = await sendLine(command);
  let reply = (line || "").replace(/\r$/, "");
  if (!reply) throw new Error("no reply from bridge");

  let data = Buffer.from(reply, "utf8");

  const mark = Buffer.from("CAND:");
  if (data.toString("ascii").startsWith("CAND:")) {
    const colon = data.indexOf(0x3a, 5);
    if (colon !== -1) data = data.slice(colon + 1);
  }

  if (data.toString("ascii", 0, Math.min(6, data.length)) === "ERROR:") {
    throw new Error(data.toString("utf8").trim());
  }

  const marker = Buffer.from("--stderr--");
  const mi = data.indexOf(marker);
  if (mi !== -1) data = data.slice(0, mi);

  // trim trailing whitespace bytes
  let end = data.length;
  while (end > 0 && (data[end - 1] === 0x0a || data[end - 1] === 0x0d || data[end - 1] === 0x20)) end--;
  data = data.slice(0, end);

  if (outPath) {
    fs.writeFileSync(outPath, data);
    return `wrote ${data.length} bytes to ${outPath}`;
  }
  return data.toString("utf8");
}

async function pcStatus() {
  const cliOpen = await portOpen(PORT);
  const helperOpen = await portOpen(HELPER_PORT);
  let probe = null;
  let probeErr = null;
  if (cliOpen) {
    try { probe = await pcRun("hostname"); }
    catch (e) { probeErr = e.message; }
  }
  return JSON.stringify({
    name: NAME,
    version: VERSION,
    host: HOST,
    cliPort: PORT,
    cliListening: cliOpen,
    helperPort: HELPER_PORT,
    helperListening: helperOpen,
    probe: probe,
    probeError: probeErr,
  }, null, 2);
}

function pcStart() {
  try {
    const out = execFileSync(BIN, ["start"], { encoding: "utf8", timeout: 15000 });
    return (out || "").trim() || "started";
  } catch (e) {
    throw new Error((e.stderr || e.message || "").trim());
  }
}

function pcStop() {
  try {
    const out = execFileSync(BIN, ["stop"], { encoding: "utf8", timeout: 15000 });
    return (out || "").trim() || "stopped";
  } catch (e) {
    throw new Error((e.stderr || e.message || "").trim());
  }
}

function pcGet(remote, dest, force) {
  const args = [path.join(REPO, "pcget.py")];
  if (force) args.unshift("--force");
  args.push(remote);
  if (dest) args.push(dest);
  try {
    const out = execFileSync("python3", args, { encoding: "utf8", timeout: 300000 });
    return (out || "").trim() || "done";
  } catch (e) {
    throw new Error((e.stderr || e.message || "").trim() || "pcget failed");
  }
}

function pcPut(src, dest, run, timeout) {
  const args = [path.join(REPO, "pcput.py"), src];
  if (dest) { args.push("-d", dest); }
  if (run) { args.push("-r", run); }
  if (timeout) { args.push("-t", String(timeout)); }
  try {
    const out = execFileSync("python3", args, { encoding: "utf8", timeout: 300000 });
    return (out || "").trim() || "done";
  } catch (e) {
    throw new Error((e.stderr || e.message || "").trim() || "pcput failed");
  }
}

const noArgs = { type: "object", properties: {}, additionalProperties: false };

const TOOLS = [
  {
    name: "pcbridge_run",
    description: "Run a command on the Windows PC through the pcbridge helper and return its output. Commands are split with shlex and executed directly (not via cmd.exe), so use full binary names (powershell, cmd /c, hostname). The PC-side DLL caps every command at 30 s. Output over ~16 MB is truncated by the bridge.",
    inputSchema: {
      type: "object",
      properties: {
        command: { type: "string", description: "The command line to execute on the PC. Split by shlex into binary + args; shell builtins and pipes are not supported unless invoked via cmd /c." },
        out: { type: "string", description: "Optional phone-side file path to write the raw reply bytes to instead of returning text (for binary output)." },
      },
      required: ["command"],
      additionalProperties: false,
    },
  },
  {
    name: "pcbridge_status",
    description: "Report pcbridge daemon state: CLI/helper port listeners and a hostname probe proving the PC helper is connected.",
    inputSchema: noArgs,
  },
  {
    name: "pcbridge_start",
    description: "Start the phone-side pcbridge daemon (idempotent).",
    inputSchema: noArgs,
  },
  {
    name: "pcbridge_stop",
    description: "Stop the phone-side pcbridge daemon and HTTP helper by pid file.",
    inputSchema: noArgs,
  },
  {
    name: "pcbridge_get",
    description: "Pull a file from the Windows PC to the phone via pcbridge. Verifies SHA-256. Files up to ~16 MB.",
    inputSchema: {
      type: "object",
      properties: {
        remote: { type: "string", description: "Absolute path on the PC (e.g. C:\\\\Users\\\\USER\\\\file.txt)." },
        dest: { type: "string", description: "Local destination path on the phone. Defaults to the file's basename." },
        force: { type: "boolean", description: "Overwrite if dest exists." },
      },
      required: ["remote"],
      additionalProperties: false,
    },
  },
  {
    name: "pcbridge_put",
    description: "Push a local file from the phone to the Windows PC via pcbridge. Verifies size on decode.",
    inputSchema: {
      type: "object",
      properties: {
        src: { type: "string", description: "Local file path on the phone." },
        dest: { type: "string", description: "Destination directory on the PC. Defaults to C:\\\\Users\\\\USER\\\\Downloads\\\\procmon." },
        run: { type: "string", description: "Run the pushed file: 'powershell'/'pwsh' runs it as a PS1, otherwise the command prefix (e.g. 'py')." },
        timeout: { type: "number", description: "Timeout in seconds for the run step (default 60)." },
      },
      required: ["src"],
      additionalProperties: false,
    },
  },
];

async function run(name, a = {}) {
  if (name === "pcbridge_run") return await pcRun(a.command, a.out);
  if (name === "pcbridge_status") return await pcStatus();
  if (name === "pcbridge_start") return pcStart();
  if (name === "pcbridge_stop") return pcStop();
  if (name === "pcbridge_get") return pcGet(a.remote, a.dest, a.force);
  if (name === "pcbridge_put") return pcPut(a.src, a.dest, a.run, a.timeout);
  throw new Error(`unknown tool ${name}`);
}

// ------------------------------------------------------------ MCP over stdio
const send_ = (msg) => process.stdout.write(JSON.stringify(msg) + "\n");
async function handle(msg) {
  const { id, method, params } = msg;
  const reply = (result) => send_({ jsonrpc: "2.0", id, result });
  const fail = (code, message) => send_({ jsonrpc: "2.0", id, error: { code, message } });
  if (method === "initialize") {
    return reply({ protocolVersion: params?.protocolVersion || "2024-11-05", capabilities: { tools: {} }, serverInfo: { name: NAME, version: VERSION } });
  }
  if (method === "ping") return reply({});
  if (method === "tools/list") return reply({ tools: TOOLS });
  if (method === "tools/call") {
    try {
      const text = await run(params?.name, params?.arguments || {});
      return reply({ content: [{ type: "text", text: String(text) }] });
    } catch (e) {
      return reply({ content: [{ type: "text", text: `error: ${e.message}` }], isError: true });
    }
  }
  if (id !== undefined) fail(-32601, `unknown method ${method}`);
}
let buf = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (chunk) => {
  buf += chunk;
  let nl;
  while ((nl = buf.indexOf("\n")) >= 0) {
    const line = buf.slice(0, nl).trim();
    buf = buf.slice(nl + 1);
    if (!line) continue;
    let msg;
    try { msg = JSON.parse(line); } catch { continue; }
    handle(msg).catch((e) => console.error(`${NAME}: ${e.message}`));
  }
});
process.stdin.on("end", () => process.exit(0));
