'use strict';
const $=s=>document.querySelector(s),tv=window.TV,el=(t,c,text)=>{let n=document.createElement(t);n.className=c||'';n.textContent=text||'';return n};
const paths={
 find:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
 tv:'M2 5h20v13H2z M8 21h8',clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v5l4 2',
 store:'M4 8h16l1 13H3z M9 10V6a3 3 0 0 1 6 0v4',
 bt:'M6 7l12 10-6 5V2l6 5L6 17',audio:'M3 9h4l5-5v16l-5-5H3z M16 9q3 3 0 6 M19 6q6 6 0 12',
 check:'M5 12l5 5L20 6',sync:'M5 5a9 9 0 0 1 16 6 M19 19A9 9 0 0 1 3 13 M5 1v5h5 M19 23v-5h-5',
 disk:'M3 14h18v6H3z M3 14L6 4h12l3 10 M6 17h1 M10 17h1',
 info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 11v5 M12 7h.1',

 gear:'M10 2h4l.6 2.6 2 .9 2.4-1.3 2 3.6-2 1.8v4.8l2 1.8-2 3.6-2.4-1.3-2 .9L14 22h-4l-.6-2.6-2-.9L5 19.8l-2-3.6 2-1.8V9.6L3 7.8l2-3.6 2.4 1.3 2-.9z M15 12a3 3 0 1 0 -6 0a3 3 0 1 0 6 0',
 grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 home:'M2 11 12 3 22 11 M5 9v12h5v-7h4v7h5V9',
 heart:'M12 21 3 12C-2 4 8 0 12 7C16 0 26 4 21 12Z',
 wifi:'M2 8Q12 0 22 8M5 12Q12 6 19 12M8 16Q12 12 16 16M12 20h.1',
 play:'M6 4 20 12 6 20Z',more:'M5 12h.1M12 12h.1M19 12h.1',back:'M15 5 8 12 15 19'};
function icon(k){return '<svg viewBox="0 0 24 24" stroke="currentColor" stroke-width="'+(k==='more'?3:1.9)+'" stroke-linejoin="round" stroke-linecap="round" fill="'+(k==='play'?'currentColor':'none')+'"><path d="'+paths[k]+'"/></svg>'}
const brands={
 kion:['КИОН','#fc487c','#750176','2.65','https://kion.ru/'],
 start:['START','#fe4246','#a50025','2.46','https://start.ru/'],
 ivi:['Иви','#ff376d','#ca003c','3.6','https://www.ivi.ru/'],
 kp:['Кинопоиск','#ffab19','#f34300','1.76'],
 okko:['okko','#a84dff','#4900be','3.2'],
 yt:['YouTube','#fff','#dce4f4','2.04'],
 vk:['VK Видео','#2694ff','#003fbe','1.96'],
 wink:['Wink','#ff7039','#ff2600','2.84'],
 zona:['Zona','#395df4','#182451','2.6'],
 grid:['Приложения','#37445c','#111728','2']};
function brand(a){let n=a.name+' '+a.id;return /кино.?поиск|kinopoisk/i.test(n)?'kp':/okko/i.test(n)?'okko':/кион|kion|ru.mts.mtstv/i.test(n)?'kion':/^(start|старт)\b|start\.android|ru\.start\./i.test(n)?'start':/^(иви|ivi)|ru\.ivi\./i.test(n)?'ivi':/^youtube( |$)|youtube\.tv/i.test(n)?'yt':/vk видео|vkvideo/i.test(n)?'vk':/wink|винк/i.test(n)?'wink':/zona|зона/i.test(n)?'zona':''}
function details(){try{return JSON.parse(tv.system())}catch(e){return {}}}
let sys=details();
let connected=tv.online(),prefs=Object.assign({local:true,hideWeather:sys.tz!=='Europe/Samara'},JSON.parse(tv.prefs())),apps=[],dock=[],feed={},channel=[],rows=[],view=0,zone='dock',idx=0,slide=0,row=0,col=0,side=0,modal=null,active=true,delay,rotate,toastTimer,artSeq=0,current='',lastMovie=null;
if(tv.weather)tv.weather(!prefs.hideWeather);
let interacted=false;
const grid={id:'grid',service:'grid',name:'Приложения'};
const save=()=>tv.save(JSON.stringify(prefs)),pkg=s=>apps.find(a=>a.service===s);
function note(t,detail='',kind=0,audible=false){
 if(!active)return;
 if(tv.notice)return tv.notice(kind,t,detail,!!audible&&!prefs.silentNotices);
 $('#notice').textContent=t+(detail?' · '+detail:'');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#notice').textContent='',2900)}
function writeLabel(node,value){if(node.textContent!==value)node.textContent=value}
let shownNetwork;
function clock(){
 let d=new Date();if(!prefs.local)d=new Date(d.getTime()+4*3600000);
 writeLabel($('#time'),('0'+(prefs.local?d.getHours():d.getUTCHours())).slice(-2)+':'+('0'+(prefs.local?d.getMinutes():d.getUTCMinutes())).slice(-2));
 writeLabel($('#date'),d.toLocaleDateString('ru-RU',{weekday:'short',day:'numeric',month:'short',timeZone:prefs.local?undefined:'UTC'}));
 writeLabel($('#weather'),connected&&!prefs.hideWeather&&feed.temp?'Самара  '+feed.temp:'');
 const network=connected?(sys.network==='Ethernet'?'Ethernet':'wifi'):'Офлайн';
 if(network!==shownNetwork){shownNetwork=network;$('#network').innerHTML=network==='wifi'?icon('wifi'):network}
}
// Build indexes once per feed snapshot. The sort comparator and D-pad
// handlers only need lookups, not a full scan for each installed app.
const emptyList=Object.freeze([]);
const preferred=['wink','kp','ivi','okko'];
const rank=a=>preferred.includes(a.service)?preferred.indexOf(a.service):4;
let grouped=new Map(),catalogs=new Map(),continued=[];
function indexChannels(){
 const installed=new Map(apps.map(a=>[a.id,a]));
 grouped=new Map();catalogs=new Map();continued=[];
 for(const m of channel){
  const a=installed.get(m.pkg);if(!a)continue;
  m.service=a.service;m.provider=a.name;
  if(m.resume){continued.push(m);continue}
  if(!grouped.has(m.pkg))grouped.set(m.pkg,[]);
  grouped.get(m.pkg).push(m)
 }
 for(const a of apps){
  catalogs.set(a.id,grouped.get(a.id)||emptyList)
 }
}
function listFor(a){
 if(!a||!connected)return emptyList;
 return catalogs.get(a.id)||emptyList
}
function service(m){return (brands[m.service]||[])[0]||m.provider||''}
function networkChanged(){
 if(!active)return;let next=tv.online();if(next===connected)return;
 connected=next;sys=details();slide=0;if(!next&&view){zone='dock';view=0}syncFeeds();
 if(modal?.panel==='settings')settings(modal.pos,true);
 syncShops();
 if(next){tv.reload();if(suggestPicks())return}
 if(!prefs.hideNetwork&&!['learn','probe'].includes(modal?.panel))
  note(next?'Интернет подключён':'Нет интернета',next?'Обновляем подборки':'Приложения доступны на главной',next?1:2,true);
}
function statusChanged(){
 let previous=sys;sys=details();
 if(sys.tz&&previous.tz!==sys.tz&&prefs.weatherChoice!==true){
  prefs.hideWeather=sys.tz!=='Europe/Samara';if(tv.weather)tv.weather(!prefs.hideWeather)
 }
 clock();
 if(modal&&modal.label==='Настройки'&&JSON.stringify(previous)!==JSON.stringify(sys))settings(modal.pos,true)
}
function resumeUI(){
 active=true;runTimers();if(modal?.panel)previewScene();
 sys=details();const was=connected;networkChanged();
 if(connected===was)syncFeeds(true);
 if(modal?.label==='Настройки')settings(modal.pos)
}
function refresh(){
 connected=tv.online();
 apps=JSON.parse(tv.list());apps.forEach(a=>a.service=brand(a));syncFeeds();syncShops();suggestPicks()
}
let lastFeedJSON,lastChannelJSON;
function syncFeeds(resuming=false){
 const feeds=tv.feeds(),channels=tv.channelList();
 // A player round trip can leave every row intact. Re-arm timers and any
 // interrupted poster requests without re-indexing or sorting the catalogue.
 if(resuming&&feeds===lastFeedJSON&&channels===lastChannelJSON){
  clock();render();schedule();return
 }
 document.body.classList.toggle('light',!!prefs.light);
 let prev=dock[idx]&&dock[idx].id;
 let selected=rows[row]&&rows[row].items[col],shelf=rows[row]&&rows[row].name;
 feed=JSON.parse(feeds);channel=JSON.parse(channels);
 lastFeedJSON=feeds;lastChannelJSON=channels;
 indexChannels();
 let pool=apps.slice().sort((a,b)=>rank(a)-rank(b)||Number(!!listFor(b).length)-Number(!!listFor(a).length)||Number(!!b.service)-Number(!!a.service)||a.name.localeCompare(b.name));
 let pins=(prefs.pins||[]).map(id=>pool.find(a=>a.id===id)).filter(Boolean);
 dock=pins.concat(pool.filter(a=>!pins.includes(a))).slice(0,5).concat(grid);
 idx=Math.max(0,dock.findIndex(a=>a.id===prev));if(prev==='grid'&&dock.length>1&&zone==='dock'&&!interacted)idx=0;
 if((zone==='hero'||zone==='save')&&!view&&!listFor(dock[idx]).length)zone='dock';
 rebuild();
 if(selected&&view){
  let r=rows.findIndex(x=>x.name===shelf);if(r>=0){
   let i=rows[r].items.findIndex(m=>sameMovie(m,selected));if(i>=0){row=r;col=i}
  }
 }
 clock();render();schedule();
 if(modal?.search)findScreen(modal.pos)
}
function rebuild(){
 rows=[];function add(name,items){if(items.length)rows.push({name,items})}
 add('Продолжить просмотр',continued);
 add('Мой список',prefs.saved||[]);
 let shelves=[];
 for(let a of apps.slice().sort((a,b)=>rank(a)-rank(b))){let items=grouped.get(a.id);if(items?.length)shelves.push({name:a.name,items})}
 let mixed=[];for(let j=0;j<20;j++)for(let r of shelves)if(r.items[j])mixed.push(r.items[j]);
 add('Фильмы и сериалы',mixed);rows.push(...shelves);
 if(!rows.length&&view){zone='dock';view=0;slide=0}
 row=Math.max(0,Math.min(row,rows.length-1));col=Math.min(col,rows.length?rows[row].items.length-1:0);
}
function art(m){return 'https://art.varden.invalid/'+encodeURIComponent(m.image)}
let lastSelection=-Infinity;
function wallpaper(show){
 const image=['tide','prism','orbit'][idx%3];
 const layer=$('#scene').style;
 if(!show||prefs.plain)layer.removeProperty('background-image');
 else layer.backgroundImage='url("walls/'+image+'.webp")';
 layer.backgroundSize='cover';layer.backgroundPosition='center'
}
function picture(m){
 let url=m&&m.image||'';if(current===url&&url)return;current=url;
 let seq=++artSeq;clearTimeout(delay);let scene=$('#scene');
 // Focus and labels move immediately. Skip intermediate downloads while a direction is held.
 let now=performance.now(),rapid=now-lastSelection<175;lastSelection=now;
 if(!url){wallpaper(true);if(scene.firstChild)scene.textContent='';return}
 delay=setTimeout(()=>{
  let img=new Image();img.onload=()=>{if(!active||seq!==artSeq)return;if(img.naturalHeight>img.naturalWidth)img.className='portrait';
  while(scene.children.length>1)scene.removeChild(scene.firstChild);
  wallpaper(false);scene.appendChild(img);setTimeout(()=>{if(seq===artSeq)while(scene.children.length>1)scene.removeChild(scene.firstChild)},420)};
  img.onerror=()=>{if(seq===artSeq){scene.innerHTML='';wallpaper(true);current='';let a=dock[idx];if(a&&a!==grid){$('#identity').innerHTML='';$('#identity').appendChild(tile(a))}}};img.src=art(m);
 },rapid?(prefs.light?165:140):66)
}
// A D-pad move can change just the focused control. Retain the decoded
// app image, labels and action buttons while their source is unchanged.
const badges=new WeakMap();
let paintedApp,paintedOnline,paintedTone;
function title(m,a){
 if(m===lastMovie&&a===paintedApp&&paintedOnline===connected&&(m?.image||'')===current)return;
 paintedApp=a;paintedOnline=connected;
 lastMovie=m;picture(m);let b=brands[m?m.service:a.service],t=m?m.name:a.name;
 const tone=b?b[2]:'#284778';
 if(tone!==paintedTone){$('#scene').style.setProperty('--tone',tone);paintedTone=tone}
 let logo=$('#identity');
 if(!m&&a!==grid){
  if(!badges.has(a)){const badge=tile(a);badge.tabIndex=-1;badges.set(a,badge)}
  if(logo.firstChild!==badges.get(a))logo.replaceChildren(badges.get(a))
 }else if(logo.firstChild)logo.textContent=''
 writeLabel($('#service'),m?service(m):connected?'VΛRDEN TV':'БЕЗ СЕТИ');
 $('#service').style.color=b&&b[1]!=='#fff'?b[1]:'#fff';
 writeLabel($('h1'),t);$('h1').style.fontSize=(t.length>38?2.65:t.length>24?3.32:t.length>16?4.02:4.95)+'vw';
 if(m)$('#meta').textContent=[m.year,m.genre].filter(Boolean).join('   •   ');
 else writeLabel($('#meta'),a===grid?'Все приложения и настройки':'Открыть приложение');
 if(m&&m.rating)$('#meta').insertBefore(el('em','','★ '+m.rating),$('#meta').firstChild);
 if(m&&m.age)$('#meta').appendChild(el('i','',m.age));
}
function tile(a){
 let b=brands[a.service],t=el('button','tile');
 if(b){
  t.style.backgroundImage='linear-gradient(140deg,'+b[1]+','+b[2]+')';t.style.setProperty('--glow',b[1]+'87');t.style.fontSize=b[3]+'vw';
  if(a.service==='grid'){t.setAttribute('aria-label','Все приложения');t.innerHTML=icon('grid')}
  else if(a.service==='yt')t.innerHTML='<span style="color:#111"><b style="background:red;color:white;padding:.05em .36em;border-radius:.34em;font-size:.73em">▶</b> YouTube</span>';
  else t.textContent=b[0];
 }else{t.classList.add('appicon');if(a.icon){let img=new Image();img.src=a.icon;t.appendChild(img);}t.appendChild(el('small','',a.name))}
 return t
}
function focus(btn,on){
 if(btn.classList.contains('focus')!==on){btn.classList.toggle('focus',on);btn.setAttribute('aria-current',on?'true':'false')}
}
// Four reusable slots. Reserve all matches first, so reverse scrolling
// never steals a visible neighbour's image or changes its click target.
let shelfDOM,paintedDock;
function movieCard(){
 const c=el('button','card'),pic=new Image(),overlay=el('div');
 pic.alt='';pic.decoding='async';pic.hidden=true;
 c.picture=pic;
 pic.onload=()=>{
  if(!c.pendingPic&&pic.naturalWidth&&pic.src===c.pictureURL)pic.hidden=false
 };
 pic.onerror=()=>{
  if(!c.pendingPic&&pic.complete&&!pic.naturalWidth&&pic.src===c.pictureURL){
   c.failed=true;pic.hidden=true
  }
 };
 c.provider=el('b');c.caption=el('span');overlay.append(c.provider,c.caption);
 c.append(pic,overlay);c.onclick=()=>play(c.movie);
 return c
}
function resetMovieArt(c){
 const pic=c.picture;
 pic.hidden=true;c.failed=false;c.pictureURL='';
 c.pendingPic=c.movie.image?pic:null;
 if(pic.hasAttribute('src'))pic.removeAttribute('src')
}
function bindMovie(c,x){
 const prev=c.movie;
 if(prev===x)return;
 c.movie=x;
 writeLabel(c.provider,service(x));writeLabel(c.caption,x.name||'');
 if(!prev||prev.image!==x.image||c.failed)resetMovieArt(c);
 if(x.progress>0){
  if(!c.track){
   c.track=el('div','track');
   c.track.style.cssText='top:auto;width:auto;height:.25vw;padding:0';
   c.track.appendChild(el('i'))
  }
  c.track.firstChild.style.width=Math.min(100,x.progress)+'%';
  if(!c.track.parentNode)c.appendChild(c.track)
 }else if(c.track?.parentNode)c.track.remove()
}
// Every key still changes selection immediately. Defer only image requests.
// A burst may cross many titles between two frames. Load the final window.
let shelfFrame=null;
function requestShelfPictures(){
 if(shelfFrame!==null||!shelfDOM.buttons.some(c=>c.pendingPic))return;
 shelfFrame=requestAnimationFrame(()=>{
  shelfFrame=null;
  if(!active||!shelfDOM)return;
  for(const c of shelfDOM.buttons){
   if(!c.pendingPic)continue;
   c.pictureURL=art(c.movie);c.pendingPic=null;c.picture.src=c.pictureURL
  }
 })
}
function shelfButtons(f,r,start){
 if(!shelfDOM){
  const heading=el('h2'),line=el('div','strip');
  shelfDOM={heading,line,buttons:[]};paintedDock=null;
  f.textContent='';f.append(heading,line)
 }
 const s=shelfDOM,count=Math.min(4,r.items.length-start);
 writeLabel(s.heading,r.name);
 if(count===s.buttons.length&&s.buttons.every((c,i)=>c.movie===r.items[start+i]))return s.buttons;
 const available=s.buttons.slice(),next=[];
 for(let i=0;i<count;i++){
  const m=r.items[start+i];
  const found=available.findIndex(c=>c.movie===m||sameMovie(c.movie,m));
  next.push(found<0?null:available.splice(found,1)[0])
 }
 // Detach only departing cards. Bind any free slots before creating more.
 for(const c of available)c.remove();
 for(let i=0;i<count;i++){
  if(!next[i])next[i]=available.pop()||movieCard();
  bindMovie(next[i],r.items[start+i])
 }
 s.line.style.justifyContent=count===4?'space-between':'flex-start';
 for(let i=0;i<count;i++){
  const c=next[i];c.style.marginRight=count<4?'1.5vw':'';
  if(s.line.children[i]!==c)s.line.insertBefore(c,s.line.children[i]||null)
 }
 s.buttons=next;return next
}
function dockButtons(f){
 if(paintedDock&&paintedDock.apps===dock)return paintedDock.buttons;
 if(paintedDock&&paintedDock.apps.length===dock.length&&dock.every((x,i)=>{
  const old=paintedDock.apps[i];
  return old.id===x.id&&old.name===x.name&&old.icon===x.icon&&old.service===x.service&&old.web===x.web
 })){paintedDock.apps=dock;return paintedDock.buttons}
 shelfDOM=null;f.textContent='';const line=el('div','strip');
 line.style.justifyContent=dock.length===6?'space-between':'flex-start';
 const buttons=dock.map((x,i)=>{
  const t=tile(x);if(dock.length<6)t.style.marginRight='1.35vw';
  t.onclick=()=>{if(idx===i)openApp(dock[i]);else{idx=i;slide=0;render()}};
  line.appendChild(t);return t
 });
 f.appendChild(line);paintedDock={buttons,apps:dock};return buttons
}
function render(pointer=false){
 deferredPaint=false;
 let f=$('footer'),a=dock[idx]||grid,lib=!!view;
 if(document.body.classList.contains('library')!==lib){
  document.body.classList.add('browsed');
  document.body.classList.toggle('library',lib)
 }
 focus($('#gear'),zone==='gear');focus($('#find'),zone==='find');
 if(!lib){
  let films=listFor(a).slice(0,6);if(slide>=films.length)slide=0;
  title(films[slide],a);
  let dots=$('#indicators');
  while(dots.childElementCount>films.length)dots.lastChild.remove();
  while(dots.childElementCount<films.length)dots.appendChild(el('b'));
  for(let i=0;i<films.length;i++)dots.children[i].classList.toggle('on',i===slide);
  dockButtons(f).forEach((t,i)=>focus(t,idx===i&&zone==='dock'));
  actions(zone==='hero'||zone==='save'?films[slide]:null);
 }else{
  let r=rows[row],m=r.items[col];title(m,a);actions(m);
  Array.from($('aside').children).forEach((b,i)=>focus(b,zone==='side'&&side===i));
  const start=pointer&&zone==='row'?Math.min(Number(f.dataset.start)||0,Math.max(0,r.items.length-4)):Math.max(0,Math.min(col-1,r.items.length-4));
  if(f.dataset.start!==String(start))f.dataset.start=start;
  shelfButtons(f,r,start).forEach((t,i)=>focus(t,zone==='row'&&i+start===col));
  requestShelfPictures()
 }
}
function play(m){if(!connected)return note("Интернет недоступен");if(m)tv.movie(m.url||m.target,m.pkg||(pkg(m.service)||{}).id||'')}
function sameMovie(a,b){return a.url? a.url===b.url : !!a.target&&a.target===b.target&&a.pkg===b.pkg}
let actionMovie=null;
function actions(m){
 const bar=$('#actions');
 if(!m){if(actionMovie){bar.textContent='';actionMovie=null}return}
 const saved=(prefs.saved||[]).some(x=>sameMovie(x,m));
 if(!actionMovie){
  const open=el('button'),heart=el('button');
  open.innerHTML=icon('play')+'Открыть';open.onclick=()=>play(actionMovie);
  heart.setAttribute('aria-label','Мой список');heart.innerHTML=icon('heart');
  heart.onclick=()=>bookmark(actionMovie);bar.append(open,heart)
 }
 actionMovie=m;
 focus(bar.firstChild,zone==='hero');focus(bar.lastChild,zone==='save');
 bar.lastChild.firstChild.style.fill=saved?'currentColor':'';
}
function bookmark(m){
 if(!m)return;let saved=prefs.saved||[],i=saved.findIndex(x=>sameMovie(x,m));
 const shelf=view&&rows[row]?.name;
 if(i<0)saved.unshift(m);else saved.splice(i,1);prefs.saved=saved.slice(0,50);save();rebuild();
 if(shelf){
  const next=rows.findIndex(r=>r.name===shelf);
  if(next>=0){
   row=next;
   const at=rows[row].items.findIndex(x=>sameMovie(x,m));
   col=at>=0?at:Math.min(col,rows[row].items.length-1)
  }
 }
 render();note(i<0?'Добавлено в мой список':'Убрано из списка',m.name||'',1)
}
function openApp(a){if(a===grid)allApps();else tv.launch(a.id)}
function library(name){
 if(!connected){note('Нет интернета · доступны установленные приложения');return}
 if(!rows.length){note('Пока нет подборок. Проверьте сеть');return}
 row=Math.max(0,rows.findIndex(r=>r.name===name));col=0;zone='row';view=1;render()
}
function goHome(){closeMenu();zone='dock';view=0;slide=0;render();schedule()}
function schedule(){clearInterval(rotate);if(!prefs.fixed&&active)rotate=setInterval(()=>{if(zone==='dock'&&!modal&&listFor(dock[idx]).length>1){slide++;render()}},10500)}
let timeTask,netTask;
function runTimers(){
 clearInterval(timeTask);clearInterval(netTask);
 if(active){timeTask=setInterval(clock,15000);netTask=setInterval(networkChanged,4000)}
}
function pauseUI(){
 flushArrows();
 lastHorizontal=-Infinity;$('footer').classList.remove('repeating');
 if(shelfFrame!==null){cancelAnimationFrame(shelfFrame);shelfFrame=null}
 // Native Home cancels downloads on pause. Unchanged rows now survive resume,
 // so explicitly requeue just incomplete images. Keep successfully decoded ones.
 if(shelfDOM)for(const c of shelfDOM.buttons){
  if(c.movie.image&&!c.pendingPic&&(c.failed||!c.picture.complete||!c.picture.naturalWidth))
   resetMovieArt(c)
 }
 active=false;clearInterval(timeTask);clearInterval(netTask);clearInterval(rotate);
 clearTimeout(dialTimer);clearTimeout(previewTask);clearTimeout(delay);artSeq++;recentPreviews.clear();
 if(modal&&(modal.learn!=null||modal.probe))closeMenu();
 if(modal?.lights){modal.lights.remove();modal.lights=null}
 const scene=$('#scene');while(scene.children.length>1)scene.removeChild(scene.firstChild);
 // The current poster is still displayed when the user returns. Retry an interrupted request.
 if(!scene.lastChild||!scene.lastChild.complete||scene.lastChild.src!==art({image:current}))current=''
}
// Orthographic projection of the Blender dial in its tilted face plane.
// Time comes from the same clock as the header. Only tick on an open dial.
let dialTimer;
function drawTime(m){
 clearTimeout(dialTimer);
 if(modal!==m||m.artName!=='clock'||!active)return;
 const t=new Date(),ms=t.getTime();
 const d=prefs.local?t:new Date(ms+4*3600000);
 const hours=prefs.local?d.getHours():d.getUTCHours();
 const minutes=prefs.local?d.getMinutes():d.getUTCMinutes();
 if(!m.dial){
  m.dial=el('canvas','hands');m.dial.width=m.dial.height=720;
  m.showcase.appendChild(m.dial)
 }
 const c=m.dial.getContext('2d'),unit=720/7.6;
 c.save();c.clearRect(0,0,720,720);c.translate(360,360);c.scale(unit,unit);
 c.transform(.918161,.129039,-.065833,.982022,-.168001,.059243);
 c.lineCap='round';
 function line(color,width,y,end){
  c.strokeStyle=color;c.lineWidth=width;c.beginPath();c.moveTo(0,y);c.lineTo(0,end);c.stroke()
 }
 function pin(color,r){
  c.fillStyle=color;c.beginPath();c.arc(0,0,r,0,Math.PI*2);c.fill()
 }
 function hand(deg,len,w){
  c.save();c.rotate(Math.PI*deg/180);
  line('#071326bb',w*1.22,.225,-len-.014);
  line('#b3cde6',w,.199,-len);line('white',w*.54,-.23,-len+.068);c.restore()
 }
 c.save();c.translate(0,1.137);c.rotate(Math.PI*t.getSeconds()/30);
 line('#ff725d',.042,.105,-.407);pin('#ff725d',.068);c.restore();
 hand(30*hours+minutes*.5,1.39,.193);hand(6*minutes,1.982,.13);
 pin('#eaf6ff',.173);pin('#eb6447',.096);c.restore();
 const stamp=('0'+hours).slice(-2)+':'+('0'+minutes).slice(-2);
 if($('#time').textContent!==stamp)clock();
 if(m.panel==='settings'){
  const status=$('.drawer .focus span');
  if(status&&status.textContent!==stamp)status.textContent=stamp
 }
 dialTimer=setTimeout(()=>drawTime(m),1005-ms%1000)
}
// Keep at most two previous local illustrations while Settings is visible.
// This deliberately excludes network posters and releases references on pause.
const recentPreviews=new Map();
let previewTask;
function closeMenu(){
 if(modal?.panel==='sound'&&tv.clearCard)tv.clearCard();
 clearTimeout(previewTask);clearTimeout(dialTimer);recentPreviews.clear();modal=null;$('#layer').innerHTML='';
 $('#layer').classList.remove('studio');document.body.classList.remove('inSettings')
}
// Shared local Blender renders. An app name or remote feed cannot select a path.
const panels={
 pair:['remote'],shortcuts:['remote'],learn:['remote'],probe:['remote'],
 settings:['wifi','remote','display','account','grid','display','clock','gear','gear'],
 av:['display','sound','display','sound'],sound:['sound'],stores:['account'],picks:['grid'],shopChoice:['account'],storeUpdates:['account'],system:['gear'],updates:['gear'],
 time:['clock','globe','clock','globe'],home:['display','display','grid','grid','grid','display']
};
function previewScene(){
 clearTimeout(previewTask);
 const m=modal;
 if(!m||!m.panel)return;
 const list=panels[m.panel],name=list[m.pos]||list[0],root=$('#layer');
 if(!m.showcase){
  root.classList.add('studio');document.body.classList.add('inSettings');
  m.showcase=el('div','showcase');m.showcase.setAttribute('aria-hidden','true');
  m.caption=el('div','caption');m.showcase.appendChild(m.caption);root.prepend(m.showcase)
 }
 writeLabel(m.caption,m.items[m.pos][0]);
 const now=performance.now(),rapid=now-(m.lastStep??-Infinity)<175;
 m.lastStep=now;
 if(m.artName===name){
  if(name==='clock')drawTime(m);
  highlightRemote(m);return
 }
 const reveal=()=>{
  const show=img=>{
   if(!active||modal!==m||(list[m.pos]||list[0])!==name||m.artName===name)return;
   recentPreviews.delete(name);
   if(m.image){
    m.image.remove();recentPreviews.set(m.artName,m.image);
    if(recentPreviews.size>2)recentPreviews.delete(recentPreviews.keys().next().value)
   }
   if(m.dial){m.dial.remove();m.dial=null;clearTimeout(dialTimer)}
   m.image=img;m.artName=name;m.showcase.prepend(img);
   if(name==='clock')drawTime(m);
   m.showcase.dataset.art=name;highlightRemote(m)
  };
  if(recentPreviews.has(name))return show(recentPreviews.get(name));
  // A cold WebView can receive several keys before the first WebP decodes.
  // A live request for the current selection already has a completion handler.
  if(m.loading===name)return;
  m.loading=name;
  const img=new Image();img.alt='';img.decoding='async';
  const done=()=>{if(m.loading===name)m.loading=null;img.onload=img.onerror=null};
  img.onerror=done;
  img.onload=()=>{done();show(img)};
  img.src=(location.protocol==='file:'?'../../Setup/assets/':'')+'intro/'+name+'.webp'
 };
 if(m.image||rapid)previewTask=setTimeout(reveal,rapid?145:75);else reveal()
}
function showPanel(s,title){
 s.tabIndex=-1;s.setAttribute('role','dialog');s.setAttribute('aria-modal','true');s.setAttribute('aria-label',title);
 $('#layer').appendChild(s);s.focus()
}
function changePanel(fn){
 // Keep the preview mounted until the destination knows which artwork it uses.
 const prev=modal;
 if(!prev?.artName)closeMenu();
 try{if(fn)fn()}finally{if(prev&&modal===prev)closeMenu()}
}
function menu(label,items,hint='',pos=0,wide=false,back=null,panel=null,state={}){
 if(!items.length){closeMenu();note('Список пока пуст');return}
 const next={label,items,hint,pos,wide,back,panel,...state};
 const list=panels[panel];
 if(modal?.artName&&list&&(list[pos]||list[0])===modal.artName){
  if(modal.panel==='sound'&&panel!=='sound'&&tv.clearCard)tv.clearCard();
  clearTimeout(previewTask);clearTimeout(dialTimer);
  for(const key of ['artName','image','caption','showcase','lights','dial'])next[key]=modal[key];
  $('#layer section')?.remove()
 }else closeMenu();
 modal=next;let s=el('section',wide?'wide':'drawer');
 if(next.showcase)s.classList.add('linked');
 if(!wide)s.appendChild(el('h3','','VΛRDEN   /   TV'));s.appendChild(el('h2','',label));
 let start=wide?Math.floor(pos/18)*18:0;
 items.slice(start,start+18).forEach(([name,fn,glyph,value],i)=>{let b=wide?tile(name):el('button');
 if(!wide){
  b.innerHTML=icon(glyph||'more');b.appendChild(el('strong','',name));if(value)b.appendChild(el('span','',value));
  let arrow=el('div');arrow.innerHTML=icon('back');arrow.firstChild.setAttribute('class','arrow');b.appendChild(arrow)
 }b.onclick=()=>{
  if(panel==='sound'){
   if(modal.pos!==i){focus(s.querySelectorAll('button')[modal.pos],false);focus(b,true);modal.pos=i;previewScene()}
   return fn()
  }
  changePanel(fn)
 };focus(b,i+start===pos);s.appendChild(b)});
 if(wide&&items.length>18)hint+='     ·     '+(1+Math.floor(pos/18))+' / '+Math.ceil(items.length/18);if(hint)s.appendChild(el('p','',hint));showPanel(s,label);previewScene()
}
function pin(a){
 let order=dock.filter(x=>x!==grid&&x.id!==a.id).map(x=>x.id);prefs.pins=[a.id,...order].slice(0,5);save();syncFeeds();idx=slide=0;goHome()
}
function options(a){
 if(a===grid)return settings();
 menu(a.name,[['Открыть',()=>openApp(a)],['Поставить первым',()=>pin(a)],['Все приложения',allApps],['Настройки',settings]])
}
function allApps(){
 menu('Приложения',apps.concat([{id:'settings',name:'Настройки Android',service:'grid'}]).map(a=>[a,()=>tv.launch(a.id)]),'OK — открыть    ·    Меню — поставить первым',0,true)
}
// Match launchable packages, never labels from other apps. Store availability and
// support for this particular TV are decided by the installed store itself.
const playId='com.android.vending';
const tvPicks=[
 ['Wink','ru.rt.video.app.tv'],['Кинопоиск','ru.kinopoisk.tv'],
 ['Иви','ru.ivi.client'],['Okko','tv.okko.androidtv'],
 ['VK Видео','com.vk.tv'],['RUTUBE','ru.rutube.app.tv'],
 ['Яндекс Браузер для ТВ','com.yandex.browser.tv'],['Google Chrome','com.android.chrome']
];
const launchable=id=>apps.some(a=>a.id===id);
const rustoreId=()=>['ru.vk.store.tv','ru.vk.store'].find(launchable);
function availableShops(id){
 const shops=[],ru=rustoreId();
 if(launchable(playId))shops.push(['Google Play',playId]);
 if(ru&&id!=='com.android.chrome')shops.push(['RuStore',ru]);
 return shops
}
function suggestPicks(){
 if(!active||!connected||modal||prefs.picksSeen||prefs.hideNetwork||!availableShops().length)return false;
 prefs.picksSeen=true;save();
 if(tvPicks.every(([,id])=>launchable(id)))return false;
 note('Приложения для ТВ','Настройки → Аккаунты и магазины',1);
 return true
}
function stores(pos=0){
 const ru=rustoreId(),count=tvPicks.filter(([,id])=>launchable(id)).length;
 function launchStore(name,id){
  if(id&&launchable(id))tv.launch(id);else note(name+' не найден в списке приложений')
 }
 menu('Аккаунты и магазины',[
  ['Войти в Google',()=>tv.launch('google'),'store'],
  ['Google Play',()=>launchStore('Google Play',playId),'store',launchable(playId)?'':'Не найден'],
  ['RuStore',()=>launchStore('RuStore',ru),'store',ru?'':'Не найден'],
  ['Аккаунты Android',()=>tv.launch('accounts'),'gear'],
  ['Приложения для ТВ',()=>picks(),'grid',count+' из '+tvPicks.length],
  ['Автообновление приложений',()=>storeUpdates(),'sync']
 ],'Для входа откроется системное окно Android.',pos,false,()=>settings(3),'stores')
}
function picks(pos=0){
 if(!prefs.picksSeen){prefs.picksSeen=true;save()}
 const items=tvPicks.map(([name,id],i)=>{
  const ready=launchable(id),shop=availableShops(id).length;
  const action=ready?'Открыть':!connected?'Нет сети':shop?'В магазин':'Нет магазина';
  return [name,()=>{
   if(launchable(id)){picks(i);tv.launch(id)}
   else shopChoice(i)
  },ready?'play':'store',action]
 });
 const hint=!connected?'Для установки подключите интернет.':!availableShops().length?
  'Google Play и RuStore не найдены. Уже установленные приложения можно открыть.':
  'Установку подтвердите в магазине. Доступность зависит от модели ТВ и региона.';
 menu('Приложения для ТВ',items,hint,pos,false,()=>stores(4),'picks')
}
function shopChoice(i,pos=0){
 const [name,id]=tvPicks[i];
 if(launchable(id))return picks(i);
 const shops=availableShops(id);
 let items,hint;
 if(!connected){
  items=[['Подключить интернет',()=>{picks(i);tv.launch('wifi')},'wifi']];
  hint='После подключения выберите приложение ещё раз.'
 }else if(!shops.length){
  items=[['Проверить приложения',()=>{picks(i);tv.launch('apps-panel')},'grid']];
  hint=id==='com.android.chrome'?'Google Play не найден. Версия Chrome для этой приставки может быть недоступна.':
    'Google Play и RuStore не найдены. Проверьте, включён ли магазин в настройках Android.'
 }else{
  items=shops.map(([title,store])=>[title,()=>{
   picks(i);
   if(tv.listing)tv.listing(store,id);else tv.launch(store)
  },'store',store===playId&&['tv.okko.androidtv','ru.rutube.app.tv'].includes(id)?'Поиск':'Карточка']);
  hint=id==='com.android.chrome'?'Проверьте доступность Chrome для этой приставки и поддержку пульта.':
   'Выберите магазин. Установку нужно подтвердить в нём.'
 }
 menu(name,items,hint,Math.min(pos,items.length-1),false,()=>picks(i),'shopChoice',{pick:i})
}
function storeUpdates(pos=0){
 const shops=availableShops();
 const items=shops.map(([name,id],i)=>[name,()=>{storeUpdates(i);tv.launch(id)},'store']);
 if(!items.length)items.push(['Проверить приложения',()=>tv.launch('apps-panel'),'grid']);
 const tips=[];
 if(launchable(playId))tips.push('Google Play → Настройки → Автообновление приложений.');
 if(rustoreId())tips.push('RuStore для ТВ → Автообновление приложений → Вкл.');
 menu('Автообновление',items,tips.join('\n')||'Google Play и RuStore не найдены. Проверьте, включён ли магазин.',Math.min(pos,items.length-1),false,()=>stores(5),'storeUpdates')
}
function syncShops(){
 const m=modal;
 if(m?.panel==='stores')stores(m.pos);
 else if(m?.panel==='picks')picks(m.pos);
 else if(m?.panel==='shopChoice')shopChoice(m.pick,m.pos);
 else if(m?.panel==='storeUpdates')storeUpdates(m.pos)
}
function settings(pos=0,fromStatus=false){
 if(!fromStatus&&tv.requestSystem)tv.requestSystem();
 sys=details();
 const items=[
 ['Сеть и интернет',()=>tv.launch('wifi'),'wifi',connected?(sys.network||'В сети'):'Офлайн'],
 ['Пульты и Bluetooth',()=>remotes(),'bt'],
 ['Экран и звук',av,'tv',sys.mode],
 ['Аккаунты и магазины',stores,'store'],
 ['Приложения',()=>tv.launch('apps-panel'),'grid'],
 ['Главный экран',()=>display(),'home'],
 ['Дата, время и язык',timePanel,'clock',$('#time').textContent],
 ['Система',systemPanel,'gear',sys.name],
 ['Все настройки Android',()=>tv.launch('settings'),'more']
 ];
 // Keep the drawer, focus and illustration while a slow system query finishes.
 if(modal?.panel==='settings'&&modal.pos===pos){
  const buttons=$('.drawer').querySelectorAll('button');
  items.forEach((item,i)=>{
   let value=buttons[i].querySelector('span');
   if(!item[3]){if(value)value.remove();return}
   if(!value){
    value=el('span');buttons[i].insertBefore(value,buttons[i].lastChild)
   }
   writeLabel(value,item[3])
  });
  modal.items=items;
  return
 }
 menu('Настройки',items,'VΛRDEN TV   ·   0.11   /   Разработка',Number.isInteger(pos)?pos:0,false,null,'settings')
}
function av(pos=0){menu('Экран и звук',[
 ['Изображение',()=>tv.launch('screen'),'tv'],['Звуковой выход',()=>tv.launch('sound'),'audio'],
 ['Специальные возможности',()=>tv.launch('access'),'gear'],
 ['Звуки и уведомления',soundsPanel,'audio']
 ],sys.mode?'Текущий режим Android   ·   '+sys.mode:'Выберите режим в настройках устройства.',Number.isInteger(pos)?pos:0,false,()=>settings(2),'av')}
function soundsPanel(){
 const enabled=k=>prefs[k]?'Выкл':'Вкл';
 function toggle(k){
  prefs[k]=!prefs[k];save();
  const i=modal.pos;
  modal.items[i][3]=enabled(k);
  writeLabel($('section').querySelectorAll('button')[i].querySelector('span'),enabled(k));
  if(tv.clearCard)tv.clearCard();
  if(k==='silentKeys'&&!prefs[k]&&tv.cue)tv.cue(1)
 }
 menu('Звуки и уведомления',[
  ['Показать громкость',()=>tv.volume?tv.volume():note('Громкость','Регулируется на устройстве'),'audio'],
  ['Звуки пульта',()=>toggle('silentKeys'),'audio',enabled('silentKeys')],
  ['Сигнал VΛRDEN',()=>toggle('silentNotices'),'info',enabled('silentNotices')],
  ['Сообщения о сети',()=>toggle('hideNetwork'),'wifi',enabled('hideNetwork')],
  ['Пример уведомления',()=>note('VΛRDEN TV',prefs.silentNotices?'Уведомления без звука':'Уведомления со звуком',1,true),'check'],
  ['Звуковой выход',()=>tv.launch('sound'),'gear']
 ],'Для главного экрана. Звук приложений настраивается отдельно.',0,false,()=>av(3),'sound')
}
function systemPanel(){
 sys=details();
 menu('Система',[
 ['Об устройстве',()=>tv.launch('about'),'info',sys.version?'Android '+sys.version:''],
 ['Хранилище',()=>tv.launch('storage'),'disk'],
 ['Обновление системы',updatePanel,'sync'],
 ['Настройки Android',()=>tv.launch('settings'),'gear']
 ],[sys.name,sys.build].filter(Boolean).join('   ·   '),0,false,()=>settings(7),'system')
}
function updatePanel(){
 sys=details();
 let drives=typeof sys.removable==='number'?'Съёмных разделов в Android — '+sys.removable+'. ':'';
 menu('Обновление системы',[
 ['Настройки обновлений',()=>tv.launch('updates'),'sync'],
 ['Проверить хранилище',()=>tv.launch('storage'),'disk'],
 ['Статус и отмена',()=>tv.launch('update-status'),'info'],
 ['Назад',systemPanel,'back']
 ],drives+'Подготовленное обновление можно отменить до перезагрузки, если это поддерживает Android.',0,false,systemPanel,'updates')
}
function timePanel(pos=0){
 menu('Дата, время и язык',[
 ['Дата и часовой пояс',()=>tv.launch('clock'),'clock',sys.tz],
 ['Язык и регион',()=>tv.launch('locale'),'gear'],
 ['Часы на главной',()=>{prefs.local=!prefs.local;save();clock();timePanel(2)},'clock',prefs.local?'Системные':'Самара'],
 ['Погода Самары',()=>{prefs.hideWeather=!prefs.hideWeather;prefs.weatherChoice=true;save();if(tv.weather)tv.weather(!prefs.hideWeather);clock();timePanel(3)},'info',prefs.hideWeather?'Выкл':'Вкл']
 ],'Источник погоды — Open-Meteo. Координаты устройства не нужны.',pos,false,()=>settings(6),'time')
}
function display(pos=0){
 function flip(k,p){prefs[k]=!prefs[k];save();syncFeeds();display(p)}
 menu('Главный экран',[
 ['Автосмена афиш',()=>flip('fixed',0),'sync',prefs.fixed?'Выкл':'Вкл'],
 ['Облегчённый режим',()=>flip('light',1),'tv',prefs.light?'Вкл':'Выкл'],
 ['Фон без рекомендаций',()=>{flip('plain',2);wallpaper(!lastMovie)},'grid',prefs.plain?'Однотонный':'Иллюстрации'],
 ['Обновить подборки',()=>{if(connected)tv.reload();note(connected?'Обновляем рекомендации':'Нет подключения к интернету')},'sync'],
 ['Вернуть порядок приложений',()=>{prefs.pins=[];save();syncFeeds();idx=0;goHome()},'grid'],
 ['Выбор главного экрана',()=>tv.launch('home'),'home']
 ],'При быстрой прокрутке загружаем меньше промежуточных афиш. Качество картинки сохраняется.',pos,false,()=>settings(5),'home')
}
const layout=['АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ-.,','ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'];
let query='',lang=0;
function search(){query='';lang=0;findScreen(0)}
function findScreen(pos){
 let found=[],seen=new Set(),term=query.trim().toLowerCase().replace(/ё/g,'е');
 function match(t){return t.toLowerCase().replace(/ё/g,'е').includes(term)}
 for(const a of apps){
  if(match(a.name))found.push([a.name,()=>tv.launch(a.id)]);
  if(found.length===5)break
 }
 if(connected&&found.length<5){
  searchRows:for(let r of rows)for(let item of r.items){
   let id=item.url||item.target;if(!item.name||seen.has(id)||!match(item.name))continue;
   seen.add(id);found.push([item.name+'   ·   '+service(item),()=>play(item)]);
   if(found.length===5)break searchRows
  }
 }
 const fresh=!modal?.search;
 if(fresh){
  closeMenu();
  const s=el('section','finder'),cols=el('div','cols'),kb=el('div','keys'),hits=el('div','hits');
  const heading=el('h2'),hint=el('p');
  cols.append(kb,hits);s.append(heading,cols,hint);
  const m=modal={search:true,section:s,heading,hint,hits,letters:[],results:[],empty:el('p','','Совпадений пока нет')};
  for(let i=0;i<39;i++){
   const b=el('button',i>35?'long':'');
   b.onclick=()=>{if(modal===m){m.pos=i;searchKey('Enter')}};
   m.letters.push(b);kb.appendChild(b)
  }
 }
 const m=modal;
 if(m.lang!==lang){
  m.lang=lang;
  m.keys=Array.from(layout[lang]).concat([lang?'АБВ':'ABC / 123','Пробел','Стереть']);
  m.keys.forEach((v,i)=>writeLabel(m.letters[i],v))
 }
 if(pos>=39+found.length)pos=0;
 m.found=found;m.pos=pos;
 writeLabel(m.heading,query?query+'▏':'Поиск фильмов и приложений');
 writeLabel(m.hint,connected?'Поиск по установленным приложениям и загруженным подборкам':'Офлайн · поиск по установленным приложениям');
 if(found.length)m.empty.remove();
 for(let i=found.length;i<m.results.length;i++)m.results[i].remove();
 if(!found.length&&!m.empty.parentNode)m.hits.appendChild(m.empty);
 found.forEach(([label],i)=>{
  if(!m.results[i]){
   const b=m.results[i]=el('button');
   b.onclick=()=>{if(modal===m&&m.found[i]){m.pos=39+i;searchKey('Enter')}}
  }
  const b=m.results[i];
  writeLabel(b,label);if(!b.parentNode)m.hits.appendChild(b);
 });
 const selected=m.letters[pos]||m.results[pos-39];
 if(m.selected!==selected){
  if(m.selected)focus(m.selected,false);
  focus(selected,true);m.selected=selected
 }
 if(fresh)showPanel(m.section,'Поиск фильмов и приложений')
}
function searchKey(k){
 let {pos:p,keys,found}=modal;if(k==='Escape')return closeMenu();
 if(k==='Enter'){
  if(p>=39){let hit=found[p-39];closeMenu();if(hit)hit[1]();return}
  if(p===36)lang=1-lang;else if(p===38)query=query.slice(0,-1);else if(query.length<24)query+=p===37?' ':keys[p];
  return findScreen(p)
 }
 let q=p;
 if(p>=39){
  if(k==='Left')q=p===43?38:(p-39)*9+8;
  if(k==='Up'&&p>39)q--;if(k==='Down'&&p<38+found.length)q++
 }else{
  let r=p<36?Math.floor(p/9):4, c=p<36?p%9:(p-36)*3+1;
  if(k==='Up'&&r)q=(r-1)*9+c;
  if(k==='Down'&&r<4)q=r===3?36+Math.floor(c/3):p+9;
  if(k==='Left'&&(p<36?c>0:p>36))q--;
  if(k==='Right'){
   if(p<36?c<8:p<38)q++;else if(found.length)q=39+Math.min(r,found.length-1)
  }
 }
 if(q!==p){let b=$('.finder').querySelectorAll('button');focus(b[p],false);focus(b[q],true);modal.pos=q;modal.selected=b[q]}
}
const nav=[['home',goHome],['find',search],['grid',allApps],['heart',()=>rows.some(r=>r.name==='Мой список')?library('Мой список'):note('Добавьте фильм кнопкой ♡')],['gear',settings]];
nav.forEach(([k,fn])=>{let t=el('button');t.innerHTML=icon(k);t.onclick=fn;$('aside').appendChild(t)});
$('#gear').setAttribute('aria-label','Настройки');
$('#find').setAttribute('aria-label','Поиск');
$('#gear').innerHTML=icon('gear');$('#gear').onclick=()=>settings();$('#find').innerHTML=icon('find');$('#find').onclick=search;
// Android delivers separate evaluateJavascript calls even within one frame.
// Advance the real selection on every event. Show the first step immediately
// and paint the last step once before the next frame. OK/Back must see it too.
let lastHorizontal=-Infinity,arrowFrame=null,deferredPaint=false;
function flushArrows(){
 if(arrowFrame!==null)cancelAnimationFrame(arrowFrame);
 arrowFrame=null;
 if(deferredPaint)render()
}
function arrowPaint(){
 arrowFrame=null;
 if(deferredPaint&&active)render()
}
function key(k,hardware=false){
 if(!active)return;
 const horizontal=hardware&&!modal&&(zone==='row'||zone==='dock')&&(k==='Left'||k==='Right');
 if(!horizontal)flushArrows();
 if(!modal){
  const moving=(zone==='row'||zone==='dock')&&(k==='Left'||k==='Right');
  const now=performance.now();
  $('footer').classList.toggle('repeating',moving&&now-lastHorizontal<180);
  lastHorizontal=moving?now:-Infinity
 }
 if(tv.cue&&!prefs.silentKeys&&!(horizontal&&arrowFrame!==null)){
  if(k==='Escape')tv.cue(2);
  else if(k==='Enter'||k==='Menu'||k==='Settings'){
   if(!(modal?.panel==='sound'&&[1,2,4].includes(modal.pos)))tv.cue(1)
  }else if(['Up','Down','Left','Right','PageDown','PageUp'].includes(k))tv.cue(0)
 }
 interacted=true;
 if(remoteAction(k))return;
 if(k==='PageUp'||k==='PageDown'){
  const up=k==='PageUp';
  if(modal?.wide){
   const m=modal,pos=Math.min(m.items.length-1,Math.max(0,m.pos+(up?-18:18)));
   return menu(m.label,m.items,m.hint,pos,true,m.back)
  }
  k=modal||view?(up?'Up':'Down'):(up?'Left':'Right')
 }
 if(modal&&modal.search)return searchKey(k);
 if(modal){
  let {label,items,hint,pos,wide}=modal;
  if(k==='Escape')return changePanel(modal.back);
  if(k==='Enter'){$('section .focus').click();return}
  if(k==='Menu'&&wide){let a=items[pos][0];closeMenu();return a.id==='settings'?settings():options(a)}
  let n=wide?6:1,step=({Left:-1,Right:1,Up:-n,Down:n})[k]||0;
  let next=Math.max(0,Math.min(items.length-1,pos+step));
  if(pos===next)return;
  if(wide&&Math.floor(next/18)!==Math.floor(pos/18))return menu(label,items,hint,next,wide,modal.back);
  const section=$('section'),buttons=section.querySelectorAll('button');
  // Repeats arrive before the preceding 160 ms zoom finishes. Snap only
  // those intermediate focus moves. Single presses keep the original easing.
  if(modal.panel)section.classList.toggle('repeating',performance.now()-(modal.lastStep??-Infinity)<140);
  focus(buttons[pos%18],false);focus(buttons[next%18],true);modal.pos=next;previewScene();return
 }
 schedule();
 if(k==='Escape')return goHome();
 if(k==='Menu')return zone==='dock'?options(dock[idx]):settings();
 let r=rows[row],films=listFor(dock[idx]).slice(0,6);
 if(zone==='dock'){
  if(k==='Enter')return openApp(dock[idx]);
  if(k==='Down')return library();
  if(k==='Up')zone=films.length?'hero':'gear';
  if(k==='Left'||k==='Right'){idx=(idx+dock.length+(k==='Left'?-1:1))%dock.length;slide=0}
 }else if(zone==='gear'){
  if(k==='Enter')return settings();
  if(k==='Down')zone=view?'row':'dock';
  if(k==='Left')zone='find';
 }else if(zone==='find'){
  if(k==='Enter')return search();
  if(k==='Right')zone='gear';
  if(k==='Down'||k==='Left')zone=view?'row':'dock';
 }else if(zone==='hero'||zone==='save'){
  if(k==='Enter')return zone==='hero'?play(lastMovie):bookmark(lastMovie);
  if(k==='Up')zone='gear';
  if(k==='Down')zone=view?'row':'dock';
  if(k==='Right'){if(zone==='save'&&!view&&films.length){slide=(slide+1)%films.length;zone='hero'}else zone='save'}
  if(k==='Left'){if(zone==='save')zone='hero';else if(view)zone='side';else if(films.length)slide=(slide+films.length-1)%films.length}
 }else if(zone==='row'){
  if(k==='Up'){if(!row)zone='hero';else{row--;col=0}}
  if(k==='Down'&&row<rows.length-1){row++;col=0}
  if(k==='Left'){if(col)col--;else{zone='side';side=0}}
  if(k==='Right'&&col<r.items.length-1)col++;
  if(k==='Enter')return play(lastMovie)
 }else if(zone==='side'){
  if(k==='Right')zone='row';
  if(k==='Down')side=Math.min(side+1,nav.length-1);
  if(k==='Up')side=Math.max(0,side-1);
  if(k==='Enter')return nav[side][1]()
 }
 if(horizontal){
  if(arrowFrame!==null){deferredPaint=true;return}
  arrowFrame=requestAnimationFrame(arrowPaint)
 }
 render()
}
document.addEventListener('pointerdown',flushArrows,true);
document.addEventListener('click',e=>{
 if(active&&e.isTrusted&&tv.cue&&!prefs.silentKeys&&modal?.panel!=='sound')tv.cue(1)
},true);
document.onkeydown=e=>{
 let k=e.key.replace('Arrow','').replace('ContextMenu','Menu');
 if(k==='BrowserBack'||k==='Backspace')k='Escape';
 if(['Up','Down','Left','Right','Enter','Escape','Menu','PageUp','PageDown'].includes(k)){
  e.preventDefault();key(k)
 }
};
runTimers();refresh();
