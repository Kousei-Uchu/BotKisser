(()=>{ // a tap inside a game also counts as the first tap for the lobby's music (browsers only allow sound after one)
const wake=()=>{try{parent.ArcadeMusic&&parent.ArcadeMusic.tapped()}catch(e){}};
["pointerup","touchend","click","keydown"].forEach(e=>addEventListener(e,wake,{capture:true,passive:true}))})();
(()=>{
if(matchMedia('(prefers-reduced-motion:reduce)').matches||document.querySelector('canvas'))return;
const cs=getComputedStyle(document.documentElement);
const tmp=document.createElement('canvas').getContext('2d');
const rgb=c=>{tmp.fillStyle='#ffffff';tmp.fillStyle=c;const h=tmp.fillStyle;return h[0]==='#'?[1,3,5].map(i=>parseInt(h.substr(i,2),16)):[255,255,255]};
const acc=rgb(cs.getPropertyValue('--a').trim()||cs.getPropertyValue('--g').trim()||'#bcd4ff');
const cv=document.createElement('canvas');
cv.setAttribute('aria-hidden','true');
cv.style.cssText='position:fixed;inset:0;width:100%;height:100%;z-index:-1;pointer-events:none';
document.body.prepend(cv);
const g=cv.getContext('2d');
let W=0,H=0,dpr=1;
const size=()=>{dpr=Math.min(devicePixelRatio||1,1.5);W=cv.width=Math.round(innerWidth*dpr);H=cv.height=Math.round(innerHeight*dpr)};
size();addEventListener('resize',size);
const G=[{px:37,py:53,ph:0,a:.17,c:acc},{px:47,py:41,ph:2.4,a:.12,c:[255,255,255]},{px:61,py:67,ph:4.5,a:.1,c:acc}];
const P=[...Array(26)].map(()=>({x:Math.random(),y:Math.random(),r:.8+Math.random()*1.8,v:.004+Math.random()*.01,ph:Math.random()*6.283}));
let pulse=0,last=0;
document.addEventListener('animationstart',()=>{pulse=Math.min(1,pulse+.5)},true);
function frame(ts){
 requestAnimationFrame(frame);
 if(document.hidden||ts-last<33)return;
 const dt=Math.min(.1,(ts-last)/1000),T=ts/1000,M=Math.max(W,H);
 last=ts;pulse*=Math.exp(-dt*2.5);
 g.clearRect(0,0,W,H);g.globalCompositeOperation='lighter';
 G.forEach(o=>{
  const x=W*(.5+.38*Math.sin(T/o.px*6.283+o.ph)),y=H*(.45+.32*Math.cos(T/o.py*6.283+o.ph)),r=M*(.5+.04*Math.sin(T/o.px*12.566))*(1+.12*pulse);
  const k=g.createRadialGradient(x,y,0,x,y,r),a=o.a*(1+.5*pulse);
  k.addColorStop(0,`rgba(${o.c[0]},${o.c[1]},${o.c[2]},${a.toFixed(3)})`);k.addColorStop(1,`rgba(${o.c[0]},${o.c[1]},${o.c[2]},0)`);
  g.fillStyle=k;g.fillRect(0,0,W,H)});
 g.globalCompositeOperation='source-over';
 P.forEach(p=>{
  p.y-=p.v*dt;if(p.y<-.03){p.y=1.03;p.x=Math.random()}
  g.globalAlpha=Math.min(.4,(.08+.12*(.5+.5*Math.sin(T*1.1+p.ph)))*(1+pulse));
  g.fillStyle='#ffffff';g.beginPath();g.arc((p.x+Math.sin(T*.25+p.ph)*.015)*W,p.y*H,p.r*dpr,0,6.283);g.fill()});
 g.globalAlpha=1}
requestAnimationFrame(frame);
})();
