'use strict';
// Local to VΛRDEN Home. Android owns the input method and all global shortcuts.
const shortcuts=[
 ['wink','Wink',-.485,1.55],['vk','VK Видео',.485,1.55],
 ['rutube','RUTUBE',-.485,2.085],['usb','USB',.485,2.085]
];
const pairHelp='Поднесите пульт к приставке на расстояние до 30 см. Удерживайте ОК и Назад вместе. Когда индикатор замигает, отпустите обе кнопки.';
const remotePoints={
 Enter:[0,-1.255,.334],Escape:[-.607,-.353,.228],Settings:[.607,-2.175,.225],
 Bookmarks:[-.607,-2.175,.225],Menu:[0,.945,.216],
 Up:[0,-1.795,.155],Down:[0,-.715,.155],Left:[-.541,-1.255,.155],Right:[.541,-1.255,.155],
 PageUp:[.607,.336,.19],PageDown:[.607,.99,.19],Pointer:[.607,-3.12,.226]
};
const remoteNames={Enter:'ОК',Escape:'Назад',Settings:'Настройки',Bookmarks:'Закладка',Menu:'Меню',
 Up:'Вверх',Down:'Вниз',Left:'Влево',Right:'Вправо',PageUp:'P +',PageDown:'P −',Pointer:'Мышь'};
function highlightRemote(m){
 if(m.artName!=='remote'){
  if(m.lights){m.lights.remove();m.lights=null}
  return
 }
 if(m.panel==='pair'){
  const tip=$('.drawer p');
  if(tip)tip.textContent=[pairHelp,'Откройте настройки Bluetooth, чтобы выбрать устройство.',
   'Назначьте кнопки Wink, VK Видео, RUTUBE и USB для главного экрана.',
   'Проверьте, какие нажатия пульта передаёт Android.'][m.pos]
 }
 let points=[],label='';
 const slot=m.learn!=null?m.learn:m.panel==='shortcuts'?m.pos:null;
 if(slot!=null&&shortcuts[slot]){
  const [,title,x,y]=shortcuts[slot];points=[[x,y,.39,.218]];label=title
 }else if(m.probe){
  if(remotePoints[m.probe])points=[remotePoints[m.probe]];
  else if(Number.isInteger(m.testSlot)){const s=shortcuts[m.testSlot];points=[[s[2],s[3],.39,.218]]}
  label=remoteNames[m.probe]||m.probe
 }else if(m.panel==='pair'&&m.pos===0){
  points=[remotePoints.Enter,remotePoints.Escape];label='ОК   +   Назад'
 }
 if(label)m.caption.textContent=label;
 if(!points.length){
  if(m.lights){m.lights.remove();m.lights=null}
  return
 }
 if(!m.lights){
  const canvas=el('canvas','keylights');canvas.width=canvas.height=864;
  m.showcase.appendChild(canvas);m.lights=canvas
 }
 const c=m.lights.getContext('2d');
 c.setTransform(1,0,0,1,0,0);c.clearRect(0,0,864,864);
 c.setTransform(99.17454,32.22376,-26.44197,104.1764,415.8031,436.80452);
 for(const [x,y,r,h] of points){
  c.beginPath();
  if(h){c.moveTo(x-r+h,y-h);c.lineTo(x+r-h,y-h);c.arc(x+r-h,y,h,-Math.PI/2,Math.PI/2);
   c.lineTo(x-r+h,y+h);c.arc(x-r+h,y,h,Math.PI/2,Math.PI*1.5);c.closePath()}
  else c.arc(x,y,r,0,Math.PI*2);
  c.fillStyle='#39dfff35';c.fill();
  for(const [w,color] of [[.135,'#19dfff51'],[.065,'#103559'],[.041,'#65f5ff']]){
   c.lineWidth=w;c.strokeStyle=color;c.stroke()
  }
 }
}
function remotes(pos=0){
 menu('Пульты и Bluetooth',[
  ['Подключить пульт',()=>tv.launch('pair'),'bt'],
  ['Устройства Bluetooth',()=>tv.launch('bt'),'bt'],
  ['Кнопки быстрого доступа',()=>shortcutsMenu(),'grid'],
  ['Проверить кнопки',probeRemote,'check']
 ],pairHelp,pos,false,()=>settings(1),'pair')
}
function shortcutsMenu(pos=0){
 menu('Кнопки быстрого доступа',shortcuts.map(([id,label],i)=>[
  label,()=>learnShortcut(i),i===3?'disk':'play',prefs.keys?.[id]?'Назначено':'Выбрать'
 ]),'Выберите кнопку в списке. Она подсветится на изображении. Назначения действуют на главном экране VΛRDEN.',pos,false,()=>remotes(2),'shortcuts')
}
function learnShortcut(slot){
 const [id,title]=shortcuts[slot];
 let items=[['Отмена',()=>shortcutsMenu(slot),'back']];
 if(prefs.keys?.[id])items.push(['Снять назначение',()=>{delete prefs.keys[id];save();shortcutsMenu(slot)},'more']);
 menu('Нажмите «'+title+'»',items,'Нажмите подсвеченную кнопку на пульте. Если Android сам открывает приложение, оставьте штатное действие.',0,false,()=>shortcutsMenu(slot),'learn',{learn:slot})
}
const probeHelp='Нажимайте стрелки или кнопки быстрого доступа. Для выхода нажмите ОК или Назад. Системные кнопки могут обрабатываться самим Android.';
function probeRemote(){
 menu('Проверка пульта',[['Завершить проверку',()=>remotes(3),'back']],
  probeHelp,0,false,()=>remotes(3),'probe',{probe:'Жду нажатия'});
 $('.drawer p').setAttribute('aria-live','polite')
}
function runShortcut(id){
 if(id==='usb')return tv.launch('storage');
 const item=shortcuts.find(s=>s[0]===id);if(!item)return;
 const app=apps.find(a=>!a.web&&(a.service===id||(id==='rutube'&&/rutube|рутуб/i.test(a.name+' '+a.id))));
 if(app)tv.launch(app.id);else note(item[1]+' не найдено среди установленных приложений')
}
function remoteSignal(vendor,device,keyCode,scanCode){
 if(!active)return;
 flushArrows();
 const signal=[vendor,device,keyCode,scanCode].join('/');
 const slot=shortcuts.findIndex(([id])=>prefs.keys?.[id]===signal);
 if(modal?.probe){
  modal.testSlot=slot>=0?slot:null;
  modal.probe=slot>=0?shortcuts[slot][1]:'Без назначения';
  $('.drawer p').textContent=modal.probe+'. Код '+keyCode+', скан-код '+scanCode+'. Для выхода нажмите ОК или Назад.';
  highlightRemote(modal);return
 }
 if(modal?.learn!=null){
  const next=modal.learn;
  if(slot!==-1&&slot!==next)return note('Уже назначено для '+shortcuts[slot][1]+'. Сначала снимите назначение.');
  prefs.keys=Object.assign({},prefs.keys,{[shortcuts[next][0]]:signal});
  save();shortcutsMenu(next);note('Назначено  ·  '+shortcuts[next][1]);return
 }
 if(slot!==-1)runShortcut(shortcuts[slot][0]);
 else note('Для назначения откройте «Пульты и Bluetooth»')
}
function remoteAction(k){
 if(modal?.probe&&k!=='Enter'&&k!=='Escape'){
  if(remotePoints[k]){modal.probe=k;modal.testSlot=null;$('.drawer p').textContent=probeHelp;highlightRemote(modal)}
  return true
 }
 if(k==='Settings'){settings();return true}
 if(k==='Search'){search();return true}
 if(k==='Bookmarks'){
  closeMenu();
  if(rows.some(r=>r.name==='Мой список'))library('Мой список');else note('В «Моём списке» пока нет фильмов');
  return true
 }
 return false
}
// One logical selection for the pointer, D-pad and keyboard. Moving across
// a shelf must never rebuild the button directly under a mouse press.
function hoverTV(b){
 if(!active||!b||!b.isConnected)return;
 flushArrows();
 if(modal){
  if(!b.closest('section')||modal.probe)return;
  const buttons=Array.from($('section').querySelectorAll('button'));
  const index=buttons.indexOf(b);if(index<0)return;
  const start=modal.wide?Math.floor(modal.pos/18)*18:0;
  if(index+start===modal.pos)return;
  focus(buttons[modal.pos-start],false);focus(b,true);modal.pos=index+start;
  if(modal.search)modal.selected=b;else previewScene();
  return
 }
 const list=parent=>Array.from(parent.querySelectorAll('button')).indexOf(b);
 let next;
 if(b.id==='gear'||b.id==='find')next=b.id;
 else if(b.closest('aside')){next='side';side=list($('aside'))}
 else if(b.closest('#actions'))next=list($('#actions'))?'save':'hero';
 else if(b.closest('footer')){
  if(view){
   const start=Number($('footer').dataset.start)||0;
   const candidate=start+list($('footer'));
   if(zone==='row'&&candidate===col)return;
   col=candidate;next='row'
  }else{
   const i=list($('footer'));if(i<0||!dock[i])return;
   if(idx===i&&zone==='dock')return;
   if(idx!==i)slide=0;idx=i;next='dock'
  }
 }else return;
 const old=zone;zone=next;interacted=true;
 if(zone==='dock'||zone==='row'||old==='row'||old==='dock')schedule();
 if(zone==='dock'||zone==='row'){render(true);return}
 for(const button of document.querySelectorAll('button.focus'))if(button!==b)focus(button,false);
 focus(b,true)
}
document.addEventListener('pointermove',ev=>{
 if(ev.pointerType==='touch'||ev.buttons)return;
 const b=ev.target.closest('button');
 if(modal?.probe&&modal.probe!=='Pointer'){modal.probe='Pointer';modal.testSlot=null;$('.drawer p').textContent=probeHelp;highlightRemote(modal)}
 if(b&&!b.classList.contains('focus'))hoverTV(b)
},{passive:true});
document.addEventListener('contextmenu',ev=>{ev.preventDefault();if(active)key('Escape')});
let lastWheel=-Infinity;
document.addEventListener('wheel',ev=>{
 ev.preventDefault();if(!active||(!ev.deltaY&&!ev.deltaX))return;
 let now=performance.now();if(now-lastWheel<85)return;lastWheel=now;
 const dx=Math.abs(ev.deltaX)>Math.abs(ev.deltaY);
 const forward=(dx?ev.deltaX:ev.deltaY)>0;
 if(modal?.wide){
  const m=modal,offset=forward?18:-18;
  let page=Math.max(0,Math.min(Math.floor((m.items.length-1)/18)*18,Math.floor(m.pos/18)*18+offset));
  if(page!==Math.floor(m.pos/18)*18)menu(m.label,m.items,m.hint,page,true,m.back);
  return
 }
 const horizontal=dx||(!modal&&(zone==='dock'||zone==='row'||zone==='hero'||zone==='save'));
 key(horizontal?(forward?'Right':'Left'):(forward?'Down':'Up'))
},{passive:false});
