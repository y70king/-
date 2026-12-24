const W=1080,H=1920,TAU=Math.PI*2,c=document.getElementById('cv').getContext('2d');
const mk=(w=W,h=H)=>{const o=document.createElement('canvas');o.width=w;o.height=h;return o};
const cl=(v,a=0,b=1)=>Math.max(a,Math.min(b,v)),lerp=(a,b,u)=>a+(b-a)*u,ss=(a,b,x)=>{x=cl((x-a)/(b-a));return x*x*(3-2*x)},eo=u=>1-Math.pow(1-cl(u),3);
const R=i=>{const x=Math.sin(i*127.1+311.7)*43758.5453;return x-Math.floor(x)},n1=x=>{const i=Math.floor(x),f=x-i,u=f*f*(3-2*f);return lerp(R(i),R(i+1),u)*2-1};
// start, clip, options: z zoom from/to, y vertical focus, at first source frame, tr transition (cut|flash|dis|whip), len seconds, gr grade tint
const SH=[
[0,'palm',{z:[1.10,1.0],at:0}],[2.66,'dates',{z:[1,1.08],tr:'dis',len:.35}],
[4.36,'dallah',{z:[1.0,1.10],tr:'dis',len:.4}],[7.2,'pour',{z:[1.04,1.16]}],
[8.93,'fox',{z:[1,1.12],tr:'black',len:.5}],[11.74,'wild',{z:[1.12,1.0],tr:'flash',len:.4}],
[13.24,'snake',{z:[1,1.10],tr:'black',len:.4}],[16.06,'dagger',{z:[1.18,1.04]}],
[17.86,'abaya',{z:[1.0,1.06],tr:'dis',len:.6}],[19.9,'veil',{z:[1.08,1.0],tr:'dis',len:.35}],
[22.3,'storm',{z:[1.0,1.08],tr:'flash',len:.5}],[24.2,'storm2',{z:[1.14,1.02],tr:'dis',len:.3}],
[26.42,'braid',{z:[1,1.08],tr:'black',len:.5}],[28.95,'silk',{z:[1.1,1.0],tr:'dis',len:.4}],
[31.0,'brother',{z:[1.0,1.06],tr:'dis',len:.7}],[33.3,'candle',{z:[1.0,1.08],tr:'dis',len:.4}],[35.75,'chair',{z:[1.0,1.10],tr:'dis',len:.8}],
[38.2,'rain',{z:[1.0,1.08],tr:'black',len:.6}],[40.7,'drops',{z:[1.1,1.0],tr:'dis',len:.35}],
[42.6,'qabrc',{z:[1.0,1.08],tr:'dis',len:.6}],[45.0,'qabrb',{z:[1.06,1.0],tr:'dis',len:.5}],
[47.4,'last',{z:[1.0,1.10],tr:'dis',len:.9}]],END=51.1333;
const HITS=[[3.46,.5],[5.28,.3],[8.42,1.2],[11.1,.8],[12.72,1],[16.85,1.4],[19.1,.3],[22.9,1],[29.92,.3],[32.56,.4],[34.66,1.1],[44.08,.5],[46.18,.7],[48.0,.5]];
const hit=t=>{let v=0;for(const[a,k] of HITS)if(t>=a&&t<a+1)v+=k*Math.exp(-(t-a)*6.5)*ss(0,.04,t-a);return v};
const X=[
[['عاشرناهم',.1],['فكّرنا',1.72]],[['العِشرة',2.7],['تثمر',3.46,1]],0,
[['ثاري',4.4],['الحنظل',5.28,1],['ما',6],['يحلى',6.2]],[['يضل',6.92],['طعمه',7.68],['مُر',8.42,1]],0,
[['بالك',8.98],['تعاشر',10.06],['ثعلب',11.1,1]],[['ما',11.76],['دامك',12.02],['حُر',12.72,1]],0,
[['الغدر',13.3,1],['عادة',14.76],['بطبعه',15.36]],[['ويضل',16.08],['خوّان',16.85,1]],0,
[['غطّيت',17.92],['شعري',19.1,1]],[['والوجه',19.9],['والهبري',21.02,1]],0,
[['عالو',22.42],['عليّا',22.9,1]],[['والولي',24.2],['ما',25.38],['يدري',25.7,1]],0,
[['غطّيت',26.5],['شعري',27.94,1]],[['والوجه',28.72],['وزلوفي',29.92,1]],0,
[['يا',31.06],['مين',31.62],['يبدّل',32.56,1]],[['روح',33.3],['أخوي',33.86],['بروحي',34.66,1]],0,
[['غطّيت',38.32],['شعري',39.72,1]],[['والوجه',40.58],['والندّى',41.78,1]],0,
[['يا',42.68],['أهل',43.2],['الشوارب',44.08,1]],[['بالقبر',45.06],['ممتدّة',46.18,1]],0];
const OUT=[4.2,8.85,13.1,17.7,22.1,26.25,30.8,37.6,42.4,47.3];
const IM={};const load=(n,i)=>IM[n+':'+i]??=new Promise((ok,no)=>{const m=new Image();m.onload=()=>ok(m);m.onerror=()=>no(new Error('missing '+n+i));m.src=`../real/${CL[n][1]}/${n}/${String(i).padStart(4,'0')}.${CL[n][2]}`});
async function shot(g,k,t){const s=SH[k],o=s[2],N=CL[s[1]][0],nx=SH[k+1],e=(nx?nx[0]+(nx[2].len||0)*.6:END+.02),d=e-s[0],u=cl((t-s[0])/d),sp=Math.min(24,(N-1-(o.at||0))/d);const f=cl((o.at||0)+(t-s[0])*sp,0,N-1),i=Math.floor(f),q=f-i;const A=await load(s[1],i),B=q>.04&&i<N-1?await load(s[1],i+1):null;
 const hv=hit(t),z=lerp(o.z[0],o.z[1],u)*(1+.055*hv),dx=n1(t*.9+k*9)*7+n1(t*31)*9*hv,dy=n1(t*.8+k*5+40)*7+n1(t*29+7)*9*hv;const w=W*1.02*z,h=w*A.height/A.width,x=(W-w)/2+dx,y=(H-h)*(o.y??.5)+dy;
 g.globalAlpha=1;g.drawImage(A,x,y,w,h);if(B){g.globalAlpha=q;g.drawImage(B,x,y,w,h);g.globalAlpha=1}
 for(const kk of Object.keys(IM)){if(!kk.startsWith(s[1]+':')||+kk.slice(s[1].length+1)<i-3)if(Object.keys(IM).length>24)delete IM[kk]}}
const V=mk(),v=V.getContext('2d'),BL=mk(270,480),b=BL.getContext('2d');
// static film grain tiles
const GR=[...Array(6)].map((_,k)=>{const o=mk(540,960),x=o.getContext('2d'),d=x.createImageData(540,960);let s=k*7919+13;for(let i=0;i<d.data.length;i+=4){s=(s*1103515245+12345)&0x7fffffff;const g=128+((s>>16)%256-128)*.42;d.data[i]=d.data[i+1]=d.data[i+2]=g;d.data[i+3]=255}x.putImageData(d,0,0);return o});
const TL=mk(1080,760),T=TL.getContext('2d');
function word(tx,x,y,size,u,key,t,out){// right-anchored: soft-focus reveal, brushed gold for key words
 if(u<=0||out<=0)return;const e=eo(u/.55),w=(T.font=`${size}px Am`,T.measureText(tx).width),pad=60;T.setTransform(1,0,0,1,0,0);T.clearRect(0,0,1080,760);T.direction='rtl';T.textAlign='right';T.textBaseline='alphabetic';T.font=`${size}px Am`;
 const X=pad+w,Y=500;let f;if(key){f=T.createLinearGradient(0,Y-size*.75,0,Y+size*.3);f.addColorStop(0,'#fff3c9');f.addColorStop(.32,'#f0c766');f.addColorStop(.52,'#a8701f');f.addColorStop(.62,'#ffe9a8');f.addColorStop(1,'#b98431')}else{f=T.createLinearGradient(0,Y-size*.75,0,Y+size*.3);f.addColorStop(0,'#ffffff');f.addColorStop(1,'#e4d8c4')}
 T.fillStyle=f;T.fillText(tx,X,Y);
 T.globalCompositeOperation='source-atop';const sw=((u*.75)%3.2)*1.5-.35,sx=lerp(X+80,pad-80,sw);const g=T.createLinearGradient(sx-90,0,sx+90,40);g.addColorStop(0,'rgba(255,255,255,0)');g.addColorStop(.5,`rgba(255,255,255,${key?.95:.5})`);g.addColorStop(1,'rgba(255,255,255,0)');T.fillStyle=g;T.fillRect(0,0,1080,760);
 T.globalCompositeOperation='destination-in';const ed=lerp(X+40,pad-260,eo(u/.7)),m=T.createLinearGradient(ed,0,ed+220,0);m.addColorStop(0,'rgba(0,0,0,0)');m.addColorStop(1,'#000');T.fillStyle=m;T.fillRect(0,0,1080,760);T.globalCompositeOperation='source-over';
 const a=e*out,bl=(1-e)*14+(1-out)*10,k=lerp(1.06,1,e)+(key?.05*Math.exp(-u*7):0);c.save();c.translate(x-w/2,y-size*.25);c.scale(k,k);c.translate(-w/2-pad,-(500-size*.25));
 c.globalAlpha=a*.85;c.filter=`blur(${16+bl}px) brightness(0)`;c.drawImage(TL,0,6);c.drawImage(TL,0,6);c.filter=bl>.4?`blur(${bl}px)`:'none';c.globalAlpha=a;c.drawImage(TL,0,0);
 if(key){c.globalCompositeOperation='screen';c.filter='blur(22px)';c.globalAlpha=a*(.28+.6*Math.exp(-u*3));c.drawImage(TL,0,0)}c.restore();c.filter='none'}
const ME=mk(8,8).getContext('2d');
function line(ws,y,size,t,out){const fit=s=>{ME.font=`${s}px Am`;return ws.map(w=>ME.measureText(w[0]).width)};let m=fit(size),gp=size*.24;const tot=()=>m.reduce((a,b)=>a+b,0)+gp*(ws.length-1);if(tot()>930){size*=930/tot();m=fit(size);gp=size*.24}let x=540+tot()/2;ws.forEach((w,i)=>{word(w[0],x,y,size,t-w[1]+.06,w[2],t,out);x-=m[i]+gp})}
async function render(t){let k=0;SH.forEach((s,i)=>{if(t>=s[0]-1e-6)k=i});const s=SH[k],o=s[2],L=o.len||0,p=L&&k?cl((t-s[0])/L):1;
 c.globalCompositeOperation='source-over';c.globalAlpha=1;c.filter='none';c.fillStyle='#000';c.fillRect(0,0,W,H);await shot(c,k,t);
 if(p<1){if(o.tr==='dis'){v.fillRect(0,0,W,H);await shot(v,k-1,t);c.globalAlpha=1-ss(0,1,p);c.drawImage(V,0,0);c.globalAlpha=1}
  if(o.tr==='black'){if(p<.45){await shot(c,k-1,t)}c.fillStyle=`rgba(0,0,0,${p<.45?ss(0,.45,p):1-ss(.45,1,p)})`;c.fillRect(0,0,W,H)}}
 // bloom + grade
 b.filter='blur(7px)';b.globalCompositeOperation='copy';b.drawImage(c.canvas,0,0,270,480);b.filter='none';c.globalCompositeOperation='screen';c.globalAlpha=.20+.12*hit(t);c.drawImage(BL,0,0,W,H);c.globalAlpha=1;
 c.globalCompositeOperation='soft-light';let g=c.createLinearGradient(0,0,0,H);g.addColorStop(0,'rgba(255,196,120,.26)');g.addColorStop(1,'rgba(10,18,36,.50)');c.fillStyle=g;c.fillRect(0,0,W,H);
 c.globalCompositeOperation='multiply';g=c.createRadialGradient(540,860,420,540,900,1250);g.addColorStop(0,'#fff');g.addColorStop(1,'#3a3532');c.fillStyle=g;c.fillRect(0,0,W,H);g=c.createLinearGradient(0,1080,0,1700);g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,'rgba(0,0,0,.52)');c.globalCompositeOperation='source-over';c.fillStyle=g;c.fillRect(0,1080,W,H);
 // floating gold motes, out of focus near the lens
 c.globalCompositeOperation='screen';for(let i=0;i<34;i++){const z=R(i+50),x=((R(i)*1300+t*(12+z*34)+n1(t*.4+i)*60)%1300)-110,y=((R(i+9)*2100-t*(16+z*46)+n1(t*.3+i*3)*50)%2100+2100)%2100-90,r=z>.85?16+z*20:1.6+z*3.4,a=(z>.85?.07:.5)*(.5+.5*Math.sin(t*(1+z)+i));g=c.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,`rgba(255,214,140,${a})`);g.addColorStop(z>.85?.8:.3,`rgba(255,190,100,${a*.7})`);g.addColorStop(1,'rgba(255,180,90,0)');c.fillStyle=g;c.fillRect(x-r,y-r,r*2,r*2)}
 if(o.tr==='flash'&&p<1){c.fillStyle=`rgba(255,226,170,${.85*Math.pow(1-p,2)})`;c.fillRect(0,0,W,H)}
 const hv=hit(t);if(hv>.02){c.fillStyle=`rgba(255,220,160,${.10*hv})`;c.fillRect(0,0,W,H)}c.globalCompositeOperation='source-over';
 let bl=0,ln=0;for(const l of X){if(!l){bl++;ln=0;continue}const st=bl?OUT[bl-1]:-1;if(t>st-.2&&t<OUT[bl]+.35)line(l,ln?1610:1385,ln?178:178,t,1-ss(OUT[bl]-.1,OUT[bl]+.3,t));ln++}
 if(t>47.8){const u=t-47.9;word('أخوي',540+(ME.font='400px Am',ME.measureText('أخوي').width)/2,1060,400,u,1,t,1-ss(50.3,51.0,t))}
 // light swallows the ending and opens the film again
 const wl=Math.max(ss(50.2,51.1,t),1-ss(0,.3,t));if(wl>0){c.globalCompositeOperation='source-over';c.fillStyle=`rgba(255,232,190,${wl*.92})`;c.fillRect(0,0,W,H)}
 c.globalCompositeOperation='overlay';c.globalAlpha=.16;const G=GR[Math.floor(t*24)%6];c.drawImage(G,0,0,W,H);c.globalAlpha=1;c.globalCompositeOperation='source-over'}
window.render=render;
