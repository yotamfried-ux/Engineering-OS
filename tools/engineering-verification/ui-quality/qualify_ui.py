"""Native Chromium geometry, responsive layout and hierarchy fixture; fixed inputs."""
import hashlib,json
from playwright.sync_api import sync_playwright
from qualify_hosted import CHROME,boundary,sandbox_status
from ui_contract import assess

COPY={"heading":"מערכת תורים","book":"קביעת תור"}
BASE='''<!doctype html><html lang="he" dir="rtl"><meta charset="utf-8"><title>Fixture</title><style>
*{box-sizing:border-box}body{margin:0;font:16px Arial;color:#202020;background:#fff}main{margin:16px;position:relative}
main>*{display:block;margin:0 0 16px}h1{font-size:32px;font-weight:700}h2{font-size:24px;font-weight:700}
button{width:160px;height:48px;border:0;padding:8px;font:16px Arial}#book{background:#174ea6;color:#fff;font-weight:700}
#cancel{background:#eee;color:#202020;font-weight:400}#card{width:160px;height:48px;background:#eee}
img{width:32px;height:32px}button:focus-visible{outline:3px solid #202020;outline-offset:2px}
</style><main><h1 id="heading">מערכת תורים</h1><h2 id="section">בחירת מועד</h2><button id="book">קביעת תור</button>
<button id="cancel">ביטול</button><p id="description">בחרו מועד פנוי</p><div id="card">מידע</div>
<img id="image" alt="סמל" src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"><p id="status" role="status">מוכן</p>
</main><script>document.querySelector('#book').onclick=()=>{document.querySelector('#status').textContent='נשמר'}</script></html>'''
MUT={
"horizontal_overflow":"document.querySelector('#card').style.width='3000px'",
"clipped_text":"Object.assign(document.querySelector('#description').style,{width:'24px',whiteSpace:'nowrap',overflow:'hidden'})",
"overlaps":"Object.assign(document.querySelector('#card').style,{position:'absolute',top:'0px',right:'0px',margin:'0'})",
"small_targets":"Object.assign(document.querySelector('#book').style,{width:'16px',height:'16px',padding:'0'})",
"off_grid":"document.querySelector('#card').style.marginRight='3px'",
"placeholder_text":"document.querySelector('#heading').textContent='Lorem ipsum'",
"missing_copy":"document.querySelector('#heading').remove()",
"copy_mismatch":"document.querySelector('#book').textContent='ביטול תור'",
"heading_order":"document.querySelector('#section').outerHTML='<h3 id=section>בחירת מועד</h3>'",
"visual_hierarchy":"document.querySelector('#section').style.fontSize='40px'",
"primary_action":"document.querySelector('#cancel').style.fontWeight='900'",
"spacing_tokens":"document.querySelector('#card').style.marginBottom='13px'",
"color_tokens":"document.querySelector('#card').style.backgroundColor='magenta'",
"typography_tokens":"document.querySelector('#description').style.fontFamily='monospace'",
"focus_order":"document.querySelector('#cancel').tabIndex=1",
"landmarks":"document.querySelector('main').setAttribute('role','presentation')",
"interaction_feedback":"document.querySelector('#book').onclick=null",
"contrast":"document.querySelector('#book').style.color='#174ea6'",
"broken_assets":"document.querySelector('#image').src='data:image/png;base64,AAAA'",
"direction":"document.documentElement.dir='ltr'",
}
OBS=r"""(copy) => {
 const out={viewport_width:innerWidth,document_width:document.documentElement.scrollWidth,direction:getComputedStyle(document.documentElement).direction};
 for(const k of ['horizontal_overflow','clipped_text','overlaps','small_targets','off_grid','placeholder_text','missing_copy','copy_mismatch','heading_order','visual_hierarchy','primary_action','spacing_tokens','color_tokens','typography_tokens','focus_order','landmarks','interaction_feedback','contrast','broken_assets'])out[k]=[];
 const els=[...document.querySelectorAll('main > *')], box=e=>e.getBoundingClientRect(), style=e=>getComputedStyle(e);
 const add=(k,v)=>{if(!out[k].includes(v))out[k].push(v)};
 const main=box(document.querySelector('main'));
 const palette=['rgba(0, 0, 0, 0)','rgb(238, 238, 238)','rgb(23, 78, 166)','rgb(255, 255, 255)','rgb(32, 32, 32)'];
 for(const e of els){const r=box(e),s=style(e),id=e.id;
  if(r.left< -1||r.right>innerWidth+1)add('horizontal_overflow',id);
  if((s.overflowX==='hidden'||s.overflowX==='clip')&&e.scrollWidth>e.clientWidth+1)add('clipped_text',id);
  if(e.matches('button')&&(r.width<44||r.height<44))add('small_targets',id);
  const offset=out.direction==='rtl'?main.right-r.right:r.left-main.left;
  if(Math.abs(offset-Math.round(offset/8)*8)>1)add('off_grid',id);
  if(![0,8,16,24,32].includes(parseFloat(s.marginBottom)))add('spacing_tokens',id);
  if(!palette.includes(s.color)||!palette.includes(s.backgroundColor))add('color_tokens',id);
  const wanted=id==='heading'?32:id==='section'?24:16;
  if(parseFloat(s.fontSize)!==wanted||!s.fontFamily.toLowerCase().includes('arial'))add('typography_tokens',id);
  if(/lorem ipsum|\btodo\b|\btbd\b|placeholder/i.test(e.innerText||''))add('placeholder_text',id);
  if(e.matches('img')&&(!e.complete||!e.naturalWidth))add('broken_assets',id);
 }
 for(let i=0;i<els.length;i++)for(let j=i+1;j<els.length;j++){
  const a=box(els[i]),b=box(els[j]);if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)add('overlaps',els[i].id+':'+els[j].id);
 }
 for(const [id,expected] of Object.entries(copy)){const e=document.getElementById(id);if(!e)add('missing_copy',id);else if(e.innerText.trim()!==expected)add('copy_mismatch',id)}
 const headings=[...document.querySelectorAll('h1,h2,h3,h4,h5,h6')];
 if(headings.map(x=>x.tagName).join(',')!=='H1,H2')add('heading_order','document');
 const h=document.querySelector('#heading'),sub=document.querySelector('#section');
 if(!h||!sub||parseFloat(style(h).fontSize)<parseFloat(style(sub).fontSize)*1.2)add('visual_hierarchy','heading');
 const primary=document.querySelector('#book'),secondary=document.querySelector('#cancel');
 if(style(primary).backgroundColor!=='rgb(23, 78, 166)'||+style(primary).fontWeight<=+style(secondary).fontWeight)add('primary_action','book');
 if(document.querySelectorAll('main:not([role]),[role=main]').length!==1)add('landmarks','main');
 function lum(rgb){let v=rgb.match(/\d+/g).slice(0,3).map(x=>+x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);return v[0]*.2126+v[1]*.7152+v[2]*.0722}
 for(const e of [primary,secondary]){const a=lum(style(e).color),b=lum(style(e).backgroundColor);if((Math.max(a,b)+.05)/(Math.min(a,b)+.05)<4.5)add('contrast',e.id)}
 return out;
}"""
def case(browser,mode,width,height):
    page=browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
    try:
        page.set_content(BASE,wait_until="load",timeout=5000)
        if mode!="clean":page.evaluate(MUT[mode])
        page.evaluate("async()=>{await Promise.all([...document.images].map(i=>i.decode().catch(()=>{})));await document.fonts.ready}")
        obs=page.evaluate(OBS,COPY)
        page.keyboard.press("Tab")
        first=page.evaluate("document.activeElement.id")
        page.keyboard.press("Tab")
        second=page.evaluate("document.activeElement.id")
        if [first,second]!=["book","cancel"]:obs["focus_order"].append("book:cancel")
        page.locator("#book").focus()
        page.keyboard.press("Enter")
        if page.locator("#status").inner_text()!="נשמר":obs["interaction_feedback"].append("status")
        result=assess(obs)
        matched=result["status"]=="PASS" if mode=="clean" else result["status"]=="FAIL" and mode in result["findings"]
        return {"scenario":mode,"width":width,"height":height,"matched":matched,"observation":obs,"result":result}
    finally:page.close()
def main():
    probe=boundary()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=str(CHROME),headless=True,chromium_sandbox=True,timeout=15000)
        try:
            sandbox=sandbox_status(browser)
            rows=[case(browser,"clean",w,h) for w,h in [(320,568),(375,667),(390,844),(568,320),(768,1024),(1024,768),(1280,720),(1440,900),(1920,1080),(2560,1440)]]
            rows += [case(browser,m,375,667) for m in MUT]
            rows += [case(browser,"horizontal_overflow",w,h) for w,h in [(320,568),(768,1024),(1440,900),(2560,1440)]]
            version=browser.version
        finally:browser.close()
    ok=all(r["matched"] for r in rows)
    print(json.dumps({"status":"FIXTURE_VERIFIED" if ok else "ERROR","scope":"fixed Hebrew UI policy fixture only",
         "boundary":probe,"sandbox":sandbox,"chromium":version,"browser_sha256":hashlib.sha256(CHROME.read_bytes()).hexdigest(),
         "results":rows,"target_status":"NOT_TESTED","release_authorized":False},ensure_ascii=True,sort_keys=True),flush=True)
    return int(not ok)
if __name__=="__main__":raise SystemExit(main())
