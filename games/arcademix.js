/* ============================================================================
   ARCADE MIX: the Den Mix engine (see den_debrief_music.js), retuned for the arcade.
   Same procedural, seeded, never-quite-loops music, but voiced with a hint of chiptune:
   pulse-wave lead and arp (25% / 12.5% / 50% duty), a triangle bass like the NES, a short noise snare, and a thin
   5-bit "crushed" copy of the highs mixed in under the clean sound. It's a hint: the pad, delays and reverb stay.
   Style 'deep' puts all of it underwater (breathing low-pass, wavering pitch, dark wash, the odd bubble), for Deep Dive.
   Pure WebAudio, no samples. Debrief-only calls (quiz, reveal, pre...) are gone; the API is at the bottom.
   ========================================================================== */
const ArcadeMix=(()=>{
'use strict';
let C,clock=null,timer=0,ready=false,hook=null,PW25,PW125,PW50,fxIn,fxDry,fxWet,crushSend,uwLP,bubOut,styleName='chip';
let mix,lowBus,hiBus,hiGate,brk,LPf,duckN,comp,vol,NB,kSat,dIn,dL,dR,rIn;
let padLP,padG,padD,arpG,arpD,leadBus,drumBus,fxBus,belBus,Bv,Lv;
const now=()=>clock?clock():C.currentTime;
const VOL=.3; // master output level: quiet enough to sit under voice chat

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

const stairs=n=>{const k=4096,c=new Float32Array(k);for(let i=0;i<k;i++){const x=i/(k-1)*2-1;c[i]=Math.round(x*n)/n}return c};
function pulseWave(d){const n=48,re=new Float32Array(n+1),im=new Float32Array(n+1);
  for(let h=1;h<=n;h++){re[h]=Math.sin(2*Math.PI*h*d)/(h*Math.PI);im[h]=(1-Math.cos(2*Math.PI*h*d))/(h*Math.PI)}
  return C.createPeriodicWave(re,im)}
const pw=(o,w)=>{o.setPeriodicWave(w);return o};
function build(dest){
  PW25=pulseWave(.25);PW125=pulseWave(.125);PW50=pulseWave(.5);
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
  mix.connect(sat);sat.connect(shelf);shelf.connect(pres);pres.connect(LPf);LPf.connect(duckN);duckN.connect(comp);comp.connect(vol);
  fxStage(dest||C.destination);
  // the chiptune hint: a quantised (about 5-bit), band-limited copy of the highs, mixed in under the clean sound
  crushSend=g(.2);const cr=C.createWaveShaper();cr.curve=stairs(15);const crLP=C.createBiquadFilter();crLP.type='lowpass';crLP.frequency.value=5200;const crG=g(.7);
  hiBus.connect(crushSend);crushSend.connect(cr);cr.connect(crLP);crLP.connect(crG);crG.connect(mix);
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
  const o1=C.createOscillator(),o2=C.createOscillator(),o3=C.createOscillator();o1.type='triangle';pw(o2,PW25);pw(o3,PW125);
  const lp=C.createBiquadFilter();lp.type='lowpass';lp.Q.value=2.4;lp.frequency.value=300;
  const g1=g(.7),g2=g(.16),g3=g(.1),bg=C.createGain();bg.gain.value=0;
  const ws=C.createWaveShaper();ws.curve=curve(1.7);const bLv=g(.3);
  o1.connect(g1);o2.connect(lp);o3.connect(lp);lp.connect(g2);g1.connect(bg);g2.connect(bg);
  bg.connect(ws);ws.connect(bLv);bLv.connect(lowBus);o1.start();o2.start();o3.start();
  Bv={o1,o2,o3,lp,bg,lv:bLv,end:-1,hz:80};
}
function mkLead(){
  const a=C.createOscillator(),b=C.createOscillator(),c=C.createOscillator();pw(a,PW25);pw(b,PW50);c.type='triangle';b.detune.value=3;
  const lp=C.createBiquadFilter();lp.type='lowpass';lp.Q.value=.5;lp.frequency.value=3600;
  const ga=g(.45),gb=g(.22),gc=g(.4),eg=C.createGain();eg.gain.value=0;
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
function kick(t,v,soft){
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
function clap(t,v){v*=1.5;nz(t,.02,v*.7,'highpass',1400,drumBus,{q:.7});nz(t+.012,.11,v*.9,'bandpass',2600,drumBus,{q:.8});
  const o=C.createOscillator(),gn=C.createGain();o.type='square';o.frequency.setValueAtTime(260,t);o.frequency.exponentialRampToValueAtTime(150,t+.07);gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v*.16,t+.003);gn.gain.exponentialRampToValueAtTime(.0001,t+.1);o.connect(gn);gn.connect(drumBus);o.start(t);o.stop(t+.13)}
function tick(t,v,hz){const o=C.createOscillator(),gn=C.createGain();pw(o,PW25);o.frequency.value=hz||1300;gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.001);gn.gain.exponentialRampToValueAtTime(.0001,t+.035);o.connect(gn);gn.connect(drumBus);o.start(t);o.stop(t+.06)}
function tom(t,m,v){const o=C.createOscillator(),gn=C.createGain();o.frequency.setValueAtTime(mf(m+5),t);o.frequency.exponentialRampToValueAtTime(mf(m),t+.12);gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.004);gn.gain.exponentialRampToValueAtTime(.0001,t+.28);o.connect(gn);gn.connect(drumBus);o.start(t);o.stop(t+.32)}
const crash=(t,v,len)=>nz(t,len||2,v,'highpass',4800,fxBus,{att:.004,q:.5});
function boom(t,m,v,len){const o=C.createOscillator(),gn=C.createGain();o.frequency.setValueAtTime(mf(m+7),t);o.frequency.exponentialRampToValueAtTime(mf(m),t+.3);gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.01);gn.gain.exponentialRampToValueAtTime(.0001,t+(len||1.5));o.connect(gn);gn.connect(kSat);o.start(t);o.stop(t+(len||1.5)+.1)}
function droplet(t,m,v,pan,len){ // a drop hitting water: a sine that bends up, with a faint octave "plip" on top
  len=(len||.24)*1.5;const p=C.createStereoPanner(),gn=C.createGain(),o=C.createOscillator(),o2=C.createOscillator(),g2=C.createGain(),f=mf(m);
  o.type='sine';o.frequency.setValueAtTime(f*.78,t);o.frequency.exponentialRampToValueAtTime(f,t+.055);
  o2.type='sine';o2.frequency.setValueAtTime(f*1.56,t);o2.frequency.exponentialRampToValueAtTime(f*2,t+.04);
  gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v*1.6,t+.006);gn.gain.exponentialRampToValueAtTime(.0001,t+len);
  g2.gain.setValueAtTime(.0001,t);g2.gain.linearRampToValueAtTime(v*.5,t+.004);g2.gain.exponentialRampToValueAtTime(.0001,t+.07);
  p.pan.value=pan||0;o.connect(gn);o2.connect(g2);g2.connect(gn);gn.connect(p);p.connect(arpG);o.start(t);o2.start(t);o.stop(t+len+.05);o2.stop(t+.1)}
function pluck(t,m,v,pan,len){
  if(S.deep>.5)return droplet(t,m,v,pan,len);
  len=len||.24;v*=.8;const f=C.createBiquadFilter(),gn=C.createGain(),p=C.createStereoPanner();
  f.type='lowpass';f.Q.value=1.2;f.frequency.setValueAtTime(8000,t);f.frequency.exponentialRampToValueAtTime(2400,t+len*.55);
  gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.004);gn.gain.exponentialRampToValueAtTime(.0001,t+len);
  p.pan.value=pan||0;f.connect(gn);gn.connect(p);p.connect(arpG);
  {const o=C.createOscillator();pw(o,pan>0?PW125:PW25);o.frequency.value=mf(m);o.connect(f);o.start(t);o.stop(t+len+.05)}
}
function bell(t,m,v,pan,len,to){
  len=len||.55;const f=mf(m),o=C.createOscillator(),o2=C.createOscillator(),g1=C.createGain(),g2=C.createGain(),p=C.createStereoPanner();
  o.frequency.value=f;o2.frequency.value=f*3.99;
  g1.gain.setValueAtTime(.0001,t);g1.gain.linearRampToValueAtTime(v,t+.004);g1.gain.exponentialRampToValueAtTime(.0001,t+len);
  g2.gain.setValueAtTime(.0001,t);g2.gain.linearRampToValueAtTime(v*.42,t+.002);g2.gain.exponentialRampToValueAtTime(.0001,t+len*.18);
  p.pan.value=pan||0;o.connect(g1);o2.connect(g2);g1.connect(p);g2.connect(p);p.connect(to||belBus);
  o.start(t);o2.start(t);o.stop(t+len+.05);o2.stop(t+len*.2+.05);
}
function stab(t,ms,len,v,o){o=o||{};
  const f=C.createBiquadFilter(),gn=C.createGain();f.type='lowpass';f.Q.value=o.q||2;
  f.frequency.setValueAtTime(o.c0||7000,t);f.frequency.exponentialRampToValueAtTime(o.c1||1200,t+len*.8);
  gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(v,t+.006);gn.gain.exponentialRampToValueAtTime(.0001,t+len);
  f.connect(gn);gn.connect(o.bus||leadBus);
  ms.forEach(m=>[-8,8].forEach(d=>{const os=C.createOscillator();pw(os,d<0?PW25:PW50);os.frequency.value=mf(m);os.detune.value=d*.4;os.connect(f);os.start(t);os.stop(t+len+.05)}));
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
function drop(t){const m=S.sc?bm(S.sc.pc):40;kick(t,1);boom(t,m,.6,1.2);crash(t,.3,1.8);nz(t,.5,.12,'lowpass',900,fxBus,{to:200})}

/* ---------- state ---------- */
const S={bl:16,sc:null,bs:0,bar:0,step:0,E:.1,Et:.1,Eb:0,act:0,nextT:0,sd:60/118/4,look:.15,lock:false,lastWh:-9,
  postTag:'punch',pend:null,typeUntil:0,ct:-1,tb:118,brkOn:false,dk:1,tm:1,tmT:1,deep:0};

/* ---------- scene = one mood, seeded so it always comes back recognisably ---------- */
const FAM={none:'long',tick:'long',half:'trap',four:'groove',bounce:'bounce'};
function mkMotif(r,rhy,len){ // scale-degree random walk on a rhythm mask
  const m=new Array(16).fill(null);let d=3+Math.floor(r()*4);
  rhy.forEach((s,k)=>{const lead=(k==0)?0:pk(r,[-2,-1,-1,0,1,1,2,3]);d=cl(d+lead,0,len);m[s]=d});
  return m}
function mkScene(name){
  const m=MD[name]||MD.bounce,r=sd32(hs(name)),sc={name,pc:m.pc,scale:SCL[m.sc],pr:PRG[m.pr],fe:m.fe,e:m.e,cb:m.cb,then:m.then||null,bi:-1,mut:0};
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
function effE(){const idle=0;let e=S.lock?Math.min(S.E,.12):S.E+S.Eb;return cl(e*(1-.55*idle),0,1)}

/* ---------- pad ---------- */
function pad(t,notes,dur){
  notes.forEach((m,i)=>[0,1].forEach(j=>{
    const o=C.createOscillator(),gn=C.createGain(),p=C.createStereoPanner();
    o.type='triangle';o.frequency.value=mf(m);o.detune.value=(j?1:-1)*(5+i*1.2);
    p.pan.value=cl((i-1.5)*.3+(j?.5:-.5),-1,1);
    gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(.08,t+.5);gn.gain.setValueAtTime(.08,t+dur);gn.gain.linearRampToValueAtTime(.0001,t+dur+.9);
    o.connect(gn);gn.connect(p);p.connect(padLP);o.start(t);o.stop(t+dur+.95)}))}

/* ---------- voices that persist (bass + lead glide between notes) ---------- */
function bassNote(t,m,dur,vel,gl){
  const f=mf(m);
  [Bv.o1,Bv.o2,Bv.o3].forEach(o=>{o.frequency.cancelScheduledValues(t);
    if(gl&&Bv.end>t-.4){o.frequency.setValueAtTime(Bv.hz,t);o.frequency.exponentialRampToValueAtTime(f,t+gl)}else o.frequency.setValueAtTime(f,t)});
  Bv.hz=f;Bv.end=t+dur;
  Bv.lp.frequency.cancelScheduledValues(t);Bv.lp.frequency.setValueAtTime(260+700*vel,t);Bv.lp.frequency.exponentialRampToValueAtTime(160+260*vel,t+Math.min(dur,.35));
  Bv.bg.gain.cancelScheduledValues(t);Bv.bg.gain.setTargetAtTime(vel,t,.008);Bv.bg.gain.setTargetAtTime(0,t+Math.max(.05,dur-.05),.03)}
function leadNote(t,m,dur,v,gl){
  const f=mf(m);
  [Lv.a,Lv.b,Lv.c].forEach(o=>{o.frequency.cancelScheduledValues(t);
    if(gl&&Lv.end>t-.3){o.frequency.setValueAtTime(Lv.hz,t);o.frequency.exponentialRampToValueAtTime(f,t+gl)}else o.frequency.setValueAtTime(f,t)});
  Lv.hz=f;Lv.end=t+dur;
  const dp=S.deep>.5;
  Lv.lp.frequency.cancelScheduledValues(t);
  if(dp)Lv.lp.frequency.setValueAtTime(900,t);else{Lv.lp.frequency.setValueAtTime(4200,t);Lv.lp.frequency.exponentialRampToValueAtTime(2200,t+Math.min(dur,.4))}
  Lv.vg.gain.cancelScheduledValues(t);Lv.vg.gain.setValueAtTime(0,t);Lv.vg.gain.linearRampToValueAtTime(dp?2.5:7,t+Math.min(dur,.5));
  Lv.eg.gain.cancelScheduledValues(t);Lv.eg.gain.setTargetAtTime(dp?v*.8:v,t,dp?.07:.022);Lv.eg.gain.setTargetAtTime(0,t+Math.max(.06,dur-.06),.06)}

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
  if(sc.then&&sc.bi==sc.then.at){sc.pr=PRG[sc.then.pr];sc.scale=SCL[sc.then.sc];S.Et=sc.then.e;sc.cb=1;
    crash(t,.3,3);boom(t,bm(sc.pc),.6,1.6);whoosh(t,.9,true,.2)}
  S.ch=chordAt(sc,sc.bi);
  const base=sc.pc==11?125:sc.pc==4?116:92.3*1.06; // B minor tune, E minor tune, G# minor tune
  const tf=sc.fe=='tick'||sc.fe=='none'?.95:1;
  // every second 8-bar phrase of the B-minor material ends in four bars of 7/4, like the original
  S.bl=(S.dk==1&&sc.pc==11&&e>.5&&sc.fe!='tick'&&((S.bar>>3)&1)&&S.bar%8>=4)?28:16;
  S.tm+=(S.tmT-S.tm)*.35;const tb=base*(.97+.03*ss(.25,.9,e))*tf*S.tm;S.tb+=(tb-S.tb)*.5;S.sd=60/S.tb/4;
  const dt=60/S.tb*.75;dL.delayTime.setTargetAtTime(dt,t,.2);dR.delayTime.setTargetAtTime(dt,t,.2);
  vol.gain.setTargetAtTime(VOL*(.42+.58*ss(.05,.8,e)),t,.7);
  if(sc.bi%sc.cb==0){ // new chord: pad
    const c=S.ch,rt=pcm(c.pc,52);pad(t,c.iv.slice(0,4).map(x=>rt+x),sc.cb*S.bl*S.sd-.1);
    padLP.frequency.setTargetAtTime(500+900*ss(.1,.9,e),t,.4)}
  // filter-cut break in bar 7 of an 8-bar phrase, only when things are busy
  if(S.dk==1&&S.bar%8==6&&e>.55&&sd32(hs(sc.name)+S.bar+sc.bi)()<.45&&!S.lock){S.brkOn=true;brk.frequency.setTargetAtTime(380,t,S.sd*8)}
  if(S.bar%8==0&&S.brkOn){S.brkOn=false;brk.frequency.cancelScheduledValues(t);brk.frequency.setTargetAtTime(20000,t,.03);hiGate.gain.cancelScheduledValues(t);hiGate.gain.setTargetAtTime(1,t,.01);drop(t)}
  S.bplan=bassPlan(sc,e,S.ch)}

const HORN=[[0,6,10],[0,3,6,10,12],[2,6,10,14],[0,4,7,10,12,14]];
function hornStep(t,s,e,ph){
  const sc=S.sc;if(e<.66||S.brkOn||sc.fe=='tick'||!S.ch||S.bl!=16)return;
  const pat=HORN[((S.dk>1?0:sc.mut)+hs(sc.name))%HORN.length];
  if(!pat.includes(s)||(S.bar%4<2&&s>6))return;
  const c=S.ch,rt=pcm(c.pc,50),ms=[rt+c.iv[0]+12,rt+c.iv[1]+12,rt+c.iv[2]+12,rt+c.iv[0]+24];
  stab(t,ms,.17,.034+.03*e,{c0:4200,c1:1100,q:1.4})}

/* ---------- scheduler ---------- */
function stepAt(t){
  if(S.pend&&t>=S.pend.t-.002&&(S.pend.imm||(S.pend.ph?(S.pend.go!=null&&S.bs==0&&S.bar>=S.pend.go):S.bs%4==0))){const p=S.pend;S.pend=null;applyScene(p.sc,t,p)}
  if(!S.sc)return;
  if(S.bs==0)barStart(t);
  const s=S.bs,ph=S.bar%4,e=effE();
  if(hook&&s%4==0)hook(t,s==0,e);
  if(S.deep>.5){if(R()<.04)bubbles(t+R()*S.sd*2);if(R()<.007)ping(t+R()*S.sd*4)}
  drums(t,s,e,ph);bassStep(t,s,e);arpStep(t,s,e,ph);leadStep(t,s,e,ph);hornStep(t,s,e,ph);fxStep(t,s,e,ph);
  S.E+=(S.Et-S.E)*.07;S.Eb*=.94;
  if(++S.bs>=S.bl){S.bs=0;S.bar++}S.step++;
}
function pump(until){
  if(!S.sc)return;
  if(S.nextT<now()-.15)S.nextT=now()+.03;
  let n=0;while(S.nextT<until&&n++<64){stepAt(S.nextT);S.nextT+=S.sd}
}

/* ---------- output stage: clean (chip) or underwater (deep), crossfaded ---------- */
let master,seaG;
function fxStage(dest){
  master=g(1);master.connect(dest);
  fxDry=g(1);vol.connect(fxDry);fxDry.connect(master);
  // Underwater: a dark low-pass whose cutoff slowly breathes, a slightly seasick pitch wobble (a short delay whose time is
  // swept by two slow LFOs), and a dark wash. Bass and kick sit below the cutoff, so the groove stays and the shine goes.
  fxWet=g(0);fxWet.connect(master);
  uwLP=C.createBiquadFilter();uwLP.type='lowpass';uwLP.frequency.value=1100;uwLP.Q.value=.8;
  const lp2=C.createBiquadFilter();lp2.type='lowpass';lp2.frequency.value=2400;lp2.Q.value=.5;
  // brightness rises and falls like swells passing overhead (two slow LFOs on the cutoff)
  [[.09,520],[.23,150]].forEach(([hz,dp])=>{const o=C.createOscillator(),d=g(dp);o.frequency.value=hz;o.connect(d);d.connect(uwLP.frequency);o.start()});
  // two wavering delay lines, different speeds, mixed together: a slow seasick pitch drift with a phasey, liquid thickness
  const mixW=g(.6);
  [[.012,[[.31,.0050],[.9,.0007]]],[.017,[[.19,.0042],[.57,.0010]]]].forEach(([base,lf])=>{
    const w=C.createDelay(.06);w.delayTime.value=base;
    lf.forEach(([hz,dp])=>{const o=C.createOscillator(),d=g(dp);o.frequency.value=hz;o.connect(d);d.connect(w.delayTime);o.start()});
    lp2.connect(w);w.connect(mixW)});
  vol.connect(uwLP);uwLP.connect(lp2);mixW.connect(fxWet);
  // big dark room around it
  const wash=C.createConvolver();wash.buffer=mkIR(4.2,1);const wg=g(.5);mixW.connect(wash);wash.connect(wg);wg.connect(fxWet);
  // distant glitter: the bright part of the music, bounced around a slow feedback echo, so highs return as faint sparkles from far away
  const gH=C.createBiquadFilter();gH.type='bandpass';gH.frequency.value=2600;gH.Q.value=.8;
  const gD=C.createDelay(1.2),gF=g(.55),gL=C.createBiquadFilter(),gO=g(.07),gP=C.createStereoPanner();
  gD.delayTime.value=.43;gL.type='lowpass';gL.frequency.value=2800;gP.pan.value=.4;
  {const o=C.createOscillator(),d=g(.01);o.frequency.value=.21;o.connect(d);d.connect(gD.delayTime);o.start()}
  hiBus.connect(gH);gH.connect(gD);gD.connect(gL);gL.connect(gF);gF.connect(gD);gL.connect(gP);gP.connect(gO);gO.connect(fxWet);
  // the sea itself: two layers of filtered noise that rise and fall out of step with each other, drifting left and right
  seaG=g(0);seaG.connect(master);
  [[380,.06,.045,-.5],[900,.043,.07,.5]].forEach(([fc,sw,pn,side])=>{
    const src=C.createBufferSource(),f=C.createBiquadFilter(),sg=g(.5),p=C.createStereoPanner();
    src.buffer=NB;src.loop=true;f.type='lowpass';f.frequency.value=fc;f.Q.value=.7;
    const l=C.createOscillator(),ld=g(.45);l.frequency.value=sw;l.connect(ld);ld.connect(sg.gain);l.start();
    const l2=C.createOscillator(),ld2=g(.6);l2.frequency.value=pn;l2.connect(ld2);ld2.connect(p.pan);l2.start();p.pan.value=side*.3;
    src.connect(f);f.connect(sg);sg.connect(p);p.connect(seaG);src.start(0,R()*1.5)});
  bubOut=g(0);bubOut.connect(master);
}
function bubbles(t){ // a rising stream of "blup"s, sometimes a few, sometimes a whole string of them
  const n=1+Math.floor(R()*R()*6),f0=300+R()*600;
  for(let i=0;i<n;i++){
    const tt=t+i*(.055+R()*.1),f=f0*(1+i*.12+R()*.2),len=.06+R()*.09;
    const o=C.createOscillator(),gn=C.createGain(),p=C.createStereoPanner();
    o.type='sine';o.frequency.setValueAtTime(f,tt);o.frequency.exponentialRampToValueAtTime(f*(1.9+R()*.9),tt+len);
    gn.gain.setValueAtTime(.0001,tt);gn.gain.linearRampToValueAtTime(.045+R()*.045,tt+.008);gn.gain.exponentialRampToValueAtTime(.0001,tt+len+.05);
    p.pan.value=R()*1.6-.8;o.connect(gn);gn.connect(p);p.connect(bubOut);o.start(tt);o.stop(tt+len+.1)}
}
function ping(t){ // a far-off sonar / whale-ish note from the key's pentatonic scale, long and soft, with its own echo
  const m=S.sc?pcm(S.sc.pc+pk(R,[0,3,5,7,10]),69):69,f=mf(m),o=C.createOscillator(),gn=C.createGain(),p=C.createStereoPanner(),d=C.createDelay(1),fb=g(.5),dl=C.createBiquadFilter();
  o.type='sine';o.frequency.setValueAtTime(f*1.03,t);o.frequency.exponentialRampToValueAtTime(f,t+.25);
  gn.gain.setValueAtTime(.0001,t);gn.gain.linearRampToValueAtTime(.07,t+.05);gn.gain.exponentialRampToValueAtTime(.0001,t+2.2);
  p.pan.value=R()*1.2-.6;d.delayTime.value=.52;dl.type='lowpass';dl.frequency.value=1200;
  o.connect(gn);gn.connect(p);p.connect(bubOut);p.connect(d);d.connect(dl);dl.connect(fb);fb.connect(d);dl.connect(bubOut);o.start(t);o.stop(t+2.4)}
return{
  S,
  init(ctx,dest,clk){C=ctx;clock=clk||null;build(dest);ready=true;S.dk=2;S.act=now();S.nextT=now()+.1;return true},
  setClock(f){clock=f},
  setHook(f){hook=f},
  time(){return ready?now():0},
  ready:()=>ready,
  start(){if(timer)return;timer=setInterval(()=>{if(ready)pump(now()+S.look)},20)},
  stop(){clearInterval(timer);timer=0},
  tick(){if(ready)pump(now()+S.look)},
  level(v,tc){if(ready)master.gain.setTargetAtTime(v,now(),tc==null?.1:tc)},
  /* 'chip' = clean chiptune-flavoured mix, 'deep' = the same music underwater. sec = how long the crossfade takes */
  style(name,sec){
    if(!ready)return;const d=name==='deep',t=now(),k=Math.max(.01,(sec==null?3:sec)/4);styleName=name;
    fxDry.gain.setTargetAtTime(d?0:1,t,k);fxWet.gain.setTargetAtTime(d?1:0,t,k);
    bubOut.gain.setTargetAtTime(d?.5:0,t,k);seaG.gain.setTargetAtTime(d?.1:0,t,k);crushSend.gain.setTargetAtTime(d?.04:.2,t,k);
    S.tmT=d?.88:1;S.deep=d?1:0;
    if(d){Lv.a.type='triangle';Lv.b.type='sine';Lv.lp.Q.value=.3}else{pw(Lv.a,PW25);pw(Lv.b,PW50);Lv.lp.Q.value=.5}},
  /* change the tune. The first call starts it; later calls hand over at a phrase boundary, never mid-bar */
  mood(name){
    if(!ready)return;const t=now();killFx();name=MD[name]?name:'bounce';
    if(S.sc&&S.sc.name===name&&!S.pend)return;
    const sc=mkScene(name);
    if(!S.sc){S.nextT=Math.max(S.nextT,t+.02);applyScene(sc,t,{snap:1});S.pend=null}
    else S.pend={sc,t:t+.3,imm:false,ph:true}},
  moods:()=>Object.keys(MD),
  styleName:()=>styleName
}})();

/* ============================================================================
   ArcadeMusic: owns the AudioContext, the on/off switch and the tune for the screen being shown.
   Browsers only allow sound after a tap, so nothing starts until the first one (wake). The lobby page owns the sound,
   so it carries on across the games (they're iframes) instead of restarting for each one.
   ========================================================================== */
window.ArcadeMusic=(()=>{
  const AC=window.AudioContext||window.webkitAudioContext;
  let ctx=null,on=true,hold=false,want=null,btn=null,applied=null,gesture=false;
  try{on=localStorage.getItem('arcade-music')!=='off'}catch(e){}
  const paint=()=>{if(btn){btn.textContent=on?'🎵':'🔇';btn.setAttribute('aria-pressed',String(on));btn.title=on?'Music on':'Music off'}};
  const live=()=>on&&!hold&&!document.hidden;
  function apply(){
    if(!ctx||!want)return;
    const first=!applied;
    if(!applied||applied.style!==want.style)ArcadeMix.style(want.style,first?0:3);
    if(!applied||applied.mood!==want.mood)ArcadeMix.mood(want.mood);
    applied={...want}}
  function sync(){ // make the audio match on/hold/visibility
    if(!ctx)return;
    if(live()){ctx.resume();ArcadeMix.level(1,.15)}
    else{ArcadeMix.level(0,.08);setTimeout(()=>{if(!live()&&ctx)ctx.suspend()},450)}}
  function wake(){
    if(!AC||!live()||(!ctx&&!gesture))return;   // no AudioContext until somebody has tapped
    if(!ctx){
      try{ctx=new AC({latencyHint:'playback'})}catch(e){ctx=null;return}
      ArcadeMix.init(ctx);ArcadeMix.level(0,.001);ArcadeMix.start();apply();ArcadeMix.level(1,.4)}
    else if(ctx.state!=='running'){ctx.resume();ArcadeMix.level(1,.15)}}
  const api={
    wake,
    mood(mood,style){want={mood,style:style||'chip'};hold=false;if(ctx){apply();sync()}else wake()},
    tapped(){gesture=true;wake()},
    pause(){hold=true;sync()},
    set(v){on=!!v;try{localStorage.setItem('arcade-music',on?'on':'off')}catch(e){}paint();if(on){gesture=true;wake()}sync()},
    toggle(){api.set(!on)},
    get on(){return on},
    button(){ // one button, moved from screen to screen
      if(!btn){btn=document.createElement('button');btn.type='button';btn.id='music';btn.setAttribute('aria-label','Music');btn.onclick=api.toggle;paint()}
      return btn}
  };
  ['pointerup','touchend','click','keydown'].forEach(e=>addEventListener(e,api.tapped,{capture:true,passive:true}));
  document.addEventListener('visibilitychange',sync);
  return api})();
