(()=>{
if(matchMedia('(prefers-reduced-motion:reduce)').matches)return;
const bl=[...document.querySelectorAll('.blobs i')];
if(bl.length<3||typeof Mx==='undefined')return;
const root=document.documentElement;
const css=document.createElement('style');
css.textContent=['#7c5cff','#ff5c9a','#ffb347'].map((c,i)=>`@property --b${i+1}{syntax:'<color>';inherits:true;initial-value:${c}}`).join('')+
 ':root{transition:--b1 5s ease,--b2 5s ease,--b3 5s ease}.blobs i{animation:none!important}';
document.head.append(css);
const cv=document.createElement('canvas');
cv.setAttribute('aria-hidden','true');
cv.style.cssText='position:fixed;inset:0;width:100%;height:100%;pointer-events:none';
document.querySelector('.blobs').after(cv);
const g=cv.getContext('2d');
let W=0,H=0,dpr=1;
const size=()=>{dpr=Math.min(devicePixelRatio||1,1.5);W=cv.width=Math.round(innerWidth*dpr);H=cv.height=Math.round(innerHeight*dpr)};
size();addEventListener('resize',size);
const cols=()=>{const s=getComputedStyle(root);return[1,2,3].map(i=>s.getPropertyValue('--c'+i).trim()||'#ffffff')};
let cs=cols();
const P=[...Array(34)].map((_,i)=>({x:Math.random(),y:Math.random(),r:.8+Math.random()*2.2,v:.004+Math.random()*.012,ph:Math.random()*6.283,k:i%4}));
const O=[{px:31,py:43,r:7,ph:0},{px:43,py:57,r:6,ph:2.1},{px:57,py:37,r:8,ph:4.2}];
const off=[[0,0],[0,0],[0,0]],tgt=[[0,0],[0,0],[0,0]];
let pulse=0,bloom=0,en=.15,last=0,q=[];
Mx.setHook((t,down,e)=>{q.push([t,down,e]);if(q.length>64)q.shift()});
function kick(){bloom=1;tgt.forEach(t=>{t[0]=(Math.random()*2-1)*7;t[1]=(Math.random()*2-1)*6});cs=cols()}
let sig=root.style.getPropertyValue('--b1');
new MutationObserver(()=>{const n=root.style.getPropertyValue('--b1');if(n===sig)return;sig=n;kick()}).observe(root,{attributes:true,attributeFilter:['style']});
function frame(ts){
 requestAnimationFrame(frame);
 if(document.hidden||ts-last<30)return;
 const dt=Math.min(.1,(ts-last)/1000),T=ts/1000,V=Math.max(innerWidth,innerHeight)/100,nt=Mx.time();
 last=ts;
 while(q.length&&q[0][0]<=nt){const b=q.shift();if(nt-b[0]<.5){pulse=Math.max(pulse,b[1]?1:.4);en+=(b[2]-en)*.25}}
 pulse*=Math.exp(-dt*6);bloom*=Math.exp(-dt*.7);
 const a=1-Math.exp(-dt*1.2),breath=.5+.5*Math.sin(T*.7);
 bl.forEach((el,i)=>{
  const o=O[i];off[i][0]+=(tgt[i][0]-off[i][0])*a;off[i][1]+=(tgt[i][1]-off[i][1])*a;
  const x=Math.sin(T/o.px*6.283+o.ph)*o.r*V+off[i][0]*V,y=Math.cos(T/o.py*6.283+o.ph)*o.r*.8*V+off[i][1]*V;
  const s=1+.05*Math.sin(T/o.px*12.566+o.ph)+(.03+.04*en)*pulse+.08*bloom;
  el.style.transform=`translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0) scale(${s.toFixed(3)})`;
  el.style.opacity=Math.min(.85,.5+.14*en+.1*pulse*(.4+en)+.04*breath).toFixed(3)});
 g.clearRect(0,0,W,H);
 P.forEach(p=>{
  p.y-=p.v*dt*(1+en*1.6);if(p.y<-.03){p.y=1.03;p.x=Math.random()}
  const tw=.5+.5*Math.sin(T*1.3+p.ph);
  g.globalAlpha=Math.min(.45,(.1+.16*tw)*(1+.7*pulse));
  g.fillStyle=p.k?cs[p.k-1]:'#ffffff';
  g.beginPath();g.arc((p.x+Math.sin(T*.2+p.ph)*.012)*W,p.y*H,p.r*dpr,0,6.283);g.fill()});
 g.globalAlpha=1}
requestAnimationFrame(frame);
})();
