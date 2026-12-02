"""Self-authored loopback fixture only. Not a general project runner."""
import json, threading, secrets, importlib.metadata, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
from browser_contract import classify

EXPECTED=['submit','persisted']
HTML=b'''<!doctype html><html lang="en"><title>Booking fixture</title><label>Name <input id="name"></label><button id="book">Book</button><p role="status"></p><script>book.onclick=async()=>{const r=await fetch('/book',{method:'POST',body:document.querySelector('#name').value});document.querySelector('[role=status]').textContent=r.ok?'Booked':'Booking failed'}</script></html>'''
def run(mode,browser):
    state=[]
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,body,kind):
            self.send_response(status); self.send_header('Content-Type',kind); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            if self.path=='/': self.reply(200,HTML,'text/html')
            elif self.path=='/records': self.reply(200,json.dumps(state).encode(),'application/json')
            else: self.reply(404,b'', 'text/plain')
        def do_POST(self):
            if self.path!='/book': self.reply(404,b'', 'text/plain'); return
            name=self.rfile.read(int(self.headers['Content-Length'])).decode()
            if mode=='broken_submit': self.reply(500,b'', 'text/plain'); return
            if mode!='silent_data_loss': state.append(name)
            self.reply(201,b'', 'text/plain')
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
    base=f'http://127.0.0.1:{server.server_port}'
    ctx=None
    cases=[]; rid=secrets.token_hex(16)
    try:
        ctx=browser.new_context(service_workers='block'); ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base+'/') else route.abort())
        page=ctx.new_page();page.goto(base,timeout=5000);page.get_by_label('Name').fill('Fixture',timeout=5000);page.get_by_role('button',name='Book').click(timeout=5000)
        try: expect(page.get_by_role('status')).to_have_text('Booked',timeout=1500);status='PASS'
        except AssertionError: status='FAIL'
        cases.append({'id':'submit','status':status})
        if mode!='missing':
            if mode=='skipped': status='SKIPPED'
            else:
                response=ctx.request.get(base+'/records',timeout=5000)
                status='PASS' if response.ok and response.json()==['Fixture'] and state==['Fixture'] else 'FAIL'
            cases.append({'id':'persisted','status':status})
    finally:
        try:
            if ctx is not None: ctx.close()
        finally: server.shutdown();server.server_close();t.join(timeout=2)
    code=int(any(c['status']=='FAIL' for c in cases))
    return {'mode':mode,'cases':cases,'logical_exit':code,**classify({'run_id':rid,'cases':cases},code,rid,EXPECTED)}

def main():
    scenarios={'clean':'PASS','broken_submit':'FAIL','silent_data_loss':'FAIL','missing':'BLOCKED','skipped':'BLOCKED'}
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,chromium_sandbox=True)
            try: rows=[run(mode,browser) for mode in scenarios]
            finally: browser.close()
    except Exception as exc:
        print(json.dumps({'status':'ERROR','error_type':type(exc).__name__,'release_authorized':False}))
        return 2
    result={'playwright':importlib.metadata.version('playwright'),'chromium':subprocess.check_output(['chromium','--version'],text=True).strip(),'scope':'self-authored loopback fixture; not runner qualification','results':rows,'release_authorized':False}
    print(json.dumps(result,indent=2));return int(any(r['status']!=scenarios[r['mode']] for r in rows))
if __name__=='__main__': raise SystemExit(main())
