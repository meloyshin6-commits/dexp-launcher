/* Same wordmark at all display densities. The PNG patch sits over #050813. */
function frame(canvas,n){
 const c=canvas.getContext('2d',{alpha:false}),t=Math.min(n/44,1),cycle=(Math.max(n-44,0)%48)/48;
 const clamp=x=>Math.min(1,Math.max(0,x)),ease=x=>1-Math.pow(1-clamp(x),3);
 c.fillStyle='#050813';c.fillRect(0,0,720,224);
 let halo=c.createRadialGradient(0,0,0,0,0,1);
 halo.addColorStop(0,'rgba(63,148,255,.21)');halo.addColorStop(.57,'rgba(49,87,211,.08)');halo.addColorStop(1,'rgba(22,68,124,0)');
 c.save();c.translate(360,110);c.scale(350,110);c.globalAlpha=ease(t*2);c.fillStyle=halo;c.fillRect(-1,-1,2,2);c.restore();
 const strokes=['M0 0 L27 56 L54 0','M0 56 L27 0 L54 56','M0 56 V0 H32 C57 0 57 30 32 30 H2 M27 30 L50 56','M0 56 V0 H17 C62 0 62 56 17 56 Z','M44 0 H0 V56 H44 M2 28 H37','M0 56 V0 L48 56 V0'];
 strokes.forEach((s,i)=>{
  let p=ease((t-i*.045)/.74);if(!p)return;
  c.save();c.translate(360+(i-2.5)*(83+19*(1-p))-25,70+(1-p)*10);c.lineJoin='bevel';c.lineCap='square';c.lineWidth=7;
  let col=c.createLinearGradient(0,0,44,58);col.addColorStop(0,'#f8fdff');col.addColorStop(1,i===1?'#67edff':'#b9d1ff');
  c.strokeStyle=col;c.globalAlpha=p;c.shadowBlur=15*(1-p);c.shadowColor='#69d7ff';c.setLineDash([260*p,400]);c.stroke(new Path2D(s));c.restore()
 });
 c.save();c.globalAlpha=ease((t-.55)*2.22);c.translate(360,171);
 for(let i=0;i<3;i++){let p=Math.pow((Math.cos(2*Math.PI*cycle-i*.77)+1)/2,3);
  c.fillStyle='rgba(153,235,255,'+(.34+.66*p)+')';c.beginPath();c.arc((i-1)*21,0,3.2+p*1.1,0,Math.PI*2);c.fill()
 }
 c.restore()
}
