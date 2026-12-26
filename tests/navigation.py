"""Remote control contract tests with synthetic application and channel records."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
MOCK="""window.calls=[];window.net=true;window.prefsData='{}';
window.entries=['Иви','START','КИОН','Okko','Wink','YouTube',...Array.from({length:20},(_,i)=>'Тест '+i)].map((name,i)=>({name,id:'unit.test.'+i}));
window.items={ivi:[{name:'Янтарь',service:'ivi',url:'https://www.ivi.ru/watch/sample',image:'https://art.invalid/1',age:'12+'}],start:[{name:'Город',service:'start',url:'https://start.ru/watch/sample',image:'https://art.invalid/2'}]};
window.ch=[{pkg:'unit.test.0',target:'preview_program1',name:'Янтарь',image:'https://art.invalid/1',age:'12+'},{pkg:'unit.test.1',target:'preview_program2',name:'Город',image:'https://art.invalid/2'}];window.TV={online:()=>net,list:()=>JSON.stringify(entries),channelList:()=>JSON.stringify(ch),feeds:()=>JSON.stringify(items),prefs:()=>prefsData,save:s=>window.prefsData=s,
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
 check("calls[0]==='unit.test.0'&&calls[1]==='preview_program1'&&prefs.saved.length===1")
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
 check("calls.pop()==='preview_program1'")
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
 check("dock[0]===grid&&!rows.length&&document.querySelector('#scene').style.backgroundImage.includes('walls/')")
 remote("Enter");check("modal.wide")
 p.evaluate("""()=>{let seed=1234567;let k=['Up','Down','Right','Left','Menu','Escape','Enter'];
 for(let i=0;i<650;i++){seed=seed*16807%2147483647;key(k[seed%7]);
 if(!document.querySelector(modal?'section button.focus':'button.focus'))throw Error('Focus lost '+i+' '+zone)}}""")
 assert not errors,errors
 p.close()
 print('PASS',width,'x',int(width*9/16),'and 650 mixed remote inputs')
def settings_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)})
 p.add_init_script(MOCK+"window.Date=class extends Date { constructor(...args){ super(...(args.length?args:[1750000000000])) } };")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 p.evaluate("""()=>{
  entries.push({name:'Play Маркет',id:'com.android.vending'},{name:'RuStore',id:'ru.vk.store'});
  net=false;refresh();calls.length=0;idx=0;render();
 }""")
 def snap():
  p.wait_for_timeout(520)
  return p.screenshot()
 first=snap()
 p.evaluate("()=>{display(1);key('Enter');closeMenu();}")
 assert p.evaluate("JSON.parse(prefsData).light===true")
 assert first==snap(),"Light mode changed offline home pixels"
 # Confirm the hand-off from each visible menu entry to the native bridge.
 routes={'settings':{0:'wifi',4:'apps-panel',8:'settings'},
         'remotes':{0:'pair',1:'bt'},
         'av':{0:'screen',1:'sound',2:'access'},
         'stores':{0:'google',1:'com.android.vending',2:'ru.vk.store',3:'accounts'},
         'display':{5:'home'},'timePanel':{0:'clock',1:'locale'},
         'systemPanel':{0:'about',1:'storage',3:'settings'},
         'updatePanel':{0:'updates',1:'storage',2:'update-status'}}
 for panel,buttons in routes.items():
  for index,expected in buttons.items():
   result=p.evaluate("()=>{calls.length=0;"+panel+"();for(let i=0;i<"+str(index)+";i++)key('Down');key('Enter');return calls}")
   assert result==[expected], (panel,index,expected,result)
 p.evaluate("""()=>{
  entries=entries.filter(a=>a.id!=='ru.vk.store');refresh();calls.length=0;
  stores();key('Down');key('Down');key('Enter')
 }""")
 assert p.evaluate("calls.length===0&&document.querySelector('#notice').textContent.includes('RuStore')")
 p.close()
 print('PASS',width,'offline pixel parity and',sum(len(v) for v in routes.values()),'settings bridge routes')
def stores_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)},reduced_motion="reduce")
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.add_init_script(MOCK+"""
 net=false;window.notes=[];ch=[];items={};
 entries=[{id:"other.app",name:"RuStore"},{id:"other.brand",name:"Wink"}];
 TV.notice=(...v)=>notes.push(v);
 TV.listing=(store,id)=>calls.push([store,id]);
 """)
 p.goto((ROOT/'home/assets/index.html').as_uri())
 def check(cond):
  assert p.evaluate(cond), (cond,p.evaluate('[modal?.panel,modal?.pos,calls]'),errors)
 def keys(seq):
  p.evaluate("a=>a.split(' ').forEach(k=>key(k))",seq)
  assert not errors,errors
 keys('Settings Down Down Down Enter Down Down Down Down Enter')
 check("modal.panel==='picks'&&modal.items.length===8&&modal.items[0][3]==='Нет сети'")
 keys('Enter Enter')
 check("calls.pop()==='wifi'&&modal.panel==='picks'")
 p.evaluate('net=true;networkChanged()')
 check("modal.items[0][3]==='Нет магазина'&&!calls.includes('other.app')")
 keys('Enter')
 check("modal.panel==='shopChoice'&&modal.items[0][0]==='Проверить приложения'")
 p.evaluate("""()=>{
  closeMenu();net=false;delete prefs.picksSeen;
  entries.push({id:'com.android.vending',name:'Маркет'},{id:'ru.vk.store.tv',name:'Программы'});
  refresh();notes=[];net=true;networkChanged();refresh()
 }""")
 check("notes.length===1&&notes[0][1]==='Приложения для ТВ'&&JSON.parse(prefsData).picksSeen")
 p.evaluate('calls=[];stores(4);key("Enter")')
 check("""Array.from(document.querySelectorAll('.drawer button')).every(b=>{
   const r=b.getBoundingClientRect(),label=b.querySelector('strong');
   return r.top>=0&&r.bottom<=innerHeight&&label.scrollWidth<=label.clientWidth+1
 })""")
 packages=['ru.rt.video.app.tv','ru.kinopoisk.tv','ru.ivi.client','tv.okko.androidtv',
           'com.vk.tv','ru.rutube.app.tv','com.yandex.browser.tv','com.android.chrome']
 for i,pkg in enumerate(packages):
  keys(('Down ' if i else '')+'Enter')
  check("modal.panel==='shopChoice'&&modal.items.length==="+str(1 if i==7 else 2))
  keys('Enter')
  assert p.evaluate('calls.pop()')==['com.android.vending',pkg]
  check("modal.panel==='picks'&&modal.pos==="+str(i))
  if i!=7:
   keys('Enter Down Enter')
   assert p.evaluate('calls.pop()')==['ru.vk.store.tv',pkg]
 p.evaluate("pauseUI();entries.push({id:'com.android.chrome',name:'Chrome'});resumeUI();refresh()")
 check("modal.pos===7&&modal.items[7][3]==='Открыть'")
 p.evaluate('net=false;networkChanged()')
 keys('Enter')
 check("calls.pop()==='com.android.chrome'")
 p.evaluate('entries.pop();refresh()')
 check("modal.pos===7&&modal.items[7][3]==='Нет сети'")
 keys('Escape Down Enter')
 check("modal.panel==='storeUpdates'&&modal.items.length===2")
 keys('Down Enter')
 check("calls.pop()==='ru.vk.store.tv'")
 p.evaluate("entries=[];refresh()")
 check("modal.pos===0&&modal.items[0][0]==='Проверить приложения'")
 keys('Escape Escape')
 check("modal.panel==='settings'&&modal.pos===3")
 assert not errors,errors
 p.close()
 print('PASS',width,'eight TV choices, store handoff, offline, no store, return and updates')

def studio_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)},timezone_id="UTC",reduced_motion="reduce")
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.add_init_script(MOCK+"""net=false;prefsData=JSON.stringify({local:false});
 window.Date=class extends Date { constructor(...a){super(...(a.length?a:[Date.UTC(2026,1,1,21,17,20)]))} };""")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 p.evaluate("settings()")
 def check_art(name):
  # The app sets data-art after onload. Wait for the DOM without injecting eval.
  p.locator(f'.showcase[data-art="{name}"] img').wait_for(state="attached",timeout=6500)
  assert p.evaluate("modal.image.naturalWidth===864")
  assert p.evaluate("document.querySelectorAll('.showcase img').length===1")
  assert p.evaluate("""() => {
   let a=modal.image.getBoundingClientRect(),b=document.querySelector('.drawer').getBoundingClientRect();
   return a.left>=0 && a.right<b.left && a.top>0 && a.bottom<innerHeight
  }""")
 for i,name in enumerate(["wifi","remote","display","account","grid","display","clock","gear","gear"]):
  if i:p.evaluate("key('Down')")
  check_art(name)
  assert p.evaluate("modal.pos")==i
  if name=="clock":
   assert p.evaluate("!!modal.dial && document.querySelector('#time').textContent==='01:17'")
 # Moving through Settings, System and Update must not recreate the
 # full illustration or restart its fade. A resumed clock still ticks.
 assert p.evaluate("""()=>{
  const gear=modal.image,stage=modal.showcase;
  for(let i=0;i<6;i++){
   key('Up');key('Enter');key('Down');key('Down');key('Enter');
   if(modal.panel!=='updates'||modal.image!==gear||modal.showcase!==stage)return false;
   key('Escape');key('Escape');
   if(modal.panel!=='settings'||modal.image!==gear||modal.pos!==7)return false;
   key('Down')
  }
  return document.querySelectorAll('.showcase img').length===1;
 }"""),"Repeated system menu rebuilt its shared artwork"
 p.evaluate("key('Up');key('Up');key('Up');key('Down');key('Enter')")
 check_art('clock')
 p.evaluate("key('Down')")
 check_art('globe')
 p.evaluate("key('Down');key('Enter')")
 check_art('clock')
 assert p.evaluate("!!modal.dial && document.querySelector('#time').textContent==='21:17'")
 p.evaluate("key('Escape');key('Escape');settings();key('Down');key('Escape')")
 p.wait_for_timeout(225)
 assert p.evaluate("!modal && !document.querySelector('.showcase') && !document.querySelector('#layer').classList.contains('studio')")
 assert not errors,errors
 p.close()
 print('PASS',width,'offline artwork, rapid input, clock, time zone and panel close')

def cold_settings_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":width*9//16})
 errors=[]
 p.on("pageerror",lambda e:errors.append(str(e)))
 p.add_init_script(MOCK+"net=false;prefsData=JSON.stringify({fixed:true});")
 # Keep all seven keys in one burst even if a cold style calculation stalls
 # the runner past the 175 ms repeat threshold. Advance the same timers below.
 p.clock.install(time="2026-01-01T00:00:00Z")
 p.clock.pause_at("2026-01-01T00:01:00Z")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 p.evaluate("""()=>{
  window.previewLoads=[];
  const real=window.Image;
  window.Image=function(){
   const img=new real();
   Object.defineProperty(img,'src',{set(url){previewLoads.push({img,url})}});
   return img
  };
  key('Right');key('Right');
  if(!document.querySelector('footer.repeating')||
     getComputedStyle($('footer .focus')).transitionDuration!=='0s')throw Error('Repeated zoom');
  key('Settings');
  window.drawer=$('.drawer');
  if(getComputedStyle($('footer')).visibility!=='hidden')throw Error('Covered shelf painted');
  for(let i=0;i<7;i++)key('Down');
  TV.system=()=>JSON.stringify({name:'New TV',mode:'1080p',tz:'Europe/Samara'});
  statusChanged();
  if(modal.pos!==7||$('.drawer')!==drawer||$('.drawer .focus span').textContent!=='New TV'||
     !drawer.textContent.includes('1080p'))throw Error('Recreated menu or stale value');
 }""")
 p.clock.run_for(275)
 assert p.evaluate("""()=>{
  if(previewLoads.length!==2||!previewLoads[0].url.endsWith('wifi.webp')||
      !previewLoads[1].url.endsWith('gear.webp'))return false;
  previewLoads[1].img.onload();previewLoads[0].img.onload();
  if(modal.image!==previewLoads[1].img||modal.artName!=='gear')return false;
  key('Escape');
  return getComputedStyle($('footer')).visibility==='visible'&&!document.body.classList.contains('inSettings')
 }"""),'Cold settings loaded skipped images or showed an old response'
 assert not errors,errors
 p.close()
 print('PASS',width,'cold settings, 7 arrows, 2 image requests, live labels and visible Home after Back')

def remote_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)},reduced_motion="reduce")
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.add_init_script(MOCK+"""net=false;entries=[{name:'Wink',id:'wink.pkg'},{name:'VK Видео',id:'vk.pkg'},{name:'RUTUBE',id:'ru.pkg'}];
 const startTimer=window.setInterval.bind(window),endTimer=window.clearInterval.bind(window);
 window.timers=new Set();
 window.setInterval=(...a)=>{let id=startTimer(...a);timers.add(id);return id};
 window.clearInterval=(id)=>{timers.delete(id);endTimer(id)};""")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 def check(cond):
  assert p.evaluate(cond), (cond,p.evaluate('[zone,idx,modal?.label,modal?.pos,modal?.probe,calls]'),errors)
 def lights(points):
  p.locator('.showcase[data-art="remote"] canvas.keylights').wait_for(state="visible",timeout=5500)
  assert p.evaluate("""points=>points.every(([x,y])=>modal.lights.getContext('2d').getImageData(x,y,1,1).data[3]>0)""",points),points
 p.evaluate('settings();key("Down");key("Enter")')
 lights([[449,306],[365,380]])
 p.evaluate("window.initialRemote=modal.image")
 buttons=p.locator('.drawer button')
 buttons.nth(2).hover()
 check("modal.pos===2")
 buttons.nth(2).click()
 lights([[327,583]])
 p.mouse.wheel(0,120)
 buttons.nth(1).locator('strong').wait_for()
 p.locator('.drawer button.focus',has_text='VK Видео').wait_for(timeout=4000)
 lights([[423,614]])
 p.keyboard.press('ArrowUp')
 check("modal.pos===0")
 p.keyboard.press('Enter')
 check("modal.learn===0&&modal.image===initialRemote&&initialRemote.isConnected")
 p.mouse.click(15,15,button='right')
 check("modal.panel==='shortcuts'&&!prefs.keys&&modal.image===initialRemote")
 for slot,xy in enumerate([[327,583],[423,614],[313,638],[409,670]]):
  if slot:p.keyboard.press('ArrowDown')
  p.keyboard.press('Enter')
  lights([xy])
  if slot==1:
   p.evaluate('remoteSignal(1,2,135,72)')
   check("modal.learn===1&&!prefs.keys.vk")
  p.evaluate("i=>remoteSignal(1,2,135+i,72+i)",slot)
  check("modal.panel==='shortcuts'&&!!JSON.parse(prefsData).keys[shortcuts[modal.pos][0]]")
 check("modal.image===initialRemote&&document.querySelectorAll('.showcase').length===1")
 p.evaluate("closeMenu();calls.length=0;remoteSignal(9,9,135,72)")
 check("calls.length===0&&!initialRemote.isConnected")
 saved=p.evaluate("prefsData")
 p.reload()
 p.evaluate("s=>{prefs=JSON.parse(s);calls.length=0;for(let i=0;i<4;i++)remoteSignal(1,2,135+i,72+i)}",saved)
 check("calls.join(',')==='wink.pkg,vk.pkg,ru.pkg,storage'")
 p.evaluate('probeRemote();key("Left")')
 lights([[395,289]])
 p.evaluate("remoteSignal(1,2,138,75)")
 lights([[409,670]])
 check("modal.testSlot===3&&calls.length===4&&$('.drawer p').textContent.includes('USB. Код 138, скан-код 75')")
 p.evaluate("key('Left')")
 check("$('.drawer p').textContent===probeHelp&&modal.testSlot===null")
 p.evaluate("key('Escape');key('Up');key('Enter');key('Enter');key('Down');key('Enter')")
 check("!JSON.parse(prefsData).keys.wink")
 p.evaluate('key("Enter");pauseUI();remoteSignal(1,2,138,75)')
 check("!active&&!modal&&timers.size===0&&calls.length===4")
 p.evaluate("resumeUI();resumeUI();goHome()")
 check("active&&timers.size===3")
 p.locator('footer button').nth(1).hover()
 check("zone==='dock'&&idx===1")
 p.keyboard.press('ArrowRight')
 check("idx===2")
 p.locator('footer button').nth(0).click()
 check("calls.at(-1)===dock[0].id")
 assert not errors,errors
 p.close()
 print('PASS',width,'pair lights, pointer, wheel, arrows, 4 shortcuts, conflicts, pause and resume')

def source_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":width*9//16})
 p.add_init_script(MOCK+"""entries.push({name:'Кинопоиск',id:'ru.kinopoisk.tv'});""")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 assert p.evaluate("dock.slice(0,4).map(a=>a.service).join()==='wink,kp,ivi,okko'")
 assert p.evaluate("!listFor(dock[0]).length&&listFor(dock[2]).length===1")
 assert p.evaluate("""async()=>{
  const img=new Image();img.src='walls/tide.webp';await img.decode();
  return img.naturalWidth>1000&&$('#scene').style.backgroundImage.includes('tide.webp')
 }""")
 p.evaluate("ch=[{pkg:'unit.test.4',target:'preview_program3',name:'Новое',image:'https://art.invalid/a'}];syncFeeds()")
 assert p.evaluate("lastMovie?.name==='Новое'&&listFor(dock[2]).length===0")
 p.evaluate("net=false;networkChanged()")
 assert p.evaluate("!lastMovie&&$('#scene').style.backgroundImage.includes('tide.webp')")
 p.close()
 print('PASS',width,'priorities, app channels only, new preview and local WebP fallback')

def catalog_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)},reduced_motion="reduce")
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.route('https://art.varden.invalid/**',lambda r:r.abort())
 p.add_init_script(MOCK)
 p.goto((ROOT/'home/assets/index.html').as_uri())
 p.evaluate("""()=>{
  entries=[{name:'Иви',id:'local.ivi'},...Array.from({length:99},(_,i)=>({id:'local.'+i,name:'Студия '+i}))];
  items={ivi:[{name:'Веб',service:'ivi',url:'https://www.ivi.ru/watch/sample',image:'https://art.invalid/ivi'}]};
  ch=Array.from({length:100},(_,i)=>({pkg:i===0?'local.ivi':'local.'+(i%30),resume:i%11===1,
     name:'Фильм '+i,target:'test'+i,image:'https://art.invalid/'+i}));
  refresh()
 }""")
 assert p.evaluate("apps.length===100&&continued.length===9&&listFor(apps[0]).map(m=>m.name).join()==='Фильм 0'")
 assert p.evaluate("listFor(apps[0])===listFor(apps[0])&&grouped.get('local.ivi').length===1")
 p.evaluate("library('Иви');syncFeeds()")
 assert p.evaluate("rows[row].items[col].target==='test0'")
 p.evaluate("goHome();entries=[];refresh()")
 assert p.evaluate("!continued.length&&!grouped.size&&dock[0]===grid&&!listFor(dock[0]).length")
 p.evaluate("net=false;networkChanged()")
 assert p.evaluate("dock.length===1&&dock[0]===grid&&!listFor(grid).length")
 assert not errors,errors
 p.close()
 print('PASS',width,'100 apps and 100 channel entries, ordering, resume, uninstall and offline')

def focus_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)},reduced_motion="reduce")
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.route('https://art.varden.invalid/**',lambda r:r.abort())
 p.add_init_script(MOCK+"net=false;entries=[{id:'one.example',name:'Приложение'}];")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 assert p.evaluate("""()=>{
  const changes=new MutationObserver(()=>{});
  changes.observe(document.body,{subtree:true,childList:true});
  const oldLogo=$('#identity').firstChild;
  for(let i=0;i<50;i++){key('Up');key('Down')}
  let edits=changes.takeRecords();changes.disconnect();
  return oldLogo&&$('#identity').firstChild===oldLogo&&!edits.length&&zone==='dock'
 }"""), "Full logo rebuild during focus changes"
 assert p.evaluate("""()=>{
  entries=[{name:'Иви',id:'local.ivi'}];ch[0].pkg='local.ivi';net=true;refresh();key('Up');
  const bar=$('#actions'),star=bar.lastChild;
  key('Right');key('Enter');
  const saved=star&&star===bar.lastChild&&!!star.firstChild.style.fill&&prefs.saved.length===1;
  key('Enter');
  if(!saved||star!==bar.lastChild||star.firstChild.style.fill||prefs.saved.length)return false;
  key('Left');key('Enter');key('Down');
  if(bar.childElementCount!==0||calls.at(-1)!==ch[0].target)return false;
  ch[0].name='Новинка';syncFeeds();
  if($('h1').textContent!=='Новинка')return false;
  net=false;networkChanged();
  return $('h1').textContent==='Иви'&&$('#identity').childElementCount===1
 }"""), "Stale action, favorite, or metadata after feed replacement"
 assert not errors,errors
 p.close()
 print('PASS',width,'100 focus changes with stable logo, bookmark add/remove and metadata refresh')

def poster_test(browser,width):
 # No provider access. Delay the real browser image request until after a
 # state change, then release it with a small local WebP from the repository.
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)},reduced_motion="reduce")
 pending={}
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.route('https://art.varden.invalid/**',lambda r:pending.update({r.request.url.split('%2F')[-1]:r}))
 p.add_init_script(MOCK+"""entries=entries.slice(0,2);
 const rawImage=window.Image;window.loads=0;
 window.Image=function(){
  const img=new rawImage();
  img.addEventListener('load',()=>{window.loads++});
  return img
 };
 prefsData=JSON.stringify({fixed:true,pins:['unit.test.0','unit.test.1']});""")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 def wait_request(name):
  for _ in range(160):
   if name in pending:break
   p.wait_for_timeout(25)
  assert name in pending,(name,list(pending),errors)
 def wait_loaded(previous):
  # Let Playwright poll from the host. A browser-side wait_for_function
  # predicate can require eval on its second animation frame under CSP.
  for _ in range(160):
   if p.evaluate('window.loads')>previous:return
   p.wait_for_timeout(25)
  raise AssertionError((previous,p.evaluate("[window.loads,current,active,connected]"),errors))
 def finish(name):
  wait_request(name)
  start=p.evaluate('window.loads')
  pending.pop(name).fulfill(path=ROOT/'Setup/assets/intro/grid.webp',content_type='image/webp',
                            headers={'Cache-Control':'no-store'})
  wait_loaded(start)
 # A late response from the first service cannot displace the second.
 wait_request('1')
 p.evaluate("key('Right')")
 finish('2')
 p.locator('#scene img[src$="%2F2"]').wait_for(state="visible",timeout=5000)
 finish('1')
 assert p.evaluate("$('#scene').childElementCount===1&&$('#scene img').src.endsWith('%2F2')&&$('h1').textContent==='Город'")
 # In-flight network loss should leave the installed application usable.
 p.evaluate("ch[1].image='https://art.invalid/3';syncFeeds()")
 wait_request('3')
 p.evaluate("net=false;networkChanged()")
 finish('3')
 assert p.evaluate("!$('#scene img')&&$('#identity').textContent==='START'&&$('h1').textContent==='START'")
 p.evaluate("key('Enter')")
 assert p.evaluate("calls.at(-1)==='unit.test.1'")
 # When the network returns, retry a request interrupted by app switching.
 p.evaluate("ch[1].image='https://art.invalid/4';net=true;networkChanged()")
 wait_request('4')
 p.evaluate("pauseUI()")
 finish('4')
 assert p.evaluate("!$('#scene img')&&!active")
 # After a successful load in the background, WebView may reuse the
 # decoded image. Require a fresh image load event and the correct pixels
 # on screen, whether it comes from memory or from another request.
 count=p.evaluate("window.loads")
 p.unroute('https://art.varden.invalid/**')
 p.route('https://art.varden.invalid/**',lambda r:r.fulfill(
      path=ROOT/'Setup/assets/intro/grid.webp',content_type='image/webp'))
 p.evaluate("resumeUI()")
 wait_loaded(count)
 p.locator('#scene img[src$="%2F4"]').wait_for(state="visible",timeout=5000)
 assert p.evaluate("active&&connected&&$('#scene img').naturalWidth===864&&!$('#identity').childElementCount")
 assert not errors,errors
 p.close()
 print('PASS',width,'late poster, offline icon, launch without network, reconnect and interrupted poster')

def browse_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)})
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.route('https://art.varden.invalid/**',lambda r:r.fulfill(
          path=ROOT/'Setup/assets/intro/grid.webp',content_type='image/webp'))
 p.add_init_script(MOCK+"""prefsData='{"fixed":true}';items={};
 ch=Array.from({length:48},(_,i)=>({pkg:"unit.test.0",name:"Фильм "+i,progress:i+1,
      image:"https://test.invalid/"+i,target:"program"+i}));""")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 # Run within a single JS task. Count only synchronous work in the shelf,
 # independently of network latency, compositor speed or the delayed hero.
 result=p.evaluate("""()=>{
  library('Иви');
  const real=window.Image,create=document.createElement,bar=$('#actions').firstChild;
  let images=0,buttons=0,steps=0;
  const slots=[...document.querySelectorAll('.card img')];
  window.Image=function(...args){images++;return new real(...args)};
  document.createElement=function(t,...args){if(t==='button')buttons++;return create.call(this,t,...args)};
  try{
   for(let i=0;i<80;i++){
    const before=[...document.querySelectorAll('.card')],programs=before.map(c=>c.movie.target);
    const expected=i<40?i+1:79-i;
    key(i<40?'Right':'Left');
    const cards=[...document.querySelectorAll('.card')];
    const overlap=before.filter((c,j)=>cards.includes(c)&&c.movie.target===programs[j]).length;
    if(overlap===3)steps++;
    if(cards.length!==4||overlap<3||!cards.every(c=>slots.includes(c.querySelector('img')))||
       bar!==$('#actions').firstChild||
       col!==expected||$('.card.focus span').textContent!=='Фильм '+expected||
       $('h1').textContent!=='Фильм '+expected)throw Error('Incorrect selection at '+i);
   }
   window.scrolled=slots;return {buttons,images,steps}
  }finally{window.Image=real;document.createElement=create}
 }""")
 assert result=={'buttons':0,'images':0,'steps':78},result
 p.locator('footer .card img[src]').nth(3).wait_for(state="attached",timeout=6000)
 assert p.evaluate("scrolled.length===4&&scrolled.every(i=>i.isConnected&&i.hasAttribute('src'))&&shelfDOM.buttons.every((c,i)=>c.picture.src===art(ch[i]))"),"Incorrect recycled image source"
 p.locator('footer .card img:not([hidden])').nth(3).wait_for(state="visible",timeout=6000)
 assert p.evaluate("""()=>{
  const edge=$('.card');
  ch[4].progress=0;syncFeeds();key('Right');key('Right');edge.click();
  if(edge!==shelfDOM.buttons[3]||edge.querySelector('.track')||calls.pop()!=='program4'||
     !edge.picture.hidden||edge.picture.hasAttribute('src'))return false;
  key('Left');
  return edge===shelfDOM.buttons[0]&&edge.querySelector('.track i').style.width==='1%'&&
         edge.caption.textContent==='Фильм 0'
 }"""),"Recycled click, artwork or progress belonged to a previous program"
 p.evaluate("key('Right');pauseUI()")
 p.wait_for_timeout(80)
 assert p.evaluate("shelfFrame===null && !!shelfDOM.buttons[3].pendingPic")
 p.evaluate("resumeUI()")
 p.locator('footer .card img[src]').nth(3).wait_for(state="attached",timeout=6000)
 p.evaluate("key('Left');key('Left')")
 assert p.evaluate("""()=>{
  key('Right');key('Right');
  const old=$('.card.focus'),play=$('#actions').firstChild;
  calls=[];old.click();ch[2].genre='Новое';syncFeeds();
  if($('.card.focus')!==old||!$('#meta').textContent.includes('Новое'))return false;
  ch[2].name='Обновлено';ch[2].progress=87;ch[2].target='replacement';syncFeeds();
  $('.card.focus').click();play.click();$('#actions').lastChild.click();
  return calls.join()==='program2,replacement,replacement'&&
     prefs.saved[0].target==='replacement'&&$('.card.focus span').textContent==='Обновлено'&&
     $('.card.focus .track i').style.width==='87%'&&play===$('#actions').firstChild
 }"""),"Old content or stale play/bookmark action after updating a channel"
 assert p.evaluate("""()=>{
  goHome();net=false;networkChanged();
  const badge=$('#identity').firstChild;
  key('Right');key('Left');
  if(!badge||badge!==$('#identity').firstChild)return false;
  const observer=new MutationObserver(()=>{});
  observer.observe(document.body,{subtree:true,childList:true});
  clock();clock();const changes=observer.takeRecords();observer.disconnect();
  return !changes.length
 }"""),"Returning to the dock or refreshing an unchanged clock recreated nodes"
 p.evaluate("settings()")
 def art(name):
  p.locator(f'.showcase[data-art="{name}"] img').wait_for(state="attached",timeout=6000)
  assert p.evaluate("recentPreviews.size<=2 && modal.image.naturalWidth===864")
 art('wifi')
 # Simulate the remote's repeat cadence without depending on runner speed.
 # Observe the scheduled image deadlines. Labels and OK must update immediately.
 assert p.evaluate("""()=>{
  const schedule=window.setTimeout;
  let now=performance.now()+1000,deadlines=[];
  try{
   performance.now=()=>now;
   window.setTimeout=(fn,ms,...args)=>{deadlines.push(ms);return schedule(fn,ms,...args)};
   for(let i=0;i<36;i++){
    key(i%12<6?'Down':'Up');
    const expected=i%12<6?i%12+1:11-i%12;
    if(modal.pos!==expected||modal.caption.textContent!==modal.items[expected][0])return false;
    now+=100
   }
   return deadlines.length>=30&&deadlines[0]<100&&deadlines.slice(1).every(delay=>delay>100)
  }finally{window.setTimeout=schedule;delete performance.now;delete modal.lastStep}
 }"""),"Unexpected delay or wrong focus during fast movement in Settings"
 p.evaluate("window.original=modal.image;key('Down')")
 art('remote')
 p.evaluate("key('Up')")
 art('wifi')
 assert p.evaluate("original===modal.image"),"Wi-Fi illustration reallocated"
 p.evaluate("key('Down')")
 art('remote')
 p.evaluate("key('Down')")
 art('display')
 p.evaluate("key('Down')")
 art('account')
 assert p.evaluate("recentPreviews.size===2&&!recentPreviews.has('wifi')")
 p.evaluate("pauseUI()")
 assert p.evaluate("recentPreviews.size===0")
 p.evaluate("resumeUI();key('Escape')")
 assert p.evaluate("recentPreviews.size===0&&!modal")
 assert not errors,errors
 p.close()
 print('PASS',width,'80 arrows, 78 edge moves with 0 new buttons or images, 4 final image sources, live actions, stable clock, bounded Settings image cache')

def feedback_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":int(width*9/16)},reduced_motion="reduce")
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.route('https://art.varden.invalid/**',lambda r:r.abort())
 p.add_init_script(MOCK+"""window.tones=[];window.notes=[];window.volumes=0;
 Object.assign(TV,{cue:i=>tones.push(i),notice:(...v)=>notes.push(v),volume:()=>volumes++,clearCard:()=>{}})""")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 def check(cond):
  assert p.evaluate(cond), (cond,p.evaluate('[zone,idx,view,modal?.label,modal?.pos,tones,notes]'),errors)
 def remote(seq):
  p.evaluate("a=>a.split(' ').filter(Boolean).forEach(k=>key(k))",seq)
  assert not errors,errors
 remote("Down Down Down")
 p.evaluate("window.before=[rows[row].name,lastMovie.target];document.querySelector('#actions').lastChild.click()")
 check("rows[row].name===before[0]&&lastMovie.target===before[1]&&notes[0][1].includes('Добавлено')")
 remote("Enter");check("calls.pop()===before[1]")
 p.evaluate("document.querySelector('#actions').lastChild.click()")
 check("rows[row].name===before[0]&&lastMovie.target===before[1]")
 remote('Escape Settings Down Down Enter Down Down Down Enter')
 check("modal.panel==='sound'&&modal.pos===0")
 p.locator('.showcase[data-art="sound"] img').wait_for(state="attached",timeout=6500)
 check("Array.from(document.querySelectorAll('section, section button')).every(b=>{let r=b.getBoundingClientRect();return r.top>=0&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1})")
 remote("Enter Down Enter")
 check("volumes===1&&JSON.parse(prefsData).silentKeys&&tones.includes(0)&&tones.includes(1)&&tones.includes(2)")
 p.evaluate("tones=[];notes=[]")
 remote("Down Down Down Enter")
 check("modal.pos===4&&!tones.length&&notes.length===1&&notes[0][3]")
 remote("Up Up Enter Down Down Enter")
 check("!tones.length&&notes.length===2&&!notes[1][3]&&JSON.parse(prefsData).silentNotices")
 p.evaluate("net=false;networkChanged();networkChanged()")
 check("notes.length===3&&notes[2][0]===2&&!notes[2][3]")
 remote('Up Enter')
 p.evaluate("net=true;networkChanged()")
 check("notes.length===3&&JSON.parse(prefsData).hideNetwork&&calls.includes('reload')")
 remote("Up Up Enter Escape")
 check("!prefs.silentKeys&&tones.join(',')==='1,2'&&modal.panel==='av'&&modal.pos===3")
 p.evaluate("pauseUI();key('Down');note('pause')")
 check("tones.length===2&&notes.length===3")
 assert not errors,errors
 p.close()
 print('PASS',width,'independent tones, muted and hidden notices, network deduplication, volume preview, bookmark selection')

def return_art_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":width*9//16},reduced_motion="reduce")
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 totals={};pending=[]
 def intercept(route):
  k=route.request.url.rsplit('%2F',1)[-1]
  totals[k]=totals.get(k,0)+1
  if k=='1' and totals[k]==1:
   route.abort()
  elif k=='2' and totals[k]==1:
   pending.append(route)
  else:
   route.fulfill(path=ROOT/'Setup/assets/intro/grid.webp',content_type='image/webp',
                 headers={'Cache-Control':'no-store'})
 p.route('https://art.varden.invalid/**',intercept)
 p.add_init_script(MOCK+"""prefsData='{"fixed":true}';items={};
 ch=Array.from({length:4},(_,i)=>({pkg:"unit.test.0",name:"Фильм "+i,
      image:"https://test.invalid/"+i,target:"test"+i}));""")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 p.evaluate("library('Иви')")
 for _ in range(160):
  if pending and p.evaluate("shelfDOM.buttons[1].failed && !shelfDOM.buttons[3].picture.hidden"):break
  p.wait_for_timeout(25)
 else:raise AssertionError(('No controlled failure',totals,errors))
 assert p.evaluate("""()=>{
  window.readyCover=shelfDOM.buttons[3].picture;
  pauseUI();
  const [a,b,c,d]=shelfDOM.buttons;
  return b.pendingPic&&c.pendingPic&&!d.pendingPic&&d.picture===readyCover&&!readyCover.hidden
 }"""),'An interrupted cover was dropped or a ready cover discarded'
 pending[0].abort()
 p.evaluate('resumeUI()')
 p.locator('footer .card img:not([hidden])').nth(3).wait_for(state='visible',timeout=6000)
 assert p.evaluate("""()=>{
  const [a,b,c,d]=shelfDOM.buttons;
  return d.picture===readyCover&&!b.failed&&!c.failed&&!b.pendingPic&&!c.pendingPic&&
   b.picture.src===art(ch[1])&&c.picture.src===art(ch[2])&&shelfDOM.buttons.every(x=>x.picture.naturalWidth===864)
 }"""),'Wrong poster or stale request after playback'
 assert [totals.get(k) for k in ('1','2','3')]==[2,2,1],(totals,errors)
 assert not errors,errors
 p.close()
 print('PASS',width,'return to unchanged shelf, retried failed and interrupted artwork once, ready cover retained')

def interaction_test(browser,width):
 p=browser.new_page(viewport={"width":width,"height":width*9//16})
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.route('https://art.varden.invalid/**',lambda r:r.abort())
 p.add_init_script(MOCK+"""prefsData='{"fixed":true}';items={};
 ch=Array.from({length:64},(_,i)=>({pkg:"unit.test.0",name:"Кино "+i,
      image:"https://test.invalid/"+i,target:"test"+i}));""")
 p.goto((ROOT/'home/assets/index.html').as_uri())
 # Send native bridge events in one task. The next action may arrive before
 # the browser gets any rendering opportunity. The item must already be right.
 report=p.evaluate("""()=>{
  library('Иви');
  const oldRender=render;
  let draws=0;
  render=(...args)=>{draws++;return oldRender(...args)};
  try{
   const trace=[];
   for(let i=0;i<40;i++){
    key('Right',true);
    if(i===0&&$('.card.focus').movie.target!=='test1')throw Error('Delayed first key');
    trace.push(col)
   }
   if(col!==40||trace.some((v,i)=>v!==i+1))throw Error('Lost step');
   key('Enter');
   if(calls.pop()!=='test40'||$('.card.focus').movie.target!=='test40')throw Error('Stale OK');
   const shelf=draws;
   goHome();draws=0;
   for(let i=0;i<29;i++)key('Right',true);
   for(let i=0;i<17;i++)key('Left',true);
   key('Right',true);key('Enter');
   if(calls.pop()!==dock[1].id||idx!==1)throw Error('Wrong application');
   return [shelf,draws]
  }finally{render=oldRender}
 }""")
 assert report==[2,2],report
 # No OK this time. Inspect the actual end of the next animation frame.
 assert p.evaluate("""async()=>{
  library('Иви');
  for(let i=0;i<9;i++)key('Right',true);
  await new Promise(requestAnimationFrame);
  if(deferredPaint||arrowFrame!==null||$('.card.focus').movie.target!=='test9')return false;
  key('Left',true);key('Left',true);pauseUI();
  if(deferredPaint||arrowFrame!==null||lastMovie.target!=='test7')return false;
  const oldRows=rows,oldCard=$('.card.focus'),oldDock=dock;
  resumeUI();
  if(oldRows!==rows||oldDock!==dock||oldCard!==$('.card.focus'))return false;
  pauseUI();ch[7].name='Новые данные';ch[7].progress=37;resumeUI();
  if(rows===oldRows||!$('.card.focus span').textContent.includes('Новые данные')||
    $('.card.focus .track i').style.width!=='37%')return false;
  key('Left',true);key('Left',true);key('Escape',true);await new Promise(requestAnimationFrame);
  return !view&&!deferredPaint&&!!$('footer .tile.focus')&&!$('.card')
 }"""),'Final frame, pause or changed channel on resume'
 assert p.evaluate("""()=>{
  search();
  const panel=$('.finder'),letters=[...document.querySelectorAll('.keys button')];
  const savedHits=[...document.querySelectorAll('.hits button')];
  if(letters.length!==39||savedHits.length!==5)return false;
  const create=document.createElement;
  let created=0;
  document.createElement=function(t,...args){if(t==='button')created++;return create.call(this,t,...args)};
  try{
   for(let i=0;i<12;i++){
    letters[32].click();
    if(query!=='Я'||$('.hits button')||!$('.hits p'))return false;
    letters[38].click();
    if(query!==''||$('.hits p')||$('.hits button')!==savedHits[0])return false
   }
   letters[36].click();
   if(letters[0].textContent!=='A')return false;
   letters[36].click();
   for(const char of 'КИНО 3') {
    if(char==='3')letters[36].click();
    letters[char===' '?37:modal.keys.indexOf(char)].click();
   }
   if(panel!==$('.finder')||created||!letters.every(b=>b.isConnected)||
      $('.hits button').textContent!=='Кино 3   ·   Иви'||
      document.querySelectorAll('.finder button.focus').length!==1)return false;
   net=false;networkChanged();
   if($('.hits button')||!$('.hits p')||$('.finder')!==panel)return false;
   net=true;networkChanged();
   hoverTV(savedHits[0]);
   ch[3].target='updated';syncFeeds();
   if(modal.pos!==39||$('.hits .focus')!==savedHits[0])return false;
   const prior=ch;ch=[];syncFeeds();
   if(modal.pos!==0||$('.hits button')||!letters[0].classList.contains('focus'))return false;
   ch=prior;syncFeeds();savedHits[0].click();
   return !modal&&calls.at(-1)==='updated'
  }finally{document.createElement=create}
 }"""),"Search layout, result reuse, offline status or click target"
 assert not errors,errors
 p.close()
 print('PASS',width,'40 horizontal keys in one task,',report[0],'shelf renders, correct OK, warm resume, 0 recreated keyboard/result buttons')

if __name__=="__main__":
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),args=['--disable-gpu'])
  for w in [1280,1920]:
   return_art_test(b,w)
   interaction_test(b,w)
   cold_settings_test(b,w)
   feedback_test(b,w)
   test(b,w)
   settings_test(b,w)
   stores_test(b,w)
   studio_test(b,w)
   remote_test(b,w)
   source_test(b,w)
   catalog_test(b,w)
   focus_test(b,w)
   poster_test(b,w)
   browse_test(b,w)
  b.close()
