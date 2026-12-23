"""Optional local comparison. Uses synthetic records and the same offline artwork.
Animation callback intervals are not measurements of Android / HDMI frame delivery.
"""
import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from navigation import MOCK, ROOT

PROFILE="""async mode=>{
 const shelf=mode==='shelf', n=shelf?80:36;
 const surface=shelf?$('#scene'):modal.showcase;
 const times=[],cost=[];
 let swaps=0,live=true;
 const observer=new MutationObserver(records=>{
  for(const entry of records)for(const child of entry.addedNodes)if(child.tagName==='IMG')swaps++;
 });
 observer.observe(surface,{childList:true});
 function frame(t){if(live){times.push(t);requestAnimationFrame(frame)}}
 requestAnimationFrame(frame);
 const wait=t=>new Promise(resolve=>setTimeout(resolve,t));
 const start=performance.now();
 for(let i=0;i<n;i++){
  const t=performance.now();
  key(shelf?(i<40?'Right':'Left'):(i%12<6?'Down':'Up'));
  cost.push(performance.now()-t);
  const target=shelf?(i<40?i+1:79-i):(i%12<6?i%12+1:11-i%12);
  if(shelf?(col!==target||$('.card.focus span').textContent!=='Фильм '+target):
     (modal.pos!==target||modal.caption.textContent!==modal.items[target][0]))throw Error('Focus at '+i);
  await wait(100);
 }
 const elapsedMs=Math.round(performance.now()-start);
 live=false;await wait(1100);observer.disconnect();
 if(shelf?!$('#scene img:last-child').src.endsWith('%2F0'):modal.artName!=='wifi')throw Error('Wrong final artwork');
 const intervals=times.slice(1).map((t,i)=>t-times[i]).sort((a,b)=>a-b);
 const percentile=q=>Math.round(intervals[Math.floor(intervals.length*q)]*10)/10;
 return {mode,keys:n,elapsedMs,swaps,jsMs:Math.round(cost.reduce((a,b)=>a+b,0)),
         samples:intervals.length,rafP50ms:percentile(.5),rafP95ms:percentile(.95)}
}"""

def profile(browser,tree,width):
 with browser.new_page(viewport={"width":width,"height":width*9//16},timezone_id='Europe/Samara') as p:
  errors=[]
  p.on('pageerror',lambda e: errors.append(str(e)))
  p.add_init_script(MOCK+"""net=false;prefsData='{"fixed":true}';items={};
    entries=entries.slice(0,6);ch=Array.from({length:48},(_,i)=>({pkg:"unit.test.0",
     name:"Фильм "+i,progress:i+1,image:"https://test.invalid/"+i,target:"program"+i}));""")
  p.route("https://art.varden.invalid/**",lambda r:r.fulfill(
       path=ROOT/'Setup/assets/intro/grid.webp',content_type='image/webp'))
  p.goto((tree/'home/assets/index.html').as_uri())
  p.evaluate("net=true;refresh();library('Иви')")
  for mode,selector in [('shelf','#scene img'),('settings','.showcase[data-art="wifi"] img')]:
   if mode=='settings':p.evaluate("goHome();net=false;networkChanged();settings()")
   p.locator(selector).wait_for(state="attached",timeout=6000)
   p.wait_for_timeout(900)
   result=p.evaluate(PROFILE,mode)
   assert not errors,errors
   print(json.dumps(dict(width=width,tree=tree.name,**result)),flush=True)

if __name__=='__main__':
 trees=[Path(t).resolve() for t in sys.argv[1:]] or [ROOT]
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),args=['--disable-gpu'])
  for width in [1280,1920]:
   for tree in trees:profile(b,tree,width)
  b.close()
