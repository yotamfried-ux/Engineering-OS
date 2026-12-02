"""UXQE v0.1: local synthetic HTML, no network, no model, no aesthetic score."""
import argparse, json, os
from collections import Counter
from pathlib import Path

VERSION = '0.1.0'

def union_area(rects, width, height):
    clipped = [(max(0,x),max(0,y),min(width,x+w),min(height,y+h)) for x,y,w,h in rects]
    clipped = [r for r in clipped if r[0]<r[2] and r[1]<r[3]]
    xs = sorted({x for r in clipped for x in (r[0],r[2])})
    area = 0
    for a,b in zip(xs,xs[1:]):
        intervals = sorted((y,z) for x,y,u,z in clipped if x<b and u>a)
        end = 0
        for y,z in intervals:
            area += (b-a)*max(0,z-max(y,end)); end=max(end,z)
    return area

def metrics(s):
    w,h=s['width'],s['height']; surfaces=s['surfaces']; fonts=Counter()
    for size,count in s['fonts']: fonts[size]+=count
    overflow=max(0,s['scrollWidth']-w)
    gate='FAIL' if overflow>1 or s['overflow'] else 'INCONCLUSIVE' if s['blocked'] else 'PASS'
    return {'engine_version':VERSION,'width':w,'height':h,'layout_gate':gate,
            'overflow_px':overflow,'overflow_elements':s['overflow'],'blocked_requests':s['blocked'],
            'surface_count':len(surfaces),'bordered_surface_share':round(sum(r[4] for r in surfaces)/len(surfaces),6) if surfaces else None,
            'media_fold_share':round(union_area(s['media'],w,h)/(w*h),6),
            'type_scale_ratio':round(max(fonts)/max(fonts,key=lambda k:(fonts[k],-k)),6) if fonts else None,
            'distinct_font_sizes':len(fonts),'target_count':s['targets'],'small_targets':s['smallTargets'],
            'aesthetic_quality':'NOT_CALIBRATED','ux_task_efficiency':'NOT_TESTED','accessibility':'NOT_TESTED','data_integrity':'NOT_TESTED'}

COLLECT = r'''() => {
 const width=innerWidth,height=innerHeight, surfaces=[],media=[],fonts=[];
 let overflow=0,smallTargets=0,targets=0;
 for(const e of document.querySelectorAll('body *')){
   const r=e.getBoundingClientRect(), c=getComputedStyle(e);
   if(!r.width||!r.height||!e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue;
   const rect=[r.x,r.y,r.width,r.height];
   if(r.right>width+1||r.left< -1)overflow++;
   const border=['Top','Right','Bottom','Left'].some(s=>parseFloat(c['border'+s+'Width'])>0&&!['none','hidden'].includes(c['border'+s+'Style']));
   const fill=c.backgroundColor!=='rgba(0, 0, 0, 0)'&&c.backgroundColor!=='transparent';
   if(r.width*r.height>=2000&&(border||fill||c.boxShadow!=='none'||c.backgroundImage!=='none'))surfaces.push([...rect,border]);
   if(e.matches('img,video,canvas,iframe')||c.backgroundImage!=='none'||(e.matches('svg')&&r.width>=48&&r.height>=48))media.push(rect);
   const n=[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).join('').length;
   if(n>=2)fonts.push([parseFloat(c.fontSize),n]);
   if(e.matches('button,a[href],input:not([type=hidden]),select,textarea,[role=button]')){targets++;if(r.width<44||r.height<44)smallTargets++;}
 }
 return {width,height,scrollWidth:Math.max(document.documentElement.scrollWidth,document.body.scrollWidth),surfaces,media,fonts,overflow,smallTargets,targets};
}'''

def scan(path,width,height):
    from playwright.sync_api import sync_playwright
    if not (240<=width<=2560 and 240<=height<=2000): raise ValueError('viewport out of range')
    html=Path(path).read_text(encoding='utf-8')
    if len(html)>2_000_000: raise ValueError('fixture too large')
    with sync_playwright() as p:
        opts={'headless':True}
        if os.getenv('UXQE_CHROMIUM'): opts['executable_path']=os.environ['UXQE_CHROMIUM']
        browser=p.chromium.launch(**opts)
        try:
            context=browser.new_context(viewport={'width':width,'height':height},java_script_enabled=False,service_workers='block',locale='he-IL',timezone_id='Asia/Jerusalem',reduced_motion='reduce')
            blocked=[]
            def deny(route):
                blocked.append(1); route.abort()
            context.route('**/*',deny)
            page=context.new_page();page.set_content(html,wait_until='load',timeout=10000)
            page.evaluate('document.fonts.ready')
            s=page.evaluate(COLLECT);s['blocked']=len(blocked)
            result=metrics(s);result['browser_version']=browser.version;result['mode']='synthetic_html_static_no_network'
            return result
        finally: browser.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('fixture',type=Path);ap.add_argument('--width',type=int,default=390);ap.add_argument('--height',type=int,default=844)
    a=ap.parse_args();print(json.dumps(scan(a.fixture,a.width,a.height),sort_keys=True))
