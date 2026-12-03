"""Native screenshots and layout-shift controls in isolated Chromium."""
import base64,hashlib,json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright
from qualify_hosted import CHROME,boundary,sandbox_status
HTML='''<!doctype html><html lang="en"><style>*{box-sizing:border-box}body{margin:0;background:white}main{margin:16px}#panel{width:180px;height:100px;background:#174ea6}#action{margin-top:16px;width:160px;height:48px;background:#eee;border:0}#dynamic{width:40px;height:40px;background:#aaa}</style><main><div id="panel"></div><button id="action">Book</button><div id="dynamic"></div></main></html>'''
def capture(page):
    return page.screenshot(animations="disabled",caret="hide",timeout=5000)
def diff(page,a,b):
    values=[base64.b64encode(x).decode() for x in (a,b)]
    return page.evaluate("""async images=>{const loaded=await Promise.all(images.map(s=>new Promise((resolve,reject)=>{const i=new Image();i.onload=()=>resolve(i);i.onerror=reject;i.src='data:image/png;base64,'+s})));if(loaded[0].width!==loaded[1].width||loaded[0].height!==loaded[1].height)throw Error('DIMENSIONS');const c=document.createElement('canvas');c.width=loaded[0].width;c.height=loaded[0].height;const ctx=c.getContext('2d');const data=loaded.map(i=>{ctx.clearRect(0,0,c.width,c.height);ctx.drawImage(i,0,0);return ctx.getImageData(0,0,c.width,c.height).data});let changed=0;for(let i=0;i<data[0].length;i+=4)if(data[0][i]!==data[1][i]||data[0][i+1]!==data[1][i+1]||data[0][i+2]!==data[1][i+2]||data[0][i+3]!==data[1][i+3])changed++;return {changed_pixels:changed,total_pixels:c.width*c.height}}""",values)
def visual(browser,w,h):
    page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=1)
    try:
        page.set_content(HTML,wait_until="load")
        page.evaluate("document.fonts.ready")
        baseline=capture(page)
        page.set_content(HTML,wait_until="load")
        page.evaluate("document.fonts.ready")
        same=capture(page)
        page.locator("#panel").evaluate("(e)=>e.style.backgroundColor='#db2222'")
        mutant=capture(page)
        a,b=diff(page,baseline,same),diff(page,baseline,mutant)
        if a["changed_pixels"]!=0 or b["changed_pixels"]!=18000 or b["total_pixels"]!=w*h:raise ValueError("PIXEL_ORACLE "+repr((a,b)))
        return {"viewport":[w,h],"clean":a,"mutated":b,"baseline_sha256":hashlib.sha256(baseline).hexdigest(),"mutant_sha256":hashlib.sha256(mutant).hexdigest(),"status":"FIXTURE_MATCH"}
    finally:page.close()
def shift(browser,mutated):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            raw=HTML.encode()
            self.send_response(200);self.send_header("Content-Type","text/html")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    worker=Thread(target=server.serve_forever,daemon=True);worker.start()
    page=browser.new_page(viewport={"width":375,"height":667})
    try:
        page.goto(f"http://127.0.0.1:{server.server_port}/",wait_until="load")
        page.bring_to_front()
        page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        page.evaluate("""()=>{window.shifts=[];window.observer=new PerformanceObserver(list=>{for(const e of list.getEntries())if(!e.hadRecentInput)window.shifts.push(e.value)});window.observer.observe({type:'layout-shift',buffered:true})}""")
        page.wait_for_timeout(1000)
        if mutated:page.locator("#panel").evaluate("(e)=>e.style.height='360px'")
        page.wait_for_timeout(1000)
        entries=page.evaluate("window.shifts")
        # One isolated shift only; not a general CLS session-window implementation.
        observed=sum(entries)
        if (mutated and observed<=0.01) or (not mutated and observed!=0):raise ValueError("LAYOUT_SHIFT "+repr(entries))
        return {"scenario":"shift" if mutated else "stable","observed_shift_sum":observed,"entries":entries,"status":"FAIL" if observed>.01 else "PASS"}
    finally:
        page.close();server.shutdown();server.server_close();worker.join(3)
        if worker.is_alive():raise RuntimeError("SERVER_CLEANUP")
if __name__=="__main__":
    probe=boundary()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=str(CHROME),headless=True,chromium_sandbox=True,timeout=15000)
        try:
            sandbox=sandbox_status(browser)
            rows=[visual(browser,w,h) for w,h in ((320,568),(768,1024),(1440,900))]
            shifts=[shift(browser,m) for m in (False,True)]
            version=browser.version
        finally:browser.close()
    print(json.dumps({"status":"FIXTURE_VERIFIED","scope":"fixed same-run pixel and layout shift fixture only","boundary":probe,"sandbox":sandbox,"chromium":version,"browser_sha256":hashlib.sha256(CHROME.read_bytes()).hexdigest(),"visual":rows,"layout_shift":shifts,"target_status":"NOT_TESTED","release_authorized":False},sort_keys=True))
