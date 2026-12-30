#!/usr/bin/env python3
# MCP-BEGIN
# MCP-TOOL: pcbridge_addr
# MCP-DESC: Report the pcbridge endpoint (localhost, no RNDIS/USB dependency)
# MCP-END
# pcaddr - report the pcbridge endpoint (no RNDIS/USB dependency).
#
# The pcbridge daemon speaks on 127.0.0.1:2223; the PC helper dials the
# phone on 127.0.0.1:2222. Neither side needs a USB/RNDIS address anymore.
import json
import sys

HOST = "127.0.0.1"
HELPER_PORT = 2222
CLI_PORT = 2223


def main():
    want = "both"
    as_json = False
    for a in sys.argv[1:]:
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        if a == "--json":
            as_json = True
        elif a in ("phone", "pc", "both"):
            want = a
        else:
            print(f"pcaddr: unexpected argument: {a}", file=sys.stderr)
            return 64
    if as_json:
        print(json.dumps({"iface": "lo", "phone": HOST, "pc": HOST,
                          "helper_port": HELPER_PORT, "cli_port": CLI_PORT}))
        return 0
    if want == "phone":
        print(HOST)
    elif want == "pc":
        print(HOST)
    else:
        print(f"phone {HOST}")
        print(f"pc {HOST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
