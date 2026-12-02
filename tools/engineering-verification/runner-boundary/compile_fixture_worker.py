"""Trusted worker used only by the self-authored isolated compile experiment."""

import hashlib
import json
import os
from pathlib import Path
import socket
import sys

from syntax_adapter import scan


def main():
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    observation = {
        "nonroot": os.getuid() != 0 and os.geteuid() != 0,
        "loopback_only": [name for _, name in socket.if_nameindex()] == ["lo"],
        "no_new_privileges": status["NoNewPrivs"].strip() == "1",
        "no_effective_capabilities": int(status["CapEff"].strip(), 16) == 0,
        "daemon_socket_absent": not any(Path(path).exists() for path in
                                        ("/var/run/docker.sock", "/run/docker.sock")),
        "tool_sha256": hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
        "tool_version": sys.version.split()[0],
    }
    print(json.dumps(observation, sort_keys=True))
    result = scan(Path("/fixture/source.py").read_bytes())
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return {"PASS": 0, "FAIL": 1}.get(result["status"], 2)


if __name__ == "__main__":
    sys.exit(main())
