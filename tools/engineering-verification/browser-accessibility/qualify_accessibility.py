"""Real browser and file-backed SQLite fixture controls, no target input."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sqlite3
import tempfile
from contextlib import closing
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
from qualify_hosted import boundary, sandbox_status, CHROME
from axe_contract import classify, RULES

AXE=Path("/opt/eos-browser-fixture/axe.min.js")
PIXEL="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
AXE_EXPECTED={"clean":[], "missing_label":["label"], "missing_alt":["image-alt"],
              "missing_button_name":["button-name"], "multiple":list(RULES)}
DB_EXPECTED={"clean":"PASS","lost_commit":"FAIL","duplicate_write":"FAIL","submit_error":"FAIL"}

def markup(mode):
    label='' if mode in ("missing_label","multiple") else '<label for="name">Name</label>'
    alt='' if mode in ("missing_alt","multiple") else ' alt="Example"'
    button='' if mode in ("missing_button_name","multiple") else 'Book'
    return f'<!doctype html><html lang="en"><title>Fixture</title><main>{label}<input id="name"><img src="{PIXEL}"{alt}><button id="book">{button}</button></main></html>'

def axe_case(browser,mode):
    page=browser.new_page()
    try:
        page.set_content(markup(mode),wait_until="load",timeout=5000)
        page.add_script_tag(path=str(AXE))
        raw=page.evaluate("(rules) => axe.run(document, {runOnly:{type:'rule',values:rules}})",list(RULES))
        verdict=classify(raw)
        actual=[r["id"] for r in verdict.get("violations",[])]
        expected=sorted(AXE_EXPECTED[mode])
        return {"scenario":mode,"expected_violations":expected,"result":verdict,
                "matched":actual==expected and verdict["status"]==("FAIL" if expected else "PASS"),
                "raw_report":raw,
                "raw_sha256":hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
    finally: page.close()

HTML=b'''<!doctype html><html lang="en"><title>Booking fixture</title><label for="name">Name</label><input id="name"><button id="book">Book</button><p role="status"></p><script>document.querySelector('#book').onclick=async()=>{document.querySelector('[role=status]').textContent='Sending';const r=await fetch('/book',{method:'POST',body:document.querySelector('#name').value});document.querySelector('[role=status]').textContent=r.ok?'Booked':'Booking failed'}</script></html>'''

def database_case(browser,mode):
    with tempfile.TemporaryDirectory(prefix="eos-db-") as directory:
        path=Path(directory)/"booking.sqlite3"
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE booking (id INTEGER PRIMARY KEY, request_key TEXT NOT NULL, name TEXT NOT NULL)")
            if mode!="duplicate_write":
                db.execute("CREATE UNIQUE INDEX request_once ON booking(request_key)")
        class Handler(BaseHTTPRequestHandler):
            def reply(self,status,body,kind):
                self.send_response(status);self.send_header("Content-Type",kind)
                self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
            def do_GET(self):
                if self.path=="/":
                    self.reply(200,HTML,"text/html");return
                self.reply(404,b"","text/plain")
            def do_POST(self):
                if self.path!="/book" or self.headers.get("Content-Length")!="7":
                    self.reply(400,b"","text/plain");return
                name=self.rfile.read(7).decode()
                if mode=="submit_error":
                    self.reply(500,b"","text/plain");return
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute("INSERT OR IGNORE INTO booking(request_key,name) VALUES (?,?)",("fixed-request",name))
                    if mode=="lost_commit": db.rollback()
                self.reply(201,b"","text/plain")
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f"http://127.0.0.1:{server.server_port}"
        context=None
        ui=[]
        try:
            context=browser.new_context(service_workers="block")
            context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(base+"/") else route.abort())
            page=context.new_page()
            page.goto(base,timeout=5000)
            page.get_by_label("Name").fill("Fixture",timeout=5000)
            for _ in range(2):
                with page.expect_response(lambda r:r.url==base+"/book",timeout=5000) as response:
                    page.get_by_role("button",name="Book").click(timeout=5000)
                expected="Booked" if response.value.status==201 else "Booking failed"
                expect(page.get_by_role("status")).to_have_text(expected,timeout=3000)
                ui.append(expected=="Booked")
        finally:
            if context is not None: context.close()
            server.shutdown();server.server_close();thread.join(timeout=3)
        if thread.is_alive(): raise RuntimeError("fixture server did not stop")
        # Separate read-only connection AFTER server termination; no UI or API claim trusted.
        db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
        try:
            rows=db.execute("SELECT request_key,name FROM booking ORDER BY id").fetchall()
            integrity=db.execute("PRAGMA integrity_check").fetchone()[0]
        finally: db.close()
        persisted=rows==[("fixed-request","Fixture")] and integrity=="ok"
        status="PASS" if all(ui) and persisted else "FAIL"
        return {"scenario":mode,"status":status,"expected":DB_EXPECTED[mode],
                "matched":status==DB_EXPECTED[mode],"ui_successes":sum(ui),
                "independent_db_row_count":len(rows),"observed_rows":rows,"integrity":integrity,
                "persisted_exactly_once":persisted,"database":"sqlite-file-reopened-readonly",
                "server_stopped":True}

def main():
    probe=boundary()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=str(CHROME),headless=True,chromium_sandbox=True,timeout=15000)
            try:
                sandbox=sandbox_status(browser)
                version=browser.version
                axe=[axe_case(browser,m) for m in AXE_EXPECTED]
                db=[database_case(browser,m) for m in DB_EXPECTED]
            finally:browser.close()
        matched=all(x["matched"] for x in axe+db)
        result={"status":"FIXTURE_VERIFIED" if matched else "ERROR","boundary":probe,"sandbox":sandbox,
                "chromium":version,"browser_sha256":hashlib.sha256(CHROME.read_bytes()).hexdigest(),
                "playwright":importlib.metadata.version("playwright"),"axe":"4.11.1",
                "axe_script_sha256":hashlib.sha256(AXE.read_bytes()).hexdigest(),"sqlite":sqlite3.sqlite_version,
                "accessibility":axe,"database_journeys":db,"target_status":"NOT_TESTED","release_authorized":False,
                "scope":"self-authored three-rule accessibility and SQLite fixture only"}
        print(json.dumps(result,sort_keys=True),flush=True)
        return int(not matched)
    except Exception as exc:
        print(json.dumps({"status":"ERROR","error_type":type(exc).__name__,"detail":str(exc)[:3000],"release_authorized":False}),flush=True)
        return 2
if __name__=="__main__":raise SystemExit(main())
