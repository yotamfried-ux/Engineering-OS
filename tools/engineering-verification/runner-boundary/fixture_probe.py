"""Benign boundary observations for a self-authored disposable fixture only."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

def denied_write(path):
    try:
        with open(path, "x") as f:
            f.write("fixture-canary")
    except OSError:
        return not Path(path).exists()
    else:
        Path(path).unlink()
        return False

def proc_status():
    return dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)

def main():
    if sys.argv[1:] == ["timeout-control"]:
        subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        print("TIMEOUT_CONTROL_STARTED", flush=True)
        time.sleep(60)
        return 1
    s=proc_status()
    interfaces=sorted(name for _,name in socket.if_nameindex())
    default_route=any(line.split()[1]=="00000000" for line in Path("/proc/net/route").read_text().splitlines()[1:] if len(line.split())>1)
    result={
        "non_root":os.getuid()!=0 and os.geteuid()!=0,
        "effective_capabilities_zero":int(s["CapEff"].strip(),16)==0,
        "no_new_privileges":s["NoNewPrivs"].strip()=="1",
        "seccomp_filter":s["Seccomp"].strip()=="2",
        "loopback_only":interfaces==["lo"] and not default_route,
        "root_write_denied":denied_write("/eos-test-canary"),
        "fixture_write_denied":denied_write("/fixture/eos-test-canary"),
        "host_socket_absent":not Path("/var/run/docker.sock").exists() and not Path("/run/docker.sock").exists(),
        "host_env_canary_absent":"EOS_HOST_SENTINEL" not in os.environ,
        "host_file_canary_absent":not Path("/eos-host-canary/marker").exists(),
        "scratch_writable":False,
    }
    scratch=Path("/tmp/eos-fixture-canary")
    scratch.write_text("fixture-canary")
    result["scratch_writable"]=scratch.read_text()=="fixture-canary"
    scratch.unlink()
    print(json.dumps({"scope":"self-authored boundary probe; not browser or general runner qualification","checks":result,"passed":sum(result.values()),"total":len(result),"release_authorized":False},sort_keys=True))
    return int(not all(result.values()))

if __name__=="__main__":
    raise SystemExit(main())
