// Den Mix, The Den's theme from Den Debrief, played as a New Year party.
// Copied from utils/den_debrief/den_debrief_music.js. The party additions are section() and the block marked "harbour party".
export function createMix(){
'use strict';
let C,clock=null,timer=0,ready=false,hook=null;
let mix,lowBus,hiBus,hiGate,brk,LPf,duckN,comp,vol,NB,kSat,dIn,dL,dR,rIn;
let padLP,padG,padD,arpG,arpD,leadBus,drumBus,fxBus,belBus,Bv,Lv;
const now=()=>clock?clock():C.currentTime;
const VOL=.5; // master output level

/* ---------- tiny helpers ---------- */
const mf=m=>440*Math.pow(2,(m-69)/12);
const cl=(x,a,b)=>x<a?a:x>b?b:x;
const ss=(a,b,x)=>{x=cl((x-a)/(b-a),0,1);return x*x*(3-2*x)};
const R=Math.random;
const sd32=s=>{let a=s>>>0;return()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}};
const hs=s=>{let h=2166136261;for(let i=0;i<s.length;i++)h=Math.imul(h^s.charCodeAt(i),16777619);return h>>>0};
const pk=(r,a)=>a[Math.floor(r()*a.length)];
const wp=(r,it,w)=>{let t=0;for(const x of w)t+=x;let u=r()*t;for(let i=0;i<it.length;i++){u-=w[i];if(u<=0)return it[i]}return it[it.length-1]};
const pcm=(pc,lo)=>lo+(((pc-lo)%12)+12)%12;           // pitch class -> midi >= lo
const bm=pc=>pcm(((pc%12)+12)%12,31);                   // bass register 31..42

/* ---------- musical data (from the analysis) ---------- */
const SCL={min:[0,2,3,5,7,8,10],phr:[0,1,3,5,7,8,10],dor:[0,2,3,5,7,9,10],pent:[0,3,5,7,10],maj:[0,2,4,5,7,9,11]};
const QL={m:[0,3,7],M:[0,4,7],m7:[0,3,7,10],M7:[0,4,7,11],sus:[0,5,7],sus2:[0,2,7],'7':[0,4,7,10]};
const PRG={
  E:[[0,'m7'],[5,'m7'],[0,'m7'],[7,'m7']],   // Em7 Am7 Em7 Bm7 (Pop Music arrangement)
  A:[[0,'m7'],[5,'7'],[5,'m7'],[7,'sus']],   // Em7 A7 Am7 Bsus (its turnaround)
  B:[[0,'m7'],[5,'m7'],[7,'7'],[0,'m7']],    // Bm7 Em7 F#7 Bm7 (You'll Be Gone arrangement)
  C:[[0,'m'],[7,'M'],[10,'M'],[3,'M']],      // G#m D# F# B    (track 2)
  D:[[0,'m'],[8,'M'],[10,'M'],[7,'M']],      // G#m E F# D#
  F:[[0,'m7'],[5,'M'],[0,'m7'],[10,'M']],    // dorian float
  G:[[0,'m'],[8,'M'],[3,'M'],[10,'M']],      // Em C G D       (anthem)
  Q:[[0,'m7'],[0,'m7'],[5,'m7'],[7,'7']],    // i i iv V7      (tension)
  W:[[0,'M'],[9,'m'],[5,'M'],[7,'M']]        // E C#m A B      (the major lift)
};
const MD={ // pc: 4=E 8=G# 11=B   fe: feel   e: target energy   cb: bars per chord
  intro :{pc:4, sc:'phr',pr:'E',fe:'none',  e:.10,cb:2},
  punch :{pc:4, sc:'min',pr:'E',fe:'four',  e:.88,cb:1},
  hype  :{pc:4, sc:'min',pr:'A',fe:'four',  e:.86,cb:1},
  bounce:{pc:11,sc:'min',pr:'B',fe:'bounce',e:.62,cb:1},
  quiz  :{pc:11,sc:'pent',pr:'Q',fe:'tick', e:.26,cb:1},
  qyes  :{pc:11,sc:'min',pr:'B',fe:'bounce',e:.74,cb:1},
  qno   :{pc:11,sc:'dor',pr:'B',fe:'half',  e:.46,cb:1},
  cool  :{pc:8, sc:'min',pr:'C',fe:'half',  e:.52,cb:1},
  late  :{pc:8, sc:'min',pr:'D',fe:'half',  e:.66,cb:1},
  wist  :{pc:8, sc:'min',pr:'C',fe:'half',  e:.34,cb:2},
  float :{pc:11,sc:'dor',pr:'F',fe:'four',  e:.44,cb:1},
  cheeky:{pc:4, sc:'pent',pr:'A',fe:'bounce',e:.78,cb:1},
  proud :{pc:4, sc:'min',pr:'G',fe:'four',  e:.76,cb:1},
  win   :{pc:4, sc:'min',pr:'G',fe:'four',  e:.92,cb:1},
  finale:{pc:4, sc:'min',pr:'A',fe:'four',  e:.96,cb:1,then:{at:8,pr:'W',sc:'maj',e:.9}}
};
const BRH={
  long:  [[0],[0,8],[0,10],[0,6,12]],
  groove:[[0,4,6,8,11,13,14,15],[0,4,8,10,12,14],[0,3,6,10,12,14],[0,2,6,8,11],[0,3,8,11,14],[0,6,8,14],[0,3,6,8,10,14]],
  bounce:[[0,4,8,10,12,14],[0,2,4,6,8,10,12,14],[0,2,4,7,8,10,12,15],[0,3,4,7,8,11,12,14]],
  trap:  [[0,7,10,14],[0,6,10],[0,3,8,12,15],[0,8,11]]
};
const LRH=[[0,3,6,10],[0,6,8,14],[2,6,8,12],[0,4,6,10,12],[0,3,6,8,11,14],[0,2,4,8,10,14],[0,3,6,9,12]];
const ARPS=[ // indices into 6 chord tones (r 3 5 r' 3' 5'), -1 = rest
  [0,-1,2,-1,3,-1,2,-1,1,-1,2,-1,4,-1,3,-1],
  [0,2,3,2,0,2,4,2,1,3,4,3,1,3,5,3],
  [0,-1,-1,2,-1,-1,3,-1,4,-1,-1,3,-1,-1,2,-1],            // 3-3-2
  [0,1,2,3,2,1,2,3,0,1,2,3,2,1,4,3],
  [3,-1,2,-1,1,-1,0,-1,3,-1,2,-1,4,-1,5,-1]
];
const LM=[[1,1,1,0],[1,0,1,1],[1,1,0,1],[0,1,1,1]];

/* ---------- graph ---------- */
const g=v=>{const n=C.createGain();n.gain.value=v==null?1:v;return n};
const curve=k=>{const n=2048,c=new Float32Array(n);for(let i=0;i<n;i++){const x=i/(n-1)*2-1;c[i]=Math.tanh(k*x)/Math.tanh(k)}return c};
function mkIR(sec,damp){const sr=C.sampleRate,n=sr*sec|0,b=C.createBuffer(2,n,sr);for(let c=0;c<2;c++){const d=b.getChannelData(c);let lp=0;for(let i=0;i<n;i++){const t=i/n,a=1-(.15+.8*t)*damp;lp+=((Math.random()*2-1)-lp)*a;d[i]=lp*Math.pow(1-t,2.6)*(i<sr*.012?i/(sr*.012):1)}}return b}
function bus(to,dS,rS,lv){const b=g(lv);b.connect(to);if(dS){const s=g(dS);b.connect(s);s.connect(dIn)}if(rS){const s=g(rS);b.connect(s);s.connect(rIn)}return b}

function build(dest){
  mix=g(1);lowBus=g(1);hiBus=g(1);hiGate=g(1);
  brk=C.createBiquadFilter();brk.type='lowpass';brk.frequency.value=20000;brk.Q.value=.6;
  hiBus.connect(hiGate);hiGate.connect(brk);brk.connect(mix);lowBus.connect(mix);
  // decorrelated stereo widener on the highs only (bass stays mono, like the references)
  [[.011,-1,.3],[.019,1,.37]].forEach(([dt,pn,rate])=>{const d=C.createDelay(.05),pp=C.createStereoPanner(),w=g(.62),l=C.createOscillator(),lg=g(.0012);
    d.delayTime.value=dt;pp.pan.value=pn;l.frequency.value=rate;l.connect(lg);lg.connect(d.delayTime);l.start();brk.connect(d);d.connect(pp);pp.connect(w);w.connect(mix)});
  const sat=C.createWaveShaper();sat.curve=curve(1.2);
  const shelf=C.createBiquadFilter();shelf.type='highshelf';shelf.frequency.value=3800;shelf.gain.value=5;
  const pres=C.createBiquadFilter();pres.type='peaking';pres.frequency.value=2400;pres.Q.value=.7;pres.gain.value=2.5;
  LPf=C.createBiquadFilter();LPf.type='lowpass';LPf.frequency.value=15000;LPf.Q.value=.5;
  duckN=g(1);
  comp=C.createDynamicsCompressor();comp.threshold.value=-15;comp.knee.value=12;comp.ratio.value=3.5;comp.attack.value=.005;comp.release.value=.2;
  vol=g(VOL);
  mix.connect(sat);sat.connect(shelf);shelf.connect(pres);pres.connect(LPf);LPf.connect(duckN);duckN.connect(comp);comp.connect(vol);vol.connect(dest||C.destination);
  // noise
  NB=C.createBuffer(1,C.sampleRate*2,C.sampleRate);const nd=NB.getChannelData(0);for(let i=0;i<nd.length;i++)nd[i]=Math.random()*2-1;
  // reverb (into hi bus so breaks also cut the wash)
  rIn=g(1);const cv=C.createConvolver();cv.buffer=mkIR(2.4,.9);const rO=g(.55);rIn.connect(cv);cv.connect(rO);rO.connect(hiBus);
  // ping-pong dotted-8th delay
  dIn=g(1);dL=C.createDelay(1.5);dR=C.createDelay(1.5);const fl=C.createBiquadFilter();fl.type='lowpass';fl.frequency.value=3000;
  const f1=g(.46),f2=g(.46),pl=C.createStereoPanner(),pr=C.createStereoPanner(),dO=g(.5);pl.pan.value=-.65;pr.pan.value=.65;
  dL.delayTime.value=dR.delayTime.value=60/118/4*3;
  dIn.connect(dL);dL.connect(pl);pl.connect(dO);dL.connect(fl);fl.connect(f1);f1.connect(dR);dR.connect(pr);pr.connect(dO);dR.connect(f2);f2.connect(dL);dO.connect(hiBus);
  // kick/bass saturation -> low bus
  kSat=C.createWaveShaper();kSat.curve=curve(1.7);const kLv=g(.5);kSat.connect(kLv);kLv.connect(lowBus);
  // pad chain
  padLP=C.createBiquadFilter();padLP.type='lowpass';padLP.frequency.value=900;padLP.Q.value=.8;padG=g(.5);padD=g(1);
  padLP.connect(padG);padG.connect(padD);padD.connect(bus(hiBus,.08,.4));
  const lfo=C.createOscillator(),lg=g(260);lfo.frequency.value=.17;lfo.connect(lg);lg.connect(padLP.frequency);lfo.start();
  // arp chain
  arpG=g(1);arpD=g(1);arpG.connect(arpD);arpD.connect(bus(hiBus,.5,.26));
  leadBus=bus(hiBus,.38,.3);drumBus=bus(hiBus,0,.1);fxBus=bus(hiBus,.15,.35);belBus=bus(hiBus,.32,.3);
  mkBass();mkLead();
}
function mkBass(){
  const o1=C.createOscillator(),o2=C.createOscillator(),o3=C.createOscillator();o1.type='sine';o2.type='sawtooth';o3.type='sawtooth';o2.detune.value=-6;o3.detune.value=6;
  const lp=C.createBiquadFilter();lp.type='lowpass';lp.Q.value=2.4;lp.frequency.value=300;
  const g1=g(.62),g2=g(.2),g3=g(.2),bg=C.createGain();bg.gain.value=0;
  const ws=C.createWaveShaper();ws.curve=curve(1.7);const bLv=g(.3);
  o1.connect(g1);o2.connect(lp);o3.connect(lp);lp.connect(g2);g1.connect(bg);g2.connect(bg);
  bg.connect(ws);ws.connect(bLv);bLv.connect(lowBus);o1.start();o2.start();o3.start();
  Bv={o1,o2,o3,lp,bg,lv:bLv,end:-1,hz:80};
}
function mkLead(){
  const a=C.createOscillator(),b=C.createOscillator(),c=C.createOscillator();a.type='sawtooth';b.type='sawtooth';c.type='triangle';a.detune.value=5;b.detune.value=-5;
  const lp=C.createBiquadFilter();lp.type='lowpass';lp.Q.value=.6;lp.frequency.value=1800;
  const ga=g(.4),gb=g(.4),gc=g(.5),eg=C.createGain();eg.gain.value=0;
  const lfo=C.createOscillator(),vg=C.createGain();lfo.frequency.value=5.3;vg.gain.value=0;lfo.connect(vg);vg.connect(a.detune);vg.connect(b.detune);vg.connect(c.detune);
  a.connect(ga);b.connect(gb);c.connect(gc);ga.connect(lp);gb.connect(lp);gc.connect(lp);lp.connect(eg);eg.connect(leadBus);
  a.start();b.start();c.start();lfo.start();
  Lv={a,b,c,lp,eg,vg,end:-1};
}

/* ---------- instrument voices ---------- */
function nz(t,d,v,ty,f,to,o){o=o||{};
  const s=C.createBufferSource(),fl=C.createBiquadFilter(),gn=C.createGain();
  s.buffer=NB;s.loop=true;fl.type=ty;fl.Q.value=o.q||.7;fl.frequency.setValueAtTime(f,t);if(o.to)fl.frequency.exponentialRampToValueAtTime(o.to,t+d);
  gn.gain.setValueAtTime(.0001,t);
  if(o.up){gn.gain.exponentialRampToValueAtTime(v,t+d*.97);gn.gain.linearRampToValueAtTime(0,t+d+.03)}
  else{gn.gain.linearRampToValueAtTime(v,t+(o.att||.002));gn.gain.exponentialRampToValueAtTime(.0001,t+d)}
  s.connect(fl);fl.connect(gn);
  if(o.pan!=null){const p=C.createStereoPanner();p.pan.value=o.pan;gn.connect(p);p.connect(to)}else gn.connect(to);
  s.start(t,R()*1.4);s.stop(t+d+.08);return {s,gn};
}
function kick(t,v,soft){if(S.vis)S.vis('kick',t,v,0);
  const o=C.createOscillator(),gn=C.createGain();
  o.frequency.setValueAtTime(soft?100:172,t);o.frequency.exponentialRampToValueAtTime(soft?50:46,t+(soft?.09:.12));
  gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.003);gn.gain.exponentialRampToValueAtTime(.0001,t+(soft?.2:.34));
  o.connect(gn);gn.connect(kSat);o.start(t);o.stop(t+.4);
  if(!soft)nz(t,.014,v*.2,'highpass',2200,kSat);
  duck(t,soft?.18:.34);
}
function duck(t,d){const a=1-d;padD.gain.setTargetAtTime(a,t,.004);padD.gain.setTargetAtTime(1,t+.03,.09);arpD.gain.setTargetAtTime(1-d*.5,t,.004);arpD.gain.setTargetAtTime(1,t+.03,.07)}
const hat=(t,v,open)=>nz(t,open?.17:.045,v*1.9,'highpass',7200,drumBus,{pan:(R()-.5)*.4});
const shk=(t,v)=>nz(t,.06,v*1.8,'bandpass',5200,drumBus,{q:1.1,att:.012,pan:(R()-.5)*.6});
function clap(t,v){if(S.vis)S.vis('snare',t,v*3,0);v*=1.5;[0,.011,.022].forEach((d,i)=>nz(t+d,i<2?.03:.15,v*(i<2?.6:1),'bandpass',1500,drumBus,{q:.9}));
  const o=C.createOscillator(),gn=C.createGain();o.type='triangle';o.frequency.setValueAtTime(230,t);o.frequency.exponentialRampToValueAtTime(170,t+.08);gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v*.28,t+.003);gn.gain.exponentialRampToValueAtTime(.0001,t+.12);o.connect(gn);gn.connect(drumBus);o.start(t);o.stop(t+.15)}
function tick(t,v,hz){const o=C.createOscillator(),gn=C.createGain();o.type='triangle';o.frequency.value=hz||1300;gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.001);gn.gain.exponentialRampToValueAtTime(.0001,t+.035);o.connect(gn);gn.connect(drumBus);o.start(t);o.stop(t+.06)}
function tom(t,m,v){if(S.vis)S.vis('kick',t,v*2,0);const o=C.createOscillator(),gn=C.createGain();o.frequency.setValueAtTime(mf(m+5),t);o.frequency.exponentialRampToValueAtTime(mf(m),t+.12);gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.004);gn.gain.exponentialRampToValueAtTime(.0001,t+.28);o.connect(gn);gn.connect(drumBus);o.start(t);o.stop(t+.32)}
const crash=(t,v,len)=>nz(t,len||2,v,'highpass',4800,fxBus,{att:.004,q:.5});
function boom(t,m,v,len){const o=C.createOscillator(),gn=C.createGain();o.frequency.setValueAtTime(mf(m+7),t);o.frequency.exponentialRampToValueAtTime(mf(m),t+.3);gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.01);gn.gain.exponentialRampToValueAtTime(.0001,t+(len||1.5));o.connect(gn);gn.connect(kSat);o.start(t);o.stop(t+(len||1.5)+.1)}
function pluck(t,m,v,pan,len){if(S.vis)S.vis('pluck',t,v*6,m);
  len=len||.24;const f=C.createBiquadFilter(),gn=C.createGain(),p=C.createStereoPanner();
  f.type='lowpass';f.Q.value=3;f.frequency.setValueAtTime(5200,t);f.frequency.exponentialRampToValueAtTime(900,t+len*.55);
  gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.004);gn.gain.exponentialRampToValueAtTime(.0001,t+len);
  p.pan.value=pan||0;f.connect(gn);gn.connect(p);p.connect(arpG);
  [-7,7].forEach(d=>{const o=C.createOscillator();o.type='sawtooth';o.frequency.value=mf(m);o.detune.value=d;o.connect(f);o.start(t);o.stop(t+len+.05)});
}
function bell(t,m,v,pan,len,to){if(S.vis)S.vis('lead',t,v*4,m);
  len=len||.55;const f=mf(m),o=C.createOscillator(),o2=C.createOscillator(),g1=C.createGain(),g2=C.createGain(),p=C.createStereoPanner();
  o.frequency.value=f;o2.frequency.value=f*3.99;
  g1.gain.setValueAtTime(.0001,t);g1.gain.linearRampToValueAtTime(v,t+.004);g1.gain.exponentialRampToValueAtTime(.0001,t+len);
  g2.gain.setValueAtTime(.0001,t);g2.gain.linearRampToValueAtTime(v*.42,t+.002);g2.gain.exponentialRampToValueAtTime(.0001,t+len*.18);
  p.pan.value=pan||0;o.connect(g1);o2.connect(g2);g1.connect(p);g2.connect(p);p.connect(to||belBus);
  o.start(t);o2.start(t);o.stop(t+len+.05);o2.stop(t+len*.2+.05);
}
/* two more voices for the list-reveal taps, so the same bell isn't heard on every list */
function marimba(t,m,v,pan,len){if(S.vis)S.vis('lead',t,v*4,m);
  len=len||.4;const f=mf(m),o=C.createOscillator(),o2=C.createOscillator(),g1=C.createGain(),g2=C.createGain(),p=C.createStereoPanner();
  o.frequency.value=f;o2.frequency.value=f*4;
  g1.gain.setValueAtTime(.0001,t);g1.gain.linearRampToValueAtTime(v*1.15,t+.003);g1.gain.exponentialRampToValueAtTime(.0001,t+len);
  g2.gain.setValueAtTime(.0001,t);g2.gain.linearRampToValueAtTime(v*.3,t+.002);g2.gain.exponentialRampToValueAtTime(.0001,t+len*.12);
  p.pan.value=pan||0;o.connect(g1);o2.connect(g2);g1.connect(p);g2.connect(p);p.connect(belBus);
  o.start(t);o2.start(t);o.stop(t+len+.05);o2.stop(t+len*.15+.05);
}
function glass(t,m,v,pan,len){if(S.vis)S.vis('lead',t,v*4,m);
  len=len||.8;const f=mf(m),o=C.createOscillator(),o2=C.createOscillator(),g1=C.createGain(),g2=C.createGain(),lp=C.createBiquadFilter(),p=C.createStereoPanner();
  o.frequency.value=f;o2.frequency.value=f*2.01;lp.type='lowpass';lp.frequency.value=4200;
  g1.gain.setValueAtTime(.0001,t);g1.gain.linearRampToValueAtTime(v*.9,t+.02);g1.gain.exponentialRampToValueAtTime(.0001,t+len);
  g2.gain.setValueAtTime(.0001,t);g2.gain.linearRampToValueAtTime(v*.25,t+.03);g2.gain.exponentialRampToValueAtTime(.0001,t+len*.6);
  p.pan.value=pan||0;o.connect(g1);o2.connect(g2);g1.connect(lp);g2.connect(lp);lp.connect(p);p.connect(belBus);
  o.start(t);o2.start(t);o.stop(t+len+.05);o2.stop(t+len*.65+.05);
}
function stab(t,ms,len,v,o){if(S.vis)S.vis('snare',t,v*6,0);o=o||{};
  const f=C.createBiquadFilter(),gn=C.createGain();f.type='lowpass';f.Q.value=o.q||2;
  f.frequency.setValueAtTime(o.c0||7000,t);f.frequency.exponentialRampToValueAtTime(o.c1||1200,t+len*.8);
  gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.006);gn.gain.exponentialRampToValueAtTime(.0001,t+len);
  f.connect(gn);gn.connect(o.bus||leadBus);
  ms.forEach(m=>[-8,8].forEach(d=>{const os=C.createOscillator();os.type='sawtooth';os.frequency.value=mf(m);os.detune.value=d;os.connect(f);os.start(t);os.stop(t+len+.05)}));
}
const kills=[];
function riser(t,d,m,v){
  const n=nz(t,d,v||.26,'bandpass',250,fxBus,{to:8500,q:3,up:1});
  const os=C.createOscillator(),og=C.createGain(),of=C.createBiquadFilter();os.type='sawtooth';
  os.frequency.setValueAtTime(mf(m),t);os.frequency.exponentialRampToValueAtTime(mf(m+24),t+d);
  of.type='lowpass';of.frequency.setValueAtTime(400,t);of.frequency.exponentialRampToValueAtTime(5200,t+d);
  og.gain.setValueAtTime(.0001,t);og.gain.exponentialRampToValueAtTime(.085,t+d*.96);og.gain.linearRampToValueAtTime(0,t+d+.04);os.connect(of);of.connect(og);og.connect(fxBus);os.start(t);os.stop(t+d+.1);
  kills.push({end:t+d+.1,gs:[n.gn,og],ss:[n.s,os]});
}
function killFx(){const t=now();
  for(const k of kills){if(k.end<t)continue;
    k.gs.forEach(x=>{try{x.gain.cancelScheduledValues(t);x.gain.setTargetAtTime(0,t,.015)}catch(e){}});
    k.ss.forEach(x=>{try{x.stop(t+.12)}catch(e){}})}
  kills.length=0}
function whoosh(t,len,up,v){nz(t,len,v,'bandpass',up?400:5200,fxBus,{to:up?5200:400,q:1.6,att:len*.35,pan:up?-.3:.3})}
function drop(t){if(S.vis)S.vis('drop',t,1,0);const m=S.sc?bm(S.sc.pc):40;kick(t,1);boom(t,m,.6,1.2);crash(t,.3,1.8);nz(t,.5,.12,'lowpass',900,fxBus,{to:200})}

/* ---------- state ---------- */
const S={bl:16,sc:null,bs:0,bar:0,step:0,E:.1,Et:.1,Eb:0,act:0,nextT:0,sd:60/118/4,look:.15,lock:false,lastWh:-9,
  postTag:'punch',pend:null,typeUntil:0,ct:-1,tb:118,brkOn:false,dk:1};

/* ---------- scene = one mood, seeded so it always comes back recognisably ---------- */
const FAM={none:'long',tick:'long',half:'trap',four:'groove',bounce:'bounce'};
function mkMotif(r,rhy,len){ // scale-degree random walk on a rhythm mask
  const m=new Array(16).fill(null);let d=3+Math.floor(r()*4);
  rhy.forEach((s,k)=>{const lead=(k==0)?0:pk(r,[-2,-1,-1,0,1,1,2,3]);d=cl(d+lead,0,len);m[s]=d});
  return m}
function mkScene(name){
  const m=MD[name]||MD.bounce,r=sd32(hs(name)),sc={name,pc:m.pc,scale:SCL[m.sc],pr:PRG[m.pr],fe:m.fe,e:.96,cb:m.cb,then:m.then||null,bi:-1,mut:0};
  sc.fam=FAM[m.fe]||'groove';
  sc.bp=[pk(r,BRH[sc.fam]),pk(r,BRH[sc.fam]),null,pk(r,BRH[sc.fam])];sc.bp[2]=sc.bp[0];
  sc.ap=pk(r,ARPS);
  sc.rA=pk(r,LRH);sc.rB=pk(r,LRH);
  sc.mA=mkMotif(r,sc.rA,9);sc.mB=mkMotif(r,sc.rB,9);
  sc.lm=Math.floor(r()*4);
  return sc}
function mutate(sc){ // every 8 bars: keep the core riff, change the answer phrases
  sc.mut++;const r=sd32(hs(sc.name)+sc.mut*977);
  sc.bp[1]=pk(r,BRH[sc.fam]);sc.bp[3]=pk(r,BRH[sc.fam]);
  if(r()<.5)sc.ap=pk(r,ARPS);
  sc.rB=pk(r,LRH);sc.mB=mkMotif(r,sc.rB,9);sc.lm=Math.floor(r()*4)}
function mutateOne(sc){ /* drift mode: one small change per phrase, never the whole riff at once */
  const k=sc.mut%5;sc.mut++;const r=sd32(hs(sc.name)+sc.mut*977);
  if(k==0)sc.ap=pk(r,ARPS);
  else if(k==1){sc.rB=pk(r,LRH);sc.mB=mkMotif(r,sc.rB,9)}
  else if(k==2)sc.bp[1]=pk(r,BRH[sc.fam]);
  else if(k==3)sc.lm=Math.floor(r()*4);
  else sc.bp[3]=pk(r,BRH[sc.fam]);
  return k}
const LBASE=[1,1,.3,1,.3];
const layerNode=k=>[arpG,leadBus,Bv.lv,leadBus,Bv.lv][k];
function fadeLayer(k,t,to,tc){const n=layerNode(k);n.gain.cancelScheduledValues(t);n.gain.setTargetAtTime(to,t,tc)}
function restoreLayers(t,tc){[0,1,2].forEach(k=>fadeLayer(k,t,LBASE[k],tc))}
function applyScene(sc,t,o){o=o||{};
  const prev=S.sc;S.sc=sc;sc.bi=-1;
  S.bs=0;S.bar=0;S.Et=sc.e;if(o.snap||!prev)S.E=sc.e;
  S.brkOn=false;brk.frequency.cancelScheduledValues(t);brk.frequency.setTargetAtTime(20000,t,.03);
  hiGate.gain.cancelScheduledValues(t);hiGate.gain.setTargetAtTime(1,t,.01);
  if(S.dk>1)restoreLayers(t,1.2);
  if(o.hit){drop(t);S.Eb=.3}}
const chordAt=(sc,bi)=>{const c=sc.pr[Math.floor(Math.max(0,bi)/sc.cb)%sc.pr.length],pc=(sc.pc+c[0])%12,iv=QL[c[1]];return{pc,q:c[1],iv}};
function effE(){const idle=0; /* a party doesn't wind down because nobody is clicking */let e=S.lock?Math.min(S.E,.12):S.E+S.Eb;return cl(e*(1-.55*idle),0,1)}

/* ---------- pad ---------- */
function pad(t,notes,dur){
  notes.forEach((m,i)=>[0,1].forEach(j=>{
    const o=C.createOscillator(),gn=C.createGain(),p=C.createStereoPanner();
    o.type='sawtooth';o.frequency.value=mf(m);o.detune.value=(j?1:-1)*(7+i*1.5);
    p.pan.value=cl((i-1.5)*.3+(j?.5:-.5),-1,1);
    gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(.07,t+.5);gn.gain.setValueAtTime(.07,t+dur);gn.gain.linearRampToValueAtTime(.0001,t+dur+.9);
    o.connect(gn);gn.connect(p);p.connect(padLP);o.start(t);o.stop(t+dur+.95)}))}

/* ---------- voices that persist (bass + lead glide between notes) ---------- */
function bassNote(t,m,dur,vel,gl){if(S.vis)S.vis('bass',t,vel*3,m);
  const f=mf(m);
  [Bv.o1,Bv.o2,Bv.o3].forEach(o=>{o.frequency.cancelScheduledValues(t);
    if(gl&&Bv.end>t-.4){o.frequency.setValueAtTime(Bv.hz,t);o.frequency.exponentialRampToValueAtTime(f,t+gl)}else o.frequency.setValueAtTime(f,t)});
  Bv.hz=f;Bv.end=t+dur;
  Bv.lp.frequency.cancelScheduledValues(t);Bv.lp.frequency.setValueAtTime(260+700*vel,t);Bv.lp.frequency.exponentialRampToValueAtTime(160+260*vel,t+Math.min(dur,.35));
  Bv.bg.gain.cancelScheduledValues(t);Bv.bg.gain.setTargetAtTime(vel,t,.008);Bv.bg.gain.setTargetAtTime(0,t+Math.max(.05,dur-.05),.03)}
function leadNote(t,m,dur,v,gl){if(S.vis)S.vis('lead',t,v*8,m);
  const f=mf(m);
  [Lv.a,Lv.b,Lv.c].forEach(o=>{o.frequency.cancelScheduledValues(t);
    if(gl&&Lv.end>t-.3){o.frequency.setValueAtTime(Lv.hz,t);o.frequency.exponentialRampToValueAtTime(f,t+gl)}else o.frequency.setValueAtTime(f,t)});
  Lv.hz=f;Lv.end=t+dur;
  Lv.lp.frequency.cancelScheduledValues(t);Lv.lp.frequency.setValueAtTime(2100,t);Lv.lp.frequency.exponentialRampToValueAtTime(1000,t+Math.min(dur,.4));
  Lv.vg.gain.cancelScheduledValues(t);Lv.vg.gain.setValueAtTime(0,t);Lv.vg.gain.linearRampToValueAtTime(5,t+Math.min(dur,.35));
  Lv.eg.gain.cancelScheduledValues(t);Lv.eg.gain.setTargetAtTime(v,t,.022);Lv.eg.gain.setTargetAtTime(0,t+Math.max(.06,dur-.06),.06)}

/* ---------- the groove ---------- */
function drums(t,s,e,ph){
  const sc=S.sc,fe=sc.fe,bar=S.bar,rj=()=>.9+R()*.2;
  const odd=S.bl==28,fill=S.dk==1&&(bar%8==7)&&s>=S.bl-4&&e>.5;
  if(S.dk==1&&bar>0&&bar%8==0&&s==0&&e>.55)crash(t,.16,2.2);
  if(fe=='none'){if(e>.05&&s%4==2)shk(t,.022*rj());return}
  if(fe=='tick'){
    if(s%4==0)tick(t,s==0?.05:.03,s==0?1900:1400);
    if(s==0&&e>.2)kick(t,.5,true);
    if(s%8==6&&e>.2)shk(t,.02*rj());
    return}
  const kk=odd?[0,4,8,12,16,20,24]:fe=='four'?[0,4,8,12]:fe=='bounce'?[0,4,7,8,12,15]:[0,10];
  if(e>.22&&kk.includes(s)&&!(fill&&s>=S.bl-4))kick(t,(.62+.3*e)*rj(),e<.4);
  const march=S.dk==1&&(sc.mut%2==1)&&bar%8>=4&&fe=='four'; // snare on every beat, like the marching-band chart
  const cs=odd?[4,12,20]:fe=='half'?[8]:march?[0,4,8,12]:[4,12];
  if((e>.42||(fe=='half'&&e>.3))&&cs.includes(s)&&!(fill&&s>=S.bl-4))clap(t,(.18+.14*e)*rj());
  if(fill){const k=s-(S.bl-4);clap(t,.08+.06*k);if(s%2==0)tom(t,40+k,.18)}
  if(e>.3){
    if(fe=='four'){if(s%4==2)hat(t,.13*rj(),e>.5&&s==14);else if(e>.6&&s%2==1)hat(t,.05*rj())}
    else if(fe=='bounce'){ // syncopated ride
      if([0,2,3,4,6,7,8,10,11,12,14,15].includes(s%16))hat(t,([4,12].includes(s%16)?.14:.07)*rj(),[4,12].includes(s%16)&&e>.7);else if(e>.6)shk(t,.04*rj())}
    else{if(s%2==0)hat(t,(s%4==2?.1:.06)*rj(),s==14);if(e>.55&&s%4==3)hat(t,.03)}}
  if(e>.7&&s%2==1&&fe!='four')shk(t,.035*rj())}

function bassPlan(sc,e,ch){
  const odd=S.bl==28,fam=e<.3?'long':sc.fam,pat=e<.3?[0]:odd?[0,3,6,9,12,15,18,20,22,24,26]:sc.bp[S.bar%4],r=sd32(hs(sc.name)+sc.bi*131+sc.mut*7);
  const root=bm(ch.pc),third=ch.iv[1],plan=[];
  pat.forEach((s,k)=>{
    const nx=k+1<pat.length?pat[k+1]:S.bl;
    const m=k==0?root:wp(r,[root,root+12,root+7,root+third,root+10],[6,1.6,1,.7,.8]);
    const prev=k?plan[k-1].m:null;
    plan.push({s,m,dur:Math.max(.08,(nx-s)*S.sd*(fam=='long'?.97:.9)),vel:(.26+.5*ss(0,.9,e))*(k==0?1.1:.85),gl:prev!=null&&Math.abs(m-prev)>0&&(s-pat[k-1])<=3?.05:0})});
  return plan}
function bassStep(t,s,e){
  if(e<.1||!S.bplan)return;
  for(const n of S.bplan)if(n.s==s){bassNote(t,n.m,n.dur,n.vel,n.gl);break}}
function arpStep(t,s,e,ph){
  const sc=S.sc;if(e<.3||!S.ch)return;
  const idx=sc.ap[s%16];if(idx<0)return;
  const dense=e>.72;if(!dense&&s%2==1&&sc.ap[1]>=0&&sc.ap[3]>=0)return;
  const rm=pcm(S.ch.pc,57),iv=S.ch.iv,tones=[iv[0],iv[1],iv[2],iv[0]+12,iv[1]+12,(iv[3]==null?iv[2]:iv[3])+12],m=rm+tones[idx];
  const v=(.068+.078*e)*(s%4==0?1.25:.85)*(sc.fe=='tick'?.7:1);
  pluck(t,m,v,((s>>1)%2?.62:-.62),dense?.2:.28)}
function leadStep(t,s,e,ph){
  const sc=S.sc;if(e<.6||S.brkOn||sc.fe=='tick'||!S.ch)return;
  if(!LM[(ph+sc.lm)%4][(s>>2)%4])return;
  const bm2=(S.bar%2)?sc.mB:sc.mA,d=bm2[s%16];if(d==null)return;
  const sl=sc.scale,n=sl.length,tonic=pcm(sc.pc,55);
  let m=tonic+sl[((d%n)+n)%n]+12*Math.floor(d/n);
  if(s%4==0){ // strong beats snap to the nearest chord tone
    let best=m,bd=99;
    for(const x of S.ch.iv){let d=(((S.ch.pc+x-m)%12)+12)%12;if(d>6)d-=12;if(Math.abs(d)<bd){bd=Math.abs(d);best=m+d}}
    m=best}
  let nx=s+1;while(nx<16&&bm2[nx]==null)nx++;if(s>=16)nx=s+2;
  const dur=Math.min(4,nx-s)*S.sd*.9;
  leadNote(t,m,dur,.04+.04*e,0)}
function fxStep(t,s,e,ph){
  const sc=S.sc,bar=S.bar;
  if(t<S.typeUntil&&s%2==0)tick(t,.016+.012*R(),mf(pcm(sc.pc,84)+pk(R,[0,3,5,7,10]))); // typed text is audible
  if(S.brkOn){
    if(bar%8==7&&s==0&&e>.5)riser(t,S.sd*S.bl,bm(sc.pc)+24,.14);
    if(bar%8==7&&s>=8)hiGate.gain.setValueAtTime(s%2?.1:1,t)}}
function barStart(t){
  const sc=S.sc,e=effE();
  sc.bi++;
  if(S.dk>1){
    const P=8*S.dk,bd=S.bl*S.sd;
    if(S.pend&&S.pend.ph&&S.pend.go==null){S.pend.go=S.bar+2;[0,1,2].forEach(k=>fadeLayer(k,t,LBASE[k]*.12,bd*.55))}
    if(S.bar>0&&S.bar%P==0){const k=mutateOne(sc);fadeLayer(k,t,LBASE[k],bd*.6)}
    else if(S.bar%P==P-2){const k=sc.mut%5;fadeLayer(k,t,LBASE[k]*.12,bd*.55)}
  }else if(S.bar>0&&S.bar%8==0)mutate(sc);
  if(sc.then&&sc.bi==sc.then.at){sc.pr=PRG[sc.then.pr];sc.scale=SCL[sc.then.sc];sc.cb=1;
    crash(t,.3,3);boom(t,bm(sc.pc),.6,1.6);whoosh(t,.9,true,.2)}
  S.ch=chordAt(sc,sc.bi);
  const base=128; // party tempo, up from the Debrief's 116
  const tf=sc.fe=='tick'||sc.fe=='none'?.95:1;
  // every second 8-bar phrase of the B-minor material ends in four bars of 7/4, like the original
  S.bl=(S.dk==1&&sc.pc==11&&e>.5&&sc.fe!='tick'&&((S.bar>>3)&1)&&S.bar%8>=4)?28:16;
  const tb=base*(.97+.03*ss(.25,.9,e))*tf;S.tb+=(tb-S.tb)*.5;S.sd=60/S.tb/4;
  const dt=60/S.tb*.75;dL.delayTime.setTargetAtTime(dt,t,.2);dR.delayTime.setTargetAtTime(dt,t,.2);
  vol.gain.setTargetAtTime(VOL*(.42+.58*ss(.05,.8,e)),t,.7);
  if(sc.bi%sc.cb==0){ // new chord: pad
    const c=S.ch,rt=pcm(c.pc,52);pad(t,c.iv.slice(0,4).map(x=>rt+x),sc.cb*S.bl*S.sd-.1);
    padLP.frequency.setTargetAtTime(500+900*ss(.1,.9,e),t,.4)}
  // filter-cut break in bar 7 of an 8-bar phrase, only when things are busy
  if(S.dk==1&&S.bar%8==7&&e>.55&&sd32(hs(sc.name)+S.bar+sc.bi)()<.45&&!S.lock){S.brkOn=true;brk.frequency.setTargetAtTime(380,t,S.sd*8)}
  if(S.bar%8==0&&S.brkOn){S.brkOn=false;brk.frequency.cancelScheduledValues(t);brk.frequency.setTargetAtTime(20000,t,.03);hiGate.gain.cancelScheduledValues(t);hiGate.gain.setTargetAtTime(1,t,.01);drop(t)}
  S.bplan=bassPlan(sc,e,S.ch)}

const HORN=[[0,6,10],[0,3,6,10,12],[2,6,10,14],[0,4,7,10,12,14]];
function hornStep(t,s,e,ph){
  const sc=S.sc;if(e<.66||S.brkOn||sc.fe=='tick'||!S.ch||S.bl!=16)return;
  const pat=HORN[((S.dk>1?0:sc.mut)+hs(sc.name))%HORN.length];
  if(!pat.includes(s)||(S.bar%4<2&&s>6))return;
  const c=S.ch,rt=pcm(c.pc,50),ms=[rt+c.iv[0]+12,rt+c.iv[1]+12,rt+c.iv[2]+12,rt+c.iv[0]+24];
  stab(t,ms,.17,.034+.03*e,{c0:4200,c1:1100,q:1.4})}

/* ---------- harbour party ---------- */
let crowdG=null;
// house piano on the off-beats, with an open hat to lift it
function partyStep(t,s,e){
  if(!S.ch)return;
  if([0,3,6,10,14].includes(s%16)){const c=S.ch,rt=pcm(c.pc,59);stab(t,c.iv.slice(0,3).map(x=>rt+x).concat(rt+12),.22,.04,{c0:5200,c1:900,q:.8})}
  if(s%4==2&&!S.brkOn)hat(t,.07,true)}
// a few voices going "woo"
function woo(t,v){for(let i=0;i<9;i++){const at=t+R()*.9,f=380+R()*520,o=C.createOscillator(),bp=C.createBiquadFilter(),gn=C.createGain(),p=C.createStereoPanner();
  o.type='sawtooth';o.frequency.setValueAtTime(f,at);o.frequency.exponentialRampToValueAtTime(f*1.45,at+.25);o.frequency.exponentialRampToValueAtTime(f*1.1,at+.8);
  bp.type='bandpass';bp.frequency.value=1100+R()*500;bp.Q.value=2.5;gn.gain.setValueAtTime(.0001,at);gn.gain.linearRampToValueAtTime(v,at+.12);gn.gain.exponentialRampToValueAtTime(.0001,at+.85);
  p.pan.value=R()*1.6-.8;o.connect(bp);bp.connect(gn);gn.connect(p);p.connect(vol);o.start(at);o.stop(at+.9)}}
// ferry horns answering each other across the water
function horn(t,f,pan,v){const lp=C.createBiquadFilter(),gn=C.createGain(),p=C.createStereoPanner();lp.type='lowpass';lp.frequency.value=700;p.pan.value=pan;
  gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.15);gn.gain.setValueAtTime(v,t+1.3);gn.gain.exponentialRampToValueAtTime(.0001,t+2);
  [f,f*1.26].forEach(hz=>{const o=C.createOscillator();o.type='sawtooth';o.frequency.value=hz;o.connect(lp);o.start(t);o.stop(t+2.05)});
  lp.connect(gn);gn.connect(p);p.connect(vol)}
function crowd(){
  const src=C.createBufferSource(),bp=C.createBiquadFilter(),lfo=C.createOscillator(),lg=C.createGain();
  src.buffer=NB;src.loop=true;bp.type='bandpass';bp.frequency.value=850;bp.Q.value=.6;crowdG=C.createGain();crowdG.gain.value=.055;
  lfo.frequency.value=.23;lg.gain.value=.022;lfo.connect(lg);lg.connect(crowdG.gain);src.connect(bp);bp.connect(crowdG);crowdG.connect(vol);src.start();lfo.start()}

/* ---------- scheduler ---------- */
function stepAt(t){
  if(S.pend&&t>=S.pend.t-.002&&(S.pend.imm||(S.pend.ph?(S.pend.go!=null&&S.bs==0&&S.bar>=S.pend.go):S.bs%4==0))){const p=S.pend;S.pend=null;applyScene(p.sc,t,p)}
  if(!S.sc)return;
  if(S.bs==0)barStart(t);
  const s=S.bs,ph=S.bar%4,e=effE();
  if(hook&&s%4==0)hook(t,s==0,e);
  drums(t,s,e,ph);bassStep(t,s,e);arpStep(t,s,e,ph);leadStep(t,s,e,ph);hornStep(t,s,e,ph);fxStep(t,s,e,ph);partyStep(t,s,e);
  S.E+=(S.Et-S.E)*.07;S.Eb*=.94;
  if(++S.bs>=S.bl){S.bs=0;S.bar++}S.step++;
}
function pump(until){
  if(!S.sc)return;
  if(S.nextT<now()-.15)S.nextT=now()+.03;
  let n=0;while(S.nextT<until&&n++<64){stepAt(S.nextT);S.nextT+=S.sd}
}

/* ---------- public API ---------- */
const scalePent=[0,3,5,7,10];
/* list-reveal contours, as pentatonic degrees (0..8): arch, descent, zig-zag thirds, pendulum, climb with a dip */
const ITEM_CONT=[[1,3,5,7,5,3,6,2],[7,5,3,1,3,6,4,2],[2,5,3,6,4,7,5,8],[3,5,2,6,1,7,0,8],[0,2,1,4,3,6,5,7]];
const pentMidi=(i,oct)=>S.sc.pc+(oct||60)+scalePent[((i%5)+5)%5]+12*Math.floor(i/5);
function sched(dt){return now()+Math.max(0,dt)+.012}
return{
  S,
  party(){crowd();this.slide({tag:'punch',boot:true});const t=now();horn(t+.3,110,-.6,.09);woo(t+.9,.03);this.start()},
  cheer(){if(!ready)return;const t=sched(0);crowdG.gain.setTargetAtTime(.16,t,.3);crowdG.gain.setTargetAtTime(.055,t+3,1.2);woo(t,.045);horn(t+.4,98,.6,.1);horn(t+1.7,147,-.5,.07)},
  // one Den Mix mood per show stage, then one for the closing message; each change lands as a drop
  section(i){
    const name=['proud','punch','win','hype','punch','proud','finale','win'][i];
    if(!ready||!name||name==(S.pend?S.pend.sc:S.sc).name)return;
    S.pend={sc:mkScene(name),t:now(),hit:true};
  },
  stop(){clearInterval(timer);timer=0;ready=false},
  init(ctx,dest,clk){C=ctx;clock=clk||null;build(dest);ready=true;S.act=now();S.nextT=now()+.1;return{LP:LPf}},
  setClock(f){clock=f},
  setHook(f){hook=f},
  time(){return ready?now():0},
  drift(k){S.dk=Math.max(1,Math.round(k)||1)},
  start(){if(timer)return;timer=setInterval(()=>{if(ready)pump(now()+S.look)},20)},
  tick(){if(ready)pump(now()+S.look)},
  poke(){S.act=now()},
  ready:()=>ready,

  /* a slide appears. o:{tag,pre,boot,dir} */
  slide(o){
    if(!ready)return;(S.cine||[]).forEach(clearTimeout);S.cine=[];const t=now();S.act=t;killFx();S.lock=!!o.pre;
    duckN.gain.cancelScheduledValues(t);duckN.gain.setTargetAtTime(1,t,.02);
    const name=o.pre?'intro':(MD[o.tag]?o.tag:'bounce');S.postTag=MD[o.tag]?o.tag:'punch';
    if(o.pre){LPf.frequency.cancelScheduledValues(t);LPf.frequency.setTargetAtTime(1300,t,.25)}
    else{LPf.frequency.cancelScheduledValues(t);LPf.frequency.setTargetAtTime(15000,t,.08)}
    if(!o.boot&&S.dk==1&&t-S.lastWh>.18){whoosh(t+.01,.55,(o.dir||1)>0,.17);S.lastWh=t}
    if(S.dk>1&&S.sc&&!o.boot&&!o.pre&&S.sc.name==name){S.pend=null;return}
    const sc=mkScene(name);
    if(!S.sc||o.boot){S.nextT=Math.max(S.nextT,t+.02);applyScene(sc,t,{snap:1});S.pend=null}
    else S.pend={sc,t:t+.3,imm:false,ph:S.dk>1&&!o.pre};
  },
  /* opening titles: hush, heartbeat, build, drop on the big title (8.7s, matches the .cine CSS) */
  cine(){
    if(!ready)return;const t=now(),f=LPf.frequency;S.lock=true;S.pend={sc:mkScene('intro'),t:t+.05,imm:true};
    duckN.gain.cancelScheduledValues(t);duckN.gain.setTargetAtTime(.35,t,.5);f.cancelScheduledValues(t);f.setTargetAtTime(350,t,.4);
    const at=(s,fn)=>S.cine.push(setTimeout(fn,s*1000));
    [1.5,2.7,3.8,4.7,5.5,6.2,6.8,7.3,7.7,8].forEach((x,i)=>at(x,()=>tom(now()+.02,33,.3+i*.03)));
    at(4.7,()=>{const n=now();riser(n+.02,3.6,bm(MD.punch.pc)+24,.24);f.cancelScheduledValues(n);f.setValueAtTime(350,n);f.exponentialRampToValueAtTime(9000,n+3.6);duckN.gain.setTargetAtTime(.7,n,1.2)});
    at(8.35,()=>duckN.gain.setTargetAtTime(.015,now(),.02));
    at(8.7,()=>{const n=now();duckN.gain.cancelScheduledValues(n);duckN.gain.setTargetAtTime(1,n,.004);f.cancelScheduledValues(n);f.setValueAtTime(15000,n);
      S.lock=false;S.postTag='punch';S.pend={sc:mkScene('punch'),t:n,imm:true,hit:true};this.fanfare(0)});
  },
  /* the suspense sequence before a reveal: total reveal happens totalMs after now */
  pre(o){
    if(!ready)return;const t=now(),tot=o.totalMs/1000,r=bm(MD[S.postTag||'punch'].pc)+12;
    riser(t+.05,Math.max(.8,tot-.2),r+12,.24);
    for(let i=0;i<o.lines;i++){const tl=t+(o.startMs+i*o.lineMs)/1000;
      tom(tl,36+i*2,.34);bell(tl,pentMidi(i*2+2,72),.12,(i-1)*.35,.7);}
    const gap=t+tot-.13;duckN.gain.setTargetAtTime(.015,gap,.006);duckN.gain.setTargetAtTime(1,t+tot+.08,.01); // backup release if the reveal runs late
  },
  /* the reveal itself: drop + groove */
  reveal(o){
    if(!ready)return;const t=now();S.act=t;
    S.pend={sc:mkScene(S.postTag||'punch'),t:t,imm:true,hit:true};S.lock=false;
    duckN.gain.cancelScheduledValues(t);duckN.gain.setTargetAtTime(1,t,.004);
  },
  quiz(ok){
    if(!ready)return;const t=now();S.act=t;const sc=S.sc;
    S.pend={sc:mkScene(ok?'qyes':'qno'),t:t,imm:true};
    const r=sched(0);
    if(ok){const ts=pentMidi;[0,5,7,10,12].forEach((k,i)=>bell(r+i*.07,sc.pc+72+[0,4,7,12,16][i],.16,(i-2)*.25,.8));stab(r,[sc.pc+60,sc.pc+64,sc.pc+67,sc.pc+72],.9,.1,{c0:8000,c1:2200})}
    else{bell(r,sc.pc+72,.14,0,.7);bell(r+.16,sc.pc+70,.14,0,.7);bell(r+.34,sc.pc+65,.14,0,1.1);boom(r+.3,bm(sc.pc)+12,.35,1)}
  },
  item(k,total,last,seed){ // list reveal taps. The contour and the voice depend on the slide (seed), so lists don't all sound alike
    if(!ready)return;const t=sched(0),sc=S.sc;S.act=now();S.Eb=Math.min(.3,S.Eb+.07);
    seed=seed|0;const ct=ITEM_CONT[((seed*3+1)%5+5)%5],vc=((seed*2)%3+3)%3;  // consecutive slides never share a contour or a voice
    const d=k-1,pan=(k%2?-.3:.3),v=.18+.02*Math.min(k,5);       // every degree is 0..8: never more than ~1.6 octaves above the base
    if(vc==0){bell(t,pentMidi(d,66),v,pan,.9);pluck(t,pentMidi(d,54),.09,0,.3)}
    else if(vc==1){marimba(t,pentMidi(d,66),v*.95,pan,.42);pluck(t,pentMidi(d,54),.07,0,.22)}
    else{glass(t,pentMidi(d,66),v*.85,pan,.85)}
    if(last){drop(t+.02)}
  },
  hit(){if(!ready)return;S.Eb=Math.min(.3,S.Eb+.1);drop(sched(0))},
  flip(){if(!ready)return;const t=sched(0);whoosh(t,.3,true,.12);bell(t+.2,S.sc.pc+84,.13,0,.6);bell(t+.27,S.sc.pc+91,.1,0,.6)},
  swap(){if(!ready)return;const t=sched(0);whoosh(t,.7,false,.22);boom(t+.05,bm(S.sc.pc),.6,1.2)},
  pops(n){if(!ready)return;const sc=S.sc;for(let i=0;i<Math.min(n,7);i++)bell(sched(i*.11),pentMidi(i*2,72),.07+.01*i,(i%2?.4:-.4),.3)},
  typing(ms){if(!ready)return;S.typeUntil=now()+ms/1000},
  hover(i){if(!ready)return;bell(sched(0),pentMidi(i*2+1,78),.06,(i%2?.5:-.5),.2)},
  count(p){ // 0..1 progress of a number counting up
    if(!ready)return;const k=Math.floor(p*14);if(k>S.ct){S.ct=k;if(k<14)bell(sched(0),pentMidi(k,60),.07+.1*p,Math.sin(k)*.5,.35)}
    if(p>=1&&S.ct<99){S.ct=99;const t=sched(0),sc=S.sc,ts=[sc.pc+60,sc.pc+67,sc.pc+72,sc.pc+79];stab(t,ts,.8,.1,{c0:8000,c1:2500,q:1.1});boom(t,bm(sc.pc),.55,1.1);S.Eb=Math.min(.3,S.Eb+.12)}
  },
  countReset(){S.ct=-1},
  tier(i,n){if(!ready)return;const sc=S.sc,t=sched(0);stab(t,[sc.pc+60+i*2,sc.pc+67+i*2],.35,.06+.02*i,{c0:6000,c1:1500});if(i>0)kick(t,.5+.1*i);S.Eb=Math.min(.3,S.Eb+.05)},
  /* data sonification: notes are {dt, deg(0..), v, pan} */
  run(list,len){if(!ready)return;list.forEach(n=>bell(sched(n.dt),pentMidi(n.deg,60),n.v||.1,n.pan||0,len||.6))},
  accent(dt){if(!ready)return;const t=sched(dt),sc=S.sc;stab(t,[sc.pc+60,sc.pc+67,sc.pc+75],.4,.08,{c0:7000,c1:1600})},
  fanfare(dt){if(!ready)return;const t=sched(dt),sc=S.sc,b=sc.pc+60;
    [[0,[0,4,7]],[.14,[0,4,7,12]],[.34,[2,5,9,14]],[.56,[4,8,11,16]]].forEach(([d,iv],i)=>stab(t+d,iv.map(x=>b+x),i==3?1.6:.5,.09,{c0:8500,c1:2400,q:1.2}));
    kick(t+.56,1);boom(t+.56,bm(sc.pc),.7,1.6);crash(t+.56,.4,2.4);S.Eb=.25},
  glide(dt,dur,pts){ // continuous voice following a data line
    if(!ready||!pts.length)return;const t=sched(dt),sc=S.sc;
    const o=C.createOscillator(),gn=C.createGain(),lp=C.createBiquadFilter(),p=C.createStereoPanner();o.type='triangle';lp.type='lowpass';lp.frequency.value=2600;
    const f=v=>mf(sc.pc+60+Math.round(v*14)*1+0);
    o.frequency.setValueAtTime(f(pts[0]),t);pts.forEach((v,i)=>{if(i)o.frequency.linearRampToValueAtTime(f(v),t+dur*i/(pts.length-1))});
    gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(.09,t+.12);gn.gain.setValueAtTime(.09,t+dur-.1);gn.gain.linearRampToValueAtTime(.0001,t+dur+.25);
    o.connect(lp);lp.connect(gn);gn.connect(p);p.connect(belBus);o.start(t);o.stop(t+dur+.3);
  },
  ringUp(dt,dur,p){ // filling ring: rising tone up to its fraction
    if(!ready)return;const t=sched(dt),sc=S.sc,o=C.createOscillator(),gn=C.createGain();o.type='sine';
    o.frequency.setValueAtTime(mf(sc.pc+60),t);o.frequency.exponentialRampToValueAtTime(mf(sc.pc+60+Math.round(7+12*p)),t+dur);
    gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(.12,t+dur*.9);gn.gain.exponentialRampToValueAtTime(.0001,t+dur+.4);o.connect(gn);gn.connect(belBus);o.start(t);o.stop(t+dur+.5);
    bell(t+dur,sc.pc+60+Math.round(7+12*p),.16,0,1.1);
  }
}}
