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
//     "command": ["node", "/root/opencode-workspace/WINMM-Bridge/pcbridge-mcp.mjs"] } } }

import net from "node:net";
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const NAME = "pcbridge-mcp";
const VERSION = "1.2.0";
const HOST = process.env.PCBRIDGE_HOST || "127.0.0.1";
const PORT = Number(process.env.PCBRIDGE_CLI_PORT || 2223);
const HELPER_PORT = Number(process.env.PCBRIDGE_HELPER_PORT || 2222);
const REPO = process.env.PCBRIDGE_REPO || import.meta.dirname;

function execPythonModule(module, ...args) {
	return execFileSync("python3", [path.join(REPO, module), ...args], { encoding: "utf8", timeout: 15000 });
}

function listPcModules() {
	try {
		return fs
			.readdirSync(REPO)
			.filter((f) => /^pc[a-z-]*\.py$/.test(f))
			.sort();
	} catch {
		return [];
	}
}

// Parse MCP preludes from a .py file. Returns array of prelude objects.
// A file can contain multiple prelude blocks (one per tool).
// Prelude format (in comments):
//   # MCP-BEGIN
//   # MCP-TOOL: <tool_name>
//   # MCP-DESC: <description>
//   # MCP-ARG: <name> <type> <required|optional> "<description>"
//   # MCP-END
function parsePreludes(filePath) {
	let content;
	try {
		content = fs.readFileSync(filePath, "utf8");
	} catch {
		return [];
	}
	const lines = content.split("\n");
	const preludes = [];
	let current = null;
	for (const line of lines) {
		const trimmed = line.trim();
		if (trimmed === "# MCP-BEGIN") {
			current = { name: null, description: null, args: [], defaultArgs: [] };
			continue;
		}
		if (trimmed === "# MCP-END") {
			if (current && current.name) {
				preludes.push(current);
			}
			current = null;
			continue;
		}
		if (!current) continue;
		if (trimmed.startsWith("# MCP-TOOL:")) {
			current.name = trimmed.slice("# MCP-TOOL:".length).trim();
		} else if (trimmed.startsWith("# MCP-DESC:")) {
			current.description = trimmed.slice("# MCP-DESC:".length).trim();
		} else if (trimmed.startsWith("# MCP-ARG:")) {
			const argStr = trimmed.slice("# MCP-ARG:".length).trim();
			const match = argStr.match(/^(\S+)\s+(\S+)\s+(required|optional)\s+"(.*)"$/);
			if (match) {
				current.args.push({
					name: match[1],
					type: match[2],
					required: match[3] === "required",
					description: match[4],
				});
			}
		} else if (trimmed.startsWith("# MCP-DEFAULT-ARGS:")) {
			current.defaultArgs = trimmed.slice("# MCP-DEFAULT-ARGS:".length).trim().split(/\s+/);
		}
	}
	if (current && current.name) {
		preludes.push(current);
	}
	return preludes;
}

function buildToolFromPrelude(prelude, module) {
	const properties = {};
	const required = [];
	for (const arg of prelude.args) {
		const typeMap = { string: "string", number: "number", boolean: "boolean", array: "array" };
		properties[arg.name] = {
			type: typeMap[arg.type] || "string",
			description: arg.description,
		};
		if (arg.required) required.push(arg.name);
	}
	return {
		name: prelude.name,
		description: prelude.description || prelude.name,
		inputSchema: {
			type: "object",
			properties,
			required,
			additionalProperties: false,
		},
		_module: module,
		_args: prelude.args,
		_defaultArgs: prelude.defaultArgs || [],
	};
}

function discoverPreludeTools() {
	const tools = [];
	const files = listPcModules();
	for (const file of files) {
		const preludes = parsePreludes(path.join(REPO, file));
		for (const prelude of preludes) {
			tools.push(buildToolFromPrelude(prelude, file));
		}
	}
	return tools;
}

const ALL_TOOLS = discoverPreludeTools();

// Build the full tool list: hardcoded + prelude-discovered

async function run(name, a = {}) {
	// Prelude-discovered tools
	const preludeTool = ALL_TOOLS.find((t) => t.name === name);
	if (preludeTool) {
		const args = [...(preludeTool._defaultArgs || [])];
		for (const arg of preludeTool._args || []) {
			if (a[arg.name] !== undefined) {
				args.push(String(a[arg.name]));
			}
		}
		try {
			const out = execPythonModule(preludeTool._module, ...args);
			return (out || "").trim() || "done";
		} catch (e) {
			throw new Error((e.stderr || e.message || "").trim() || `${preludeTool._module} failed`);
		}
	}

	throw new Error(`unknown tool ${name}`);
}

// ------------------------------------------------------------ MCP over stdio
const send_ = (msg) => process.stdout.write(JSON.stringify(msg) + "\n");
async function handle(msg) {
	const { id, method, params } = msg;
	const reply = (result) => send_({ jsonrpc: "2.0", id, result });
	const fail = (code, message) => send_({ jsonrpc: "2.0", id, error: { code, message } });
	if (method === "initialize") {
		return reply({
			protocolVersion: params?.protocolVersion || "2024-11-05",
			capabilities: { tools: {} },
			serverInfo: { name: NAME, version: VERSION },
		});
	}
	if (method === "ping") return reply({});
	if (method === "tools/list") {
		const clean = ALL_TOOLS.map(({ _module, _args, _defaultArgs, ...rest }) => rest);
		return reply({ tools: clean });
	}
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
		try {
			msg = JSON.parse(line);
		} catch {
			continue;
		}
		handle(msg).catch((e) => console.error(`${NAME}: ${e.message}`));
	}
});
process.stdin.on("end", () => process.exit(0));
