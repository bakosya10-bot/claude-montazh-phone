import * as T from 'three';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {SVGLoader} from 'three/examples/jsm/loaders/SVGLoader.js';
import G from './glyphs.json';
const SAND='#E2CBB0',CREAM='#F6EEE2',BR='#2F261E',RED='#960E18',BOR='#4F0F1A';
const R=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});R.setSize(1080,1920);R.toneMapping=T.NoToneMapping;R.shadowMap.enabled=true;R.shadowMap.type=T.VSMShadowMap;
document.getElementById('gl').appendChild(R.domElement);
const S=new T.Scene(),cam=new T.PerspectiveCamera(25,1080/1920,1,200);cam.position.z=43.3;
S.environment=new T.PMREMGenerator(R).fromScene(new RoomEnvironment(),.04).texture;S.environmentIntensity=.55;
const L=new T.DirectionalLight('#fff3e2',1.9);L.position.set(-5,10,22);L.castShadow=true;L.shadow.mapSize.set(1024,1024);Object.assign(L.shadow.camera,{left:-9,right:9,top:14,bottom:-12,near:1,far:60});L.shadow.radius=12;L.shadow.blurSamples=10;L.shadow.bias=-.0006;L.shadow.normalBias=.03;S.add(L);
const back=new T.Mesh(new T.PlaneGeometry(60,60),new T.ShadowMaterial({opacity:.33}));back.position.z=-1.5;back.receiveShadow=true;S.add(back);
const cl=x=>Math.min(1,Math.max(0,x)),E=x=>1-Math.pow(1-cl(x),3),IO=x=>{x=cl(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2},Bk=x=>{x=cl(x);const c=1.5;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)},In=x=>{x=cl(x);return x*x*x};
const P=(t,a,d=.6)=>(t-a)/d;
const imgs={};const load=(n,u)=>new Promise(r=>{const i=new Image;i.onload=()=>{imgs[n]=i;r()};i.onerror=()=>{throw n};i.src=u});
function tex(w,h,f){const c=document.createElement('canvas');c.width=w*100*1.5;c.height=h*100*1.5;const x=c.getContext('2d');x.scale(1.5,1.5);f(x,w*100,h*100);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return t}
const std=(c,o={})=>new T.MeshPhysicalMaterial({color:c,roughness:.42,metalness:0,clearcoat:.35,clearcoatRoughness:.35,...o});
// rounded slab with printed face
function slab(w,h,d,r,side,face){const g=new T.Group,b=new T.Mesh(new RoundedBoxGeometry(w,h,d,6,Math.min(r,d/2)),std(side));
 const sh=rr(w,h,r);const geo=new T.ExtrudeGeometry(sh,{depth:d-.16,bevelEnabled:true,bevelSize:.08,bevelThickness:.08,bevelSegments:5,curveSegments:16});geo.translate(0,0,-(d-.16)/2);b.geometry=geo;b.castShadow=b.receiveShadow=true;g.add(b);
 if(face){const f=new T.ShapeGeometry(rr(w-.06,h-.06,Math.max(.05,r-.03)),16);const p=f.attributes.position,u=f.attributes.uv;for(let i=0;i<p.count;i++)u.setXY(i,p.getX(i)/w+.5,p.getY(i)/h+.5);
  const m=new T.Mesh(f,new T.MeshPhysicalMaterial({map:tex(w,h,face),roughness:.5,clearcoat:.3,clearcoatRoughness:.3}));m.position.z=d/2+.012;m.receiveShadow=true;g.add(m);g.face=m}
 return g}
function rr(w,h,r){const p=[];[[1,-1,-.5],[1,1,0],[-1,1,.5],[-1,-1,1]].forEach(([a,b,q])=>{for(let i=0;i<=14;i++){const t=(q+i/28)*Math.PI;p.push(new T.Vector2(a*(w/2-r)+Math.cos(t)*r,b*(h/2-r)+Math.sin(t)*r))}});return new T.Shape(p)}
function glyph(ch,h,d,col){const p=new SVGLoader().parse(`<svg xmlns="http://www.w3.org/2000/svg"><path d="${G[ch].d}"/></svg>`).paths[0];const sh=SVGLoader.createShapes(p),k=h/700;
 const g=new T.ExtrudeGeometry(sh,{depth:d/k,bevelEnabled:true,bevelSize:9,bevelThickness:9,bevelSegments:5,curveSegments:20});g.scale(k,k,k);g.center();const m=new T.Mesh(g,std(col));m.castShadow=m.receiveShadow=true;return m}
const fill=(x,c,w,h)=>{x.fillStyle=c;x.fillRect(0,0,w,h)};
const txt=(x,s,px,py,size,c,wt=700,al='left')=>{x.fillStyle=c;x.font=`${wt} ${size}px "Inter Variable"`;x.letterSpacing=-size*.035+'px';x.textAlign=al;x.fillText(s,px,py)};
const cover=(x,i,X,Y,W,H,fx=.5,fy=.5)=>{const k=Math.max(W/i.width,H/i.height),sw=W/k,sh=H/k;x.drawImage(i,(i.width-sw)*fx,(i.height-sh)*fy,sw,sh,X,Y,W,H)};
const play=(x,px,py,s,c)=>{x.fillStyle=c;x.beginPath();x.moveTo(px-s*.4,py-s*.55);x.lineTo(px+s*.6,py);x.lineTo(px-s*.4,py+s*.55);x.fill()};
const rrect=(x,X,Y,W,H,r,c)=>{x.fillStyle=c;x.beginPath();x.roundRect(X,Y,W,H,r);x.fill()};
const scenes=[];const CY=2.0;
function scene(a,b,bg,build){const g=new T.Group;g.position.y=CY;S.add(g);scenes.push({a,b,bg,g,up:build(g)})}
function wave(x,X,Y,W,H,c){x.fillStyle=c;for(let i=0;i<W/11;i++){const h=H*(.25+.75*Math.abs(Math.sin(i*1.7)*Math.cos(i*.37)));x.fillRect(X+i*11,Y+H/2-h/2,5,h)}}
function hand(){const s=new T.Shape;s.moveTo(0,0);s.lineTo(0,-1.7);s.lineTo(.42,-1.32);s.lineTo(.7,-1.95);s.lineTo(1,-1.82);s.lineTo(.73,-1.2);s.lineTo(1.25,-1.15);s.closePath();const g=new T.Mesh(new T.ExtrudeGeometry(s,{depth:.15,bevelEnabled:true,bevelSize:.07,bevelThickness:.07,bevelSegments:4}),std('#ffffff'));g.castShadow=true;return g}
const videoFace=(i,fx=.5,fy=.5)=>(x,w,h)=>{cover(x,imgs[i],0,0,w,h,fx,fy);x.fillStyle='#0003';x.fillRect(0,0,w,h);x.fillStyle='#ffffffdd';x.beginPath();x.arc(w/2,h*.5,46,0,7);x.fill();play(x,w/2,h*.5,38,BR);x.fillStyle='#fff8';x.fillRect(30,h-44,w-60,5);x.fillStyle='#fff';x.fillRect(30,h-44,(w-60)*.35,5)};
window.ready=(async()=>{
await document.fonts.load('700 40px "Inter Variable"','Қадам Claude');await document.fonts.load('400 40px "Inter Variable"','Қадам Claude');await document.fonts.ready;
await Promise.all([['stair','../reel/p_stair.jpg'],['cafe','../reel/p_cafe.jpg'],['desk','../reel/p_desk.jpg'],['self','../reel/p_self.jpg'],['capcut','../reel/capcut.jpg'],['vn','../reel/vn.jpg'],['inshot','../reel/inshot.jpg'],['edits','../reel/four.jpg'],['claude','claude.jpg']].map(a=>load(...a)));
const icon=(n,s)=>slab(s,s,.55,s*.23,n=='edits'?'#1a1a1a':n=='claude'?'#c96442':n=='inshot'?'#ff2f5c':'#f3f3f3',(x,w,h)=>x.drawImage(imgs[n],0,0,w,h));
// 1 hook: video card
scene(0,2.35,'l',g=>{const c=slab(4.7,7,.35,.45,'#fff',videoFace('stair',0,1));g.add(c);return t=>{const p=E(P(t,-.35,.9));c.rotation.set(.12-.05*t,-1.5*(1-p)-.42+.2*t,.05);c.position.y=-6*(1-p);}});
// 2 apps
scene(2.35,5.43,'d',g=>{const A=['capcut','vn','inshot','edits'].map((n,i)=>{const o=icon(n,2.9);g.add(o);return o});return t=>A.forEach((o,i)=>{const p=Bk(P(t,2.4+i*.16,.6)),X=i%2?1.75:-1.75,Y=i<2?1.75:-1.75;const f=In(P(t,4.5+i*.07,.75));o.position.set(X+(i%2?1.2:-1.2)*f,Y-1.2*f,-8*(1-p)-3*f);o.rotation.set(.18+2.4*f,(i%2?-.38:.38)+1.8*(1-p)+.06*Math.sin(t*2+i),(i%2?-1.2:1.2)*f);o.scale.setScalar(Math.max(.001,p*(1-f)))})});
// 3 claude
scene(5.43,7.06,'l',g=>{const o=icon('claude',4.6);g.add(o);return t=>{const p=E(P(t,5.43,.85));o.rotation.set(.16,-.36-Math.PI*2*(1-p)+.1*(t-6),-.05);o.scale.setScalar(.35+.65*Bk(P(t,5.43,.6)))}});
// 4 clock
scene(7.06,12.65,'d',g=>{const k=new T.Group;g.add(k);const rim=new T.Mesh(new T.TorusGeometry(3,.34,24,90),std(SAND,{roughness:.3}));rim.castShadow=true;const f=new T.Mesh(new T.CylinderGeometry(3,3,.4,90),std(CREAM));f.rotation.x=Math.PI/2;f.receiveShadow=f.castShadow=true;k.add(rim,f);
 for(let i=0;i<12;i++){const m=new T.Mesh(new T.BoxGeometry(i%3?.08:.14,i%3?.28:.5,.08),std(BR));const a=i*Math.PI/6;m.position.set(Math.sin(a)*2.4,Math.cos(a)*2.4,.24);m.rotation.z=-a;k.add(m)}
 const H=(l,w,c,z)=>{const q=new T.Group,m=new T.Mesh(new RoundedBoxGeometry(w,l,.1,3,.04),std(c));m.position.y=l/2-.25;m.castShadow=true;q.add(m);q.position.z=z;k.add(q);return q};const hh=H(1.6,.2,BR,.34),mm=H(2.35,.14,RED,.48);const cap=new T.Mesh(new T.SphereGeometry(.2,20,20),std(RED));cap.position.z=.5;k.add(cap);
 return t=>{const p=E(P(t,7.06,.9));k.scale.setScalar(.4+.6*Bk(P(t,7.06,.7)));k.rotation.set(-.16,.5-1.4*(1-p)-.06*(t-7),0);const min=10*IO(P(t,9.2,.9))+350*IO(P(t,10.7,1.7));mm.rotation.z=-min/60*Math.PI*2;hh.rotation.z=-(9+min/60)/12*Math.PI*2}});
// 5 three chores
scene(12.65,16,'l',g=>{const mk=(c,f)=>{const o=slab(5.9,1.75,.45,.42,c,f);g.add(o);return o};const A=[
 mk(RED,(x,w,h)=>{fill(x,RED,w,h);wave(x,190,45,150,85,'#fff9');wave(x,440,45,120,85,'#fff9');x.setLineDash([10,9]);x.strokeStyle='#fff';x.lineWidth=5;x.beginPath();x.moveTo(390,18);x.lineTo(390,h-18);x.stroke();txt(x,'пауза',36,104,46,'#fff')}),
 mk('#ffffff',(x,w,h)=>{fill(x,'#fff',w,h);txt(x,'субтитр',36,104,46,BR);rrect(x,280,52,270,26,13,SAND);rrect(x,280,98,180,26,13,'#eadfce')}),
 mk(BR,(x,w,h)=>{fill(x,BR,w,h);txt(x,'музыка',36,104,46,SAND);wave(x,270,40,280,95,SAND)})],T0=[12.68,13.58,14.78];
 return t=>{g.rotation.set(.3,-.42+.05*(t-13),.04);A.forEach((o,i)=>{const p=Bk(P(t,T0[i],.6));o.position.set((i-1)*.3+(i%2?1:-1)*9*(1-p),2.3-i*2.3,(i-1)*.3);o.rotation.y=(1-p)*(i%2?1.5:-1.5)})}});
// 6 gallery carousel
scene(16,19.03,'d',g=>{const A=['desk','cafe','stair','self','desk','cafe','stair','self'].map((n,i)=>{const o=slab(3.1,4.9,.2,.32,'#fff',videoFace(n,.4,.9));g.add(o);return o});return t=>{const r=-.3+1.9*IO(P(t,15.7,2.9)),s=E(P(t,17.6,1.3));g.position.y=CY;A.forEach((o,i)=>{const a=i*Math.PI/4+r,rad=4.6;o.position.set(Math.sin(a)*rad,-.1,Math.cos(a)*rad-5.6);o.rotation.set(0,a,0);o.scale.setScalar(.9*E(P(t,16-.2+i*.03,.6))+.001)});g.rotation.x=.16}});
// 7 big 3
scene(19.03,21.79,'l',g=>{const o=glyph('3',6.4,1.5,RED);g.add(o);return t=>{const p=E(P(t,19.1,1));o.rotation.set(.1,.5-5.2*(1-p)-.15*(t-20),0);o.scale.setScalar(Math.max(.001,Bk(P(t,19.05,.7))))}});
// 8 step1 drop video into tray
scene(21.79,23.98,'d',g=>{const ph=slab(4.9,7.2,.5,.7,'#1b1511',(x,w,h)=>{fill(x,CREAM,w,h);x.drawImage(imgs.claude,w/2-50,60,100,100);txt(x,'видеоңды осында таста',w/2,215,30,'#2F261E99',400,'center');x.setLineDash([16,13]);x.strokeStyle='#2F261E66';x.lineWidth=4;x.beginPath();x.roundRect(60,260,w-120,380,30);x.stroke()});g.add(ph);const v=slab(3.3,3.4,.28,.3,'#fff',videoFace('cafe',.4,.3));g.add(v);const h=hand();h.scale.setScalar(.8);g.add(h);return t=>{const p=E(P(t,21.79,.7)),q=IO(P(t,22.3,1));g.rotation.set(.1,-.4+.12*(t-22),0);ph.position.y=0;ph.scale.setScalar(Math.max(.001,p));ph.rotation.y=-1.2*(1-p);v.position.set(6*(1-q),-.95+1.2*(1-q),2.6-2.15*q+.05);v.rotation.set(0,.5*(1-q),-.35*(1-q));v.scale.setScalar(E(P(t,22,.4))+.001);h.position.set(v.position.x+.6,v.position.y-.7,v.position.z+.5);h.visible=t>22&&t<23.7}});
// 9 step2 bubble
scene(23.98,27.32,'l',g=>{const full=['Минимализм болсын,','субтитрі жұқа,','түсі жылы'];const b=slab(6.7,3.6,.5,.7,'#fff',()=>{});g.add(b);const ic=icon('claude',1.7);g.add(ic);let last=-1;return t=>{const n=Math.round(42*cl((t-24.8)/2));if(n!=last){last=n;const old=b.face.material.map;b.face.material.map=tex(6.7,3.6,(x,w,h)=>{fill(x,'#fff',w,h);let k=n;full.forEach((s,i)=>{txt(x,s.slice(0,Math.max(0,k)),52,110+i*80,54,i==2?RED:BR,i==2?700:400);k-=s.length})});old.dispose()}const p=Bk(P(t,24,.65));b.scale.setScalar(Math.max(.001,p));b.rotation.set(.14,.4-.1*(t-24),.02);ic.position.set(-3+0,2.5,1);ic.scale.setScalar(Math.max(.001,Bk(P(t,24.4,.6))));ic.rotation.set(.15,.5+2*(1-E(P(t,24.4,.8))),.1)}});
// 10 step3 ok button
scene(27.32,30.06,'d',g=>{const A=[['stair',0,-.5],['cafe',.4,0],['desk',.5,.5]].map(([n],i)=>{const o=slab(2.3,3.6,.22,.28,'#fff',(x,w,h)=>{cover(x,imgs[n],0,0,w,h,.3,1);x.fillStyle='#2F261Ecc';x.fillRect(0,0,w,110);rrect(x,22,34,150,18,9,SAND);rrect(x,22,66,100,14,7,'#fff9')});g.add(o);return o});const b=slab(3.6,1.6,.9,.78,RED,(x,w,h)=>{fill(x,RED,w,h);txt(x,'ок',w/2,h/2+28,84,'#fff',700,'center')});g.add(b);const h=hand();g.add(h);return t=>{g.rotation.set(.12,.28-.1*(t-28),0);A.forEach((o,i)=>{const p=Bk(P(t,27.4+i*.14,.6));o.position.set((i-1)*2.35,1.7-.8*(1-p),i==1?.5:0);o.rotation.y=(1-i)*.3;o.scale.setScalar(Math.max(.001,p))});const pr=Math.sin(Math.PI*cl(P(t,29,.35)));b.position.set(0,-2.2,1-.5*pr);b.scale.setScalar(Math.max(.001,Bk(P(t,28.4,.55))));const q=E(P(t,28.55,.5));h.position.set(.75+7*(1-q),-1.75-.2*(1-q),2.1-.5*pr)}});
// 11 timeline layers
scene(30.06,33.87,'l',g=>{const A=[[30.08,RED,(x,w,h)=>{fill(x,RED,w,h);txt(x,'субтитр',40,100,54,'#fff')}],[31.04,BR,(x,w,h)=>{fill(x,BR,w,h);['stair','cafe','desk','self'].forEach((n,i)=>cover(x,imgs[n],300+i*85,18,78,h-36,.4,.8));txt(x,'анимация',36,98,48,SAND)}],[32.16,'#ffffff',(x,w,h)=>{fill(x,'#fff',w,h);txt(x,'дыбыс',40,100,54,BR);wave(x,240,35,390,95,RED)}]].map(([a,c,f],i)=>{const o=slab(6.8,1.6,.4,.3,c,f);o.a=a;g.add(o);return o});const pl=new T.Mesh(new RoundedBoxGeometry(.09,7.4,.09,2,.04),std('#C9A26B'));pl.castShadow=true;g.add(pl);return t=>{g.rotation.set(-.42,.42-.06*(t-31),.1);A.forEach((o,i)=>{const p=Bk(P(t,o.a,.65));o.position.set((i==1?-1:1)*10*(1-p),2-i*2,0);});pl.position.set(-2.9+5.6*cl((t-32.7)/1.3),0,.5);pl.visible=t>32.7}});
// 12 flip card / question
scene(33.87,40.12,'d',g=>{const c=slab(4.6,6.6,.4,.45,'#fff',videoFace('cafe',.4,.5));g.add(c);const q=glyph('?',6.2,1.5,SAND);g.add(q);return t=>{const p=E(P(t,33.87,.8)),f=IO(P(t,35.9,.7));c.rotation.set(.1,-.35-1.4*(1-p)+.1*(t-34)+1.6*f,0);c.scale.setScalar(Math.max(.001,1-f));const z=Bk(P(t,36.3,.7));q.scale.setScalar(Math.max(.001,z));q.visible=t>36.3;q.rotation.set(.08,.45-3*(1-E(P(t,36.3,1)))-.16*(t-37),0);const s=E(P(t,38.8,1));q.position.y=-.5*s;q.rotation.z=-.16*s}});
// 13 club card
scene(40.12,44.12,'l',g=>{const c=slab(6.4,4.1,.3,.42,BOR,(x,w,h)=>{const G2=x.createLinearGradient(0,0,w,h);G2.addColorStop(0,RED);G2.addColorStop(1,BOR);fill(x,G2,w,h);txt(x,'Контент',44,118,88,CREAM,800);txt(x,'клуб',44,204,88,CREAM,800);txt(x,'@albanu_blog',44,h-44,30,CREAM,400);rrect(x,w-226,h-86,182,54,27,SAND);txt(x,'1 ай бірге',w-135,h-50,28,BR,700,'center')});g.add(c);const se=new T.Mesh(new T.PlaneGeometry(1.7,1.7),new T.MeshStandardMaterial({map:null,transparent:true,roughness:.35,metalness:.25}));se.material.map=new T.TextureLoader().load('../reel/seal.png');se.material.map.colorSpace=T.SRGBColorSpace;se.position.set(2.15,.95,.22);c.add(se);return t=>{const p=E(P(t,40.12,1.1));c.rotation.set(.16,-.45+Math.PI*2*(p-1)+.16*(t-41),.07);c.position.y=0;c.scale.setScalar(Math.max(.001,p))}});
// 14 day
scene(44.12,50.78,'d',g=>{const A=[[44.15,'Таңертең','идея + сценарий',CREAM,BR,RED],[46.8,'Кешке дейін','видео',SAND,BR,BOR],[48.4,'Куратор','кері байланыс',RED,'#fff','#fff']].map(([a,h1,h2,c,f1,f2],i)=>{const o=slab(6.3,2.05,.45,.42,c,(x,w,h)=>{fill(x,c,w,h);txt(x,h1,44,76,40,f1,400);txt(x,h2,44,146,62,f2,800);x.strokeStyle=f2;x.lineWidth=11;x.lineCap=x.lineJoin='round';if(i==2){x.beginPath();x.moveTo(w-112,104);x.lineTo(w-86,132);x.lineTo(w-44,78);x.stroke()}if(i==1)play(x,w-84,104,54,f2)});o.a=a;g.add(o);return o});return t=>{g.rotation.set(.14,-.34+.05*(t-46),.02);A.forEach((o,i)=>{const p=Bk(P(t,o.a,.7));o.position.set(10*(1-E(P(t,o.a,.7))),2.45-i*2.45,0);o.rotation.set(0,1.3*(1-p),0);o.scale.setScalar(Math.max(.001,E(P(t,o.a,.4))))})}});
// 15 claude again + her card
scene(50.78,52.78,'l',g=>{const o=icon('claude',4.2);g.add(o);return t=>{const p=E(P(t,50.78,.9));o.rotation.set(.16,.4+Math.PI*2*(1-p)-.1*(t-51),.05);o.scale.setScalar(.4+.6*Bk(P(t,50.78,.6)))}});
// 16 CTA
scene(52.78,99,'d',g=>{const c=slab(4.6,5,.35,.5,'#fff',(x,w,h)=>cover(x,imgs.self,0,0,w,h,.62,1));g.add(c);const L4=[...'КЛУБ'].map(ch=>{const o=glyph(ch,1.85,.7,SAND);g.add(o);return o});const W=[...'КЛУБ'].map(c=>G[c].w*1.85/700),tot=W.reduce((a,b)=>a+b);let x=-tot/2;const X=W.map(w=>{const r=x+w/2;x+=w;return r});return t=>{const p=E(P(t,52.78,.9)),u=IO(P(t,55.3,.7));c.rotation.set(.08,-.35-1.3*(1-p)+.06*(t-54),0);c.position.set(0,1.35*u+.2,-.5*u);c.scale.setScalar(Math.max(.001,p)*(1-.08*u));L4.forEach((o,i)=>{const q=Bk(P(t,56.05+i*.07,.55));o.visible=t>56;o.position.set(X[i],-2.75+.07*Math.sin(t*2.4+i),1);o.scale.setScalar(Math.max(.001,q));o.rotation.set(.1,-.3+2*(1-E(P(t,56.05+i*.07,.8))),0)})}});
S.traverse(o=>{if(o.isMesh&&o.frustumCulled)o.frustumCulled=false});
})();
// words
const cap=document.getElementById('cap');let cur=-1;
window.seek=t=>{const s=scenes.find(s=>t>=s.a&&t<s.b)||scenes.at(-1);scenes.forEach(x=>x.g.visible=x==s);s.up(t);document.body.className=s.bg;back.material.opacity=s.bg=='d'?.42:.2;R.render(S,cam);
 const i=SUBS.findIndex((c,i)=>t>=c[0][1]-.06&&t<(SUBS[i+1]?SUBS[i+1][0][1]-.06:99));if(i!=cur){cur=i;cap.innerHTML=i<0?'':SUBS[i].map(w=>`<span class="${w[3]?'b':''}">${w[0].replace(/[.,]$/,'')}</span>`).join(' ')}
 if(i>=0)[...cap.children].forEach((e,j)=>{const p=E((t-SUBS[i][j][1]+.06)/.28);e.style.opacity=p;e.style.transform=`translateY(${18*(1-p)}px)`;e.style.filter=p<1?`blur(${6*(1-p)}px)`:''})};
