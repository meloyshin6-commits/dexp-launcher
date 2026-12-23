"""Remote control contract tests with synthetic application and channel records."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
MOCK="""window.calls=[];window.net=true;window.prefsData='{}';
window.entries=['Иви','START','КИОН','Okko','Wink','YouTube',...Array.from({length:20},(_,i)=>'Тест '+i)].map((name,i)=>({name,id:'unit.test.'+i}));
window.items={ivi:[{name:'Янтарь',service:'ivi',url:'https://www.ivi.ru/watch/sample',image:'https://art.invalid/1',age:'12+'}],start:[{name:'Город',service:'start',url:'https://start.ru/watch/sample',image:'https://art.invalid/2'}]};
window.ch=[];window.TV={online:()=>net,list:()=>JSON.stringify(entries),channelList:()=>JSON.stringify(ch),feeds:()=>JSON.stringify(items),prefs:()=>prefsData,save:s=>window.prefsData=s,
movie:url=>calls.push(url),launch:id=>calls.push(id),reload:()=>calls.push('reload'),system:()=>JSON.stringify({name:"Test TV",tz:"Europe/Samara",network:"Wi-Fi"}),weather:v=>{},requestSystem:()=>{}};
"""
def test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)},reduced_motion='reduce')
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.route('https://art.varden.invalid/**',lambda r:r.abort())
 p.add_init_script(MOCK)
 p.goto((ROOT/'home/assets/index.html').as_uri())
 def check(cond):
  assert p.evaluate(cond), (cond,p.evaluate('[zone,idx,view,modal&&modal.label]'),errors)
 def remote(seq):
  p.evaluate("a=>a.split(' ').filter(Boolean).forEach(k=>key(k))",seq)
  assert not errors,errors
 def fits():
  check("Array.from(document.querySelectorAll('section, section button')).every(b=>{let r=b.getBoundingClientRect();return r.top>=0&&r.left>=0&&r.bottom<=innerHeight+1&&r.right<=innerWidth+1})")
 p.evaluate("prefs.fixed=true;schedule();prefs.pins=['unit.test.0','unit.test.1'];syncFeeds();idx=0;render()")
 check("dock.length===6&&dock[0].service==='ivi'")
 remote("Enter Up Enter Right Enter")
 check("calls[0]==='unit.test.0'&&calls[1].includes('/watch/sample')&&prefs.saved.length===1")
 remote("Escape Down")
 check("rows[0].name==='Мой список'&&view===1")
 remote("Left Down Down Enter Down Down Down")
 check("modal.wide&&modal.pos===18");fits()
 remote('Menu Down Enter')
 check("dock[0].id===apps[18].id")
 remote('Up Enter');check("modal.label==='Настройки'");fits()
 remote("Down Down Enter Down Enter");check("calls.pop()==='sound'")
 remote("Enter Down Down Down Down Down Enter Down Enter")
 check("prefs.light===true&&modal.pos===1");fits()
 remote("Escape Down Down Enter Down Down Enter");check("modal.label==='Обновление системы'");fits()
 remote("Escape Escape Escape Left Enter");check("modal.search");fits()
 remote("Down Down Down Right Right Right Right Right Enter")
 check("query==='Я'&&modal.found.length===1")
 remote("Right Right Right Right Enter")
 check("calls.pop().includes('/watch/sample')")
 remote("Escape Down")
 p.evaluate("net=false;networkChanged()")
 check("!view&&!connected&&document.querySelector('#scene').children.length===0")
 remote("Enter");check("calls.pop()===dock[0].id")
 p.evaluate("net=true;networkChanged()")
 check("calls.includes('reload')&&connected")
 p.evaluate("ch=[{pkg:'unit.test.1',name:'Тест',image:'https://art.invalid/a',target:'watch_next_program1',resume:true,progress:25}];syncFeeds()")
 remote("Down")
 check("rows[0].name==='Продолжить просмотр'&&document.querySelector('.track i').style.width==='25%'")
 p.evaluate("ch=[];entries=[];items={};prefs.saved=[];refresh()")
 check("dock.length===1&&view===0")
 remote("Up Enter");fits()
 p.evaluate("closeMenu();goHome();items={ivi:[{name:'Кино',service:'ivi',url:'https://www.ivi.ru/watch/sample',image:'https://art.invalid/1'}]};refresh();idx=0;render()")
 check("dock[0].web")
 remote("Enter");check("view===1")
 p.evaluate("""()=>{let seed=1234567;let k=['Up','Down','Right','Left','Menu','Escape','Enter'];
 for(let i=0;i<650;i++){seed=seed*16807%2147483647;key(k[seed%7]);
 if(!document.querySelector(modal?'section button.focus':'button.focus'))throw Error('Focus lost '+i+' '+zone)}}""")
 assert not errors,errors
 p.close()
 print('PASS',width,'x',int(width*9/16),'and 650 mixed remote inputs')
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),args=['--disable-gpu'])
 for w in [1280,1920]:test(b,w)
 b.close()
