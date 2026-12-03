"""Passive-only fixed loopback security control using native OWASP ZAP."""
import json,os,socket,subprocess,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=="/":
            html=b'<html><body><a href="/clean">Clean</a><a href="/missing">Missing</a></body></html>'
        elif self.path in ("/clean","/missing"):
            html=b'<html><body>Fixed fixture</body></html>'
        else:
            self.send_error(404);return
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Security-Policy","default-src 'none'; frame-ancestors 'none'")
        self.send_header("X-Frame-Options","DENY")
        if self.path!="/missing":self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Length",str(len(html)));self.end_headers();self.wfile.write(html)
    def log_message(self,*args):pass
if __name__=="__main__":
    proc=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    boundary={"nonroot":os.geteuid()!=0,"no_new_privileges":proc["NoNewPrivs"].strip()=="1",
              "no_effective_caps":int(proc["CapEff"].strip(),16)==0,"loopback_only":{n for _,n in socket.if_nameindex()}=={"lo"},
              "fixture_readonly":not os.access("/fixture/qualify_zap.py",os.W_OK)}
    if not all(boundary.values()):raise SystemExit("BOUNDARY")
    server=ThreadingHTTPServer(("127.0.0.1",18765),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        result=subprocess.run(["zap-baseline.py","-t","http://127.0.0.1:18765/","-m","1","-T","2","-I","-J","native.json",
            "-z","-config autoupdate.checkOnStart=false"],cwd="/zap/wrk",capture_output=True,timeout=180)
        if result.returncode!=0:
            raise RuntimeError("ZAP "+str(result.returncode)+" "+result.stdout[-5000:].decode(errors="replace")+result.stderr[-2000:].decode(errors="replace"))
        raw=Path("/zap/wrk/native.json").read_bytes()
        if not 0<len(raw)<=524288:raise ValueError("REPORT_SIZE")
        data=json.loads(raw)
        alerts=[a for site in data["site"] for a in site.get("alerts",[]) if str(a.get("pluginid"))=="10021"]
        urls=sorted({i["uri"] for a in alerts for i in a.get("instances",[])})
        required="http://127.0.0.1:18765/missing"
        clean="http://127.0.0.1:18765/clean"
        if required not in urls or clean in urls:raise ValueError("HEADER_ORACLE "+repr(urls))
        print(json.dumps({"status":"FIXTURE_VERIFIED","scope":"fixed loopback ZAP passive baseline only","boundary":boundary,
            "native_exit":result.returncode,"rule":"10021","clean_status":"PASS","missing_status":"FAIL","alert_urls":urls,
            "native_report":data,"target_status":"NOT_TESTED","release_authorized":False},sort_keys=True))
    finally:
        server.shutdown();server.server_close();thread.join(3)
