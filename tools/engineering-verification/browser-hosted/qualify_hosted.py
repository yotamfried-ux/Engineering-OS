"""Benign fixture-only Playwright adapter for a disposable hosted VM.

The outer service supervisor must enforce isolation. Never accept target URLs,
arbitrary commands or a caller-selected executable.
"""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import socket
import sys
import traceback
from playwright.sync_api import sync_playwright
from qualify_browser import run

CHROME = Path("/opt/google/chrome/chrome")
SCENARIOS = {"clean":"PASS","broken_submit":"FAIL","silent_data_loss":"FAIL",
             "missing":"BLOCKED","skipped":"BLOCKED"}

def boundary():
    status=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    def cannot_write(path):
        try:
            with open(path,"x") as stream: stream.write("probe")
        except OSError: return True
        Path(path).unlink()
        return False
    def cannot_read(path):
        try:
            with open(path,"rb") as stream: stream.read(1)
        except (FileNotFoundError, PermissionError): return True
        return False
    probe = {
        "nonroot":os.geteuid()!=0,
        "no_effective_caps":int(status["CapEff"].strip(),16)==0,
        "no_new_privileges":status["NoNewPrivs"].strip()=="1",
        "loopback_only":{name for _,name in socket.if_nameindex()}=={"lo"},
        "root_read_only":cannot_write("/eos-browser-write-canary"),
        "fixture_read_only":cannot_write("/opt/eos-browser-fixture/eos-browser-write-canary"),
        "docker_socket_inaccessible":not os.access("/run/docker.sock",os.W_OK),
        "host_secret_inaccessible":cannot_read("/root/eos-browser-host-canary"),
        "host_environment_absent":"EOS_HOST_SENTINEL" not in os.environ,
    }
    if not all(probe.values()):
        print(json.dumps({"status":"BLOCKED","boundary":probe,"release_authorized":False}),flush=True)
        raise SystemExit(2)
    return probe

def sandbox_status(browser):
    page=browser.new_page()
    try:
        page.goto("chrome://sandbox",timeout=5000)
        content=page.locator("body").inner_text(timeout=5000)
        checks={name:bool(re.search(re.escape(name)+r"\s+Yes\b",content))
                for name in ("PID namespaces","Network namespaces","Seccomp-BPF sandbox")}
        checks["adequate"]="You are adequately sandboxed." in content
        if not all(checks.values()):
            raise RuntimeError("Chromium sandbox observation failed: "+content[:1000])
        return checks
    finally: page.close()

def main():
    probe=boundary()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=str(CHROME),headless=True,
                                      chromium_sandbox=True,timeout=15000)
            try:
                version=browser.version
                sandbox=sandbox_status(browser)
                rows=[run(mode,browser) for mode in SCENARIOS]
            finally: browser.close()
        result={"status":"FIXTURE_VERIFIED" if all(row["status"]==SCENARIOS[row["mode"]] for row in rows) else "ERROR",
                "boundary":probe,"sandbox":sandbox,"playwright":importlib.metadata.version("playwright"),
                "chromium":version,"browser_sha256":hashlib.sha256(CHROME.read_bytes()).hexdigest(),
                "results":rows,"scope":"self-authored fixture only",
                "target_status":"NOT_TESTED","release_authorized":False}
        print(json.dumps(result,sort_keys=True),flush=True)
        return int(result["status"]!="FIXTURE_VERIFIED")
    except Exception as exc:
        print(json.dumps({"status":"ERROR","error_type":type(exc).__name__,
                          "detail":str(exc)[:8000],"boundary":probe,"release_authorized":False}),flush=True)
        return 2

if __name__=="__main__": sys.exit(main())
