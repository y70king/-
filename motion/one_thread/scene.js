const W=1080,H=1920,TAU=Math.PI*2,END=51.16,BP=0.7431,B0=0.467;
const X=document.getElementById('cv').getContext('2d');
const mk=(w=W,h=H)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
const TC=mk(),T2=TC.getContext('2d'),BG=mk(),BX=BG.getContext('2d');
const cl=(v,a=0,b=1)=>Math.max(a,Math.min(b,v)),lerp=(a,b,u)=>a+(b-a)*u;
const ss=(a,b,x)=>{x=cl((x-a)/(b-a));return x*x*(3-2*x)};
const io=u=>{u=cl(u);return u<.5?4*u*u*u:1-Math.pow(-2*u+2,3)/2},eo=u=>1-Math.pow(1-cl(u),3),ei=u=>Math.pow(cl(u),3);
const R=i=>{const x=Math.sin(i*127.1+311.7)*43758.5453;return x-Math.floor(x)};
const n1=x=>{const i=Math.floor(x),f=x-i,u=f*f*(3-2*f);return lerp(R(i),R(i+1),u)*2-1};
const E=(k,t)=>{const a=ENV[k],x=cl(t*30,0,a.length-1.01),i=Math.floor(x);return lerp(a[i],a[i+1],x-i)};
const beat=t=>{const v=(t-B0)/BP;return v<0?0:Math.exp(-(v-Math.floor(v))*4)};
const win=(t,a,b,fi=.5,fo=.5)=>ss(a,a+fi,t)*(1-ss(b-fo,b,t));
const GOLD='#d9a441',IV='#f3e8d3';
// ---------- thread shapes (all resampled to N points so any shape can become any other)
const N=420;
const svg=d=>{const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',d);const L=p.getTotalLength(),o=[];for(let i=0;i<N;i++){const q=p.getPointAtLength(L*i/(N-1));o.push([q.x,q.y])}return o};
const fn=f=>Array.from({length:N},(_,i)=>f(i/(N-1)));
const SH={
 trunk:svg('M-80 1130 C180 1175 440 1170 510 1070 C545 1010 540 930 540 860'),
 hang:svg('M540 -80 C530 100 552 250 540 412'),
 fox:svg('M-80 1040 C80 1040 170 930 225 770 C225 640 245 500 285 350 C365 405 415 470 448 540 C505 515 575 515 632 540 C665 470 715 405 795 350 C835 500 855 640 855 770 C765 810 640 900 590 1020 C570 1062 510 1062 490 1020 C440 900 315 810 225 770 C350 735 455 775 500 880 C515 925 520 960 540 985 C560 960 565 925 580 880 C625 775 730 735 855 770 C910 930 1000 1040 1160 1040'),
 falcon:svg('M-80 1120 C-20 860 10 640 48 470 C190 400 370 480 462 610 C466 535 492 482 545 478 C590 476 612 502 612 528 L654 560 Q622 566 618 610 C710 480 890 400 1032 470 Q985 610 915 602 Q895 705 820 690 Q790 785 712 762 Q680 830 628 815 C632 910 640 1000 655 1075 Q540 1125 425 1075 C440 1000 448 910 452 815 Q400 830 368 762 Q290 785 260 690 Q185 705 165 602 Q95 610 48 470'),
 dagger:svg('M540 -80 L540 300 C470 305 462 372 508 392 C492 450 492 520 512 575 L402 600 Q392 648 466 650 C460 840 500 1010 640 1175 C628 1000 616 830 614 650 Q688 648 678 600 L568 575 C588 520 588 450 572 392 C618 372 610 305 540 300'),
 inf:fn(u=>{const a=u*TAU-Math.PI/2;return[540+330*Math.cos(a)*1,720+300*Math.sin(a)*Math.cos(a)]}),
 graves:svg('M-80 1040 L110 1040 L110 860 Q110 790 185 740 Q260 790 260 860 L260 1040 L400 1040 L400 720 Q400 610 540 520 Q680 610 680 720 L680 1040 L820 1040 L820 860 Q820 790 895 740 Q970 790 970 860 L970 1040 L1160 1040'),
 flat:svg('M-80 1040 L1160 1040'),
};
const FXI=(()=>{const d=SH.fox.map(p=>Math.hypot(p[0]-225,p[1]-770)),lo=(a,b)=>{let k=a;for(let i=a;i<b;i++)if(d[i]<d[k])k=i;return k};const a=lo(0,120);return[a,lo(a+90,N)]})();
const hem=o=>fn(u=>{const a=Math.PI/2+u*TAU,s=Math.sin(a);return[o[0]+o[2]*(1-.22*s)*Math.cos(a),o[1]+o[3]*s]});
const mix=(A,B,u,amp=0,t=0)=>A.map((p,i)=>{const b=B[i],w=amp*Math.sin(Math.PI*u),k=i/N;return[lerp(p[0],b[0],u)+w*n1(k*5+t*.9+3),lerp(p[1],b[1],u)+w*n1(k*5+t*.9+40)]});
// spun-metal thread
function thread(c,P,o={}){
 const w=o.w??9,a=Math.floor((o.a??0)*(P.length-1)),b=Math.ceil((o.b??1)*(P.length-1)),al=o.al??1,t=o.t||0;if(b-a<2||al<=0)return;
 const path=()=>{c.beginPath();c.moveTo(P[a][0],P[a][1]);for(let i=a+1;i<=b;i++)c.lineTo(P[i][0],P[i][1])};
 c.save();c.globalAlpha*=al;c.lineCap='round';c.lineJoin='round';
 c.save();c.translate(7,16);c.filter='blur(9px)';path();c.strokeStyle='rgba(0,0,0,.75)';c.lineWidth=w*1.5;c.stroke();c.restore();
 path();c.strokeStyle='#4a2c08';c.lineWidth=w;c.stroke();path();c.strokeStyle='#a8741f';c.lineWidth=w*.72;c.stroke();
 // twist
 c.lineWidth=w*.30;let acc=0;const g=t*.22;
 for(let i=a+1;i<=b;i++){const p=P[i-1],q=P[i];let dx=q[0]-p[0],dy=q[1]-p[1];const L=Math.hypot(dx,dy);if(L<.01)continue;dx/=L;dy/=L;
  while(acc<L){const x=p[0]+dx*acc,y=p[1]+dy*acc,k=(i-1+acc/L)/N;const lit=.5+.5*(-dy*.5+dx*.6);const gl=Math.pow(Math.max(0,Math.cos((k*3-g)*TAU)),14)+(o.hot||0);
   const v=cl(.28+.5*lit+gl);c.strokeStyle=`rgb(${lerp(168,255,v)|0},${lerp(112,238,v*v)|0},${lerp(34,186,v*v*v)|0})`;
   c.beginPath();c.moveTo(x-dx*w*.42-dy*w*.36,y-dy*w*.42+dx*w*.36);c.lineTo(x+dx*w*.42+dy*w*.36,y+dy*w*.42-dx*w*.36);c.stroke();acc+=w*.62}
  acc-=L}
 c.restore();
}
function poly(c,P,a=0,b=N-1){c.beginPath();c.moveTo(P[a][0],P[a][1]);for(let i=a+1;i<=b;i++)c.lineTo(P[i][0],P[i][1])}
// ---------- text: words are written in right-to-left as they are sung
function row(c,t,ws,y,size,out,o={}){
 const op=1-ss(out-.26,out,t);if(op<=0||t<ws[0][1]-.1)return;c.save();c.direction='rtl';c.textBaseline='alphabetic';
 let sz=size;const meas=()=>{c.font=`${sz}px Am`;return ws.map(w=>c.measureText(w[0]).width)};let m=meas();const gap=()=>sz*.26;const tot=()=>m.reduce((a,b)=>a+b,0)+gap()*(ws.length-1);
 const mw=o.max??900;if(tot()>mw){sz*=mw/tot();m=meas()}
 let x=(o.x??540)+tot()/2;
 ws.forEach((w,i)=>{const wd=m[i],x0=x-wd;x-=wd+gap();const u=(t-w[1]+.08)/(w[3]??.55);if(u<=0)return;const e=cl(u);
  const pad=sz*.35;T2.setTransform(1,0,0,1,0,0);T2.globalCompositeOperation='source-over';T2.clearRect(x0-pad-2,y-sz*1.5,wd+pad*2+4,sz*2.5);T2.direction='rtl';T2.textAlign='right';T2.font=`${sz}px Am`;
  if(w[2]){const g=T2.createLinearGradient(x0,y-sz*.9,x0+wd,y+sz*.35);[[0,'#8a5a16'],[.25,'#f0c869'],[.45,'#fff3cf'],[.6,'#e0ab48'],[1,'#8f5f1a']].forEach(q=>g.addColorStop(...q));T2.fillStyle=g}else T2.fillStyle=IV;
  T2.fillText(w[0],x0+wd,y);
  if(e<1){const f=sz*.5,ex=lerp(x0+wd+pad,x0-pad-f,e);const g=T2.createLinearGradient(ex,0,ex+f,0);g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,'#000');T2.globalCompositeOperation='destination-in';T2.fillStyle=g;T2.fillRect(x0-pad-2,y-sz*1.5,wd+pad*2+4,sz*2.5);T2.globalCompositeOperation='source-over'}
  const sx=Math.max(0,x0-pad),sw=Math.min(W,x0+wd+pad)-sx,sy=y-sz*1.45,shh=sz*2.35;
  c.save();c.globalAlpha=op;c.shadowColor='rgba(0,0,0,.9)';c.shadowBlur=26;c.shadowOffsetY=6;c.drawImage(TC,sx,sy,sw,shh,sx,sy+(o.dy||0),sw,shh);c.restore()});
 c.restore();return sz}
// ---------- tree
const TREE=(()=>{const seg=[],leaf=[],tips=[];let id=0;
 const go=(x,y,a,L,d,t0)=>{const k=id++;const bend=(R(k*3)-.5)*.5;const x1=x+Math.cos(a)*L,y1=y+Math.sin(a)*L,mx=(x+x1)/2+Math.cos(a+1.57)*L*bend,my=(y+y1)/2+Math.sin(a+1.57)*L*bend;const du=.55-.04*d;
  seg.push({x,y,mx,my,x1,y1,d,t0,du});if(d>=3)for(let j=0;j<2;j++)leaf.push({x:lerp(x,x1,.4+.5*j),y:lerp(y,y1,.4+.5*j),a:a+(j?1:-1)*(.7+R(k+j)*.5),s:15+R(k*5+j)*15,t0:t0+du*.7,k:k*2+j});
  if(d>=6){tips.push([x1,y1,t0+du]);return}const n=d<1?3:2;for(let i=0;i<n;i++){const sp=n===3?(i-1)*.62:(i?1:-1)*(.30+R(k*7+i)*.24);let na=a+sp;na=lerp(na,-Math.PI/2,.04);go(x1,y1,na,L*(.73+R(k*11+i)*.14),d+1,t0+du*.62)}};
 go(540,865,-Math.PI/2,120,0,.75);return{seg,leaf,tips}})();
const FR=[[540,640,34],[330,560,26],[745,545,27],[425,420,24],[655,400,25],[230,690,22],[850,680,23],[540,300,21],[385,730,20],[700,725,21]];
function tree(c,t,tg,tail){
 const bit=ss(4.7,6.2,t);c.save();c.lineCap='round';
 for(const s of TREE.seg){const u=cl((tg-s.t0)/s.du);if(u<=0)continue;const sw=Math.sin(t*1.1+s.y*.01)*s.d*.9;
  const w=[13,9,6.4,4.6,3.4,2.4,1.7][s.d];const ax=lerp(s.x,s.mx,u),ay=lerp(s.y,s.my,u),bx=lerp(ax,lerp(s.mx,s.x1,u),u),by=lerp(ay,lerp(s.my,s.y1,u),u);
  for(const[lw,col] of [[w*1.25,'#3b2207'],[w*.8,`rgb(${lerp(190,96,bit)|0},${lerp(134,84,bit)|0},${lerp(46,48,bit)|0})`],[w*.28,`rgba(255,232,170,${.8-.6*bit})`]]){c.strokeStyle=col;c.lineWidth=lw;c.beginPath();c.moveTo(s.x+sw,s.y);c.quadraticCurveTo(ax+sw,ay,bx+sw,by);c.stroke()}}
 for(const l of TREE.leaf){const g=eo((tg-l.t0)/.6);if(g<=0)continue;const f=tail?0:Math.max(0,t-(4.35+R(l.k+77)*1.5));const x=l.x+Math.sin(t*1.1+l.y*.01)*4+f*f*(R(l.k)-.5)*160+Math.sin(f*5+l.k)*22*Math.min(1,f),y=l.y+f*f*170;if(y>1500)continue;
  c.save();c.translate(x,y);c.rotate(l.a+f*(R(l.k+5)-.5)*7);c.scale(g,g*(f>0?Math.cos(f*4+l.k):1));const L=l.s*1.5;const v=R(l.k+9);c.fillStyle=`rgb(${lerp(150+v*80,70,bit)|0},${lerp(104+v*66,66,bit)|0},${lerp(30+v*30,38,bit)|0})`;c.beginPath();c.moveTo(0,0);c.quadraticCurveTo(L*.5,-L*.34,L,0);c.quadraticCurveTo(L*.5,L*.34,0,0);c.fill();c.strokeStyle='rgba(255,235,180,.35)';c.lineWidth=1;c.beginPath();c.moveTo(0,0);c.lineTo(L,0);c.stroke();c.restore()}
 c.restore();if(tail)return;
 const im=glDraw(2,720,720,{spin:.3});FR.forEach((f,i)=>{const u=(t-(2.7+i*.075))/.6;if(u<=0)return;const s=f[2]*(eo(u)+.12*Math.sin(cl(u)*Math.PI))*(1+.05*beat(t))*1.35;const x=f[0]+Math.sin(t*1.1+f[1]*.01)*4;c.save();c.shadowColor='rgba(255,190,80,.55)';c.shadowBlur=24;c.drawImage(im[0],im[1]+30,im[2]+30,660,660,x-s,f[1]-s,s*2,s*2);c.restore()});
}
// ---------- flame
function flame(c,x,y,s,t,k,al){if(al<=0)return;c.save();c.translate(x,y);c.globalCompositeOperation='lighter';const g=c.createRadialGradient(0,-s*.4,0,0,-s*.4,s*4.2);g.addColorStop(0,`rgba(255,160,60,${.42*al})`);g.addColorStop(.35,`rgba(190,70,20,${.15*al})`);g.addColorStop(1,'rgba(0,0,0,0)');c.fillStyle=g;c.fillRect(-s*5,-s*5,s*10,s*10);
 const L=[[1,'rgba(255,110,20,.55)',14],[.74,'rgba(255,180,70,.8)',7],[.46,'rgba(255,244,214,1)',4]];for(const[q,col,bl] of L){const w=s*.42*q,h=s*1.75*q*(1+.07*n1(t*7+k*9)),sw=n1(t*3+k*20)*s*.22;c.filter=`blur(${bl}px)`;c.globalAlpha=al;c.fillStyle=col;c.beginPath();c.moveTo(sw,-h);c.bezierCurveTo(w*.35+sw*.5,-h*.62,w*1.25,-h*.18,0,s*.22*q);c.bezierCurveTo(-w*1.25,-h*.18,-w*.35+sw*.5,-h*.62,sw,-h);c.fill()}c.restore()}
// ---------- hair locks
function hair(c,t,al,dr){if(al<=0)return;c.save();c.globalAlpha=al;c.lineCap='round';for(const ps of[0,1])for(const sd of[-1,1])for(let i=ps?0:3;i<330;i+=ps?1:5){const u=i/329,j=R(i*3+(sd+1)*500);const lk=Math.floor(u*6),lu=u*6-lk;const px=540+sd*(4+u*420+j*10),cx=540+sd*(255+u*330),sway=Math.sin(t*.9+lk*.9+sd)*16;
  const conv=(lu-.5)*62,L=cl(dr*1.25-u*.25);if(L<=0)continue;const y3=2060;const pts=[];const n=34;for(let q=0;q<=n*L;q++){const v=q/n;const tw=Math.sin(v*7.5+lk*1.4+t*.35)*46*v;pts.push([lerp(px,cx,Math.sin(Math.min(1,v*1.5)*1.57))+sd*0+tw*(.5+.5*v)+conv*(1.15-.55*Math.sin(v*6.5+lk*1.7))+sway*v*v,lerp(-60,y3,v)])}
  if(pts.length<2)continue;const hi=Math.pow(R(i*7+9),3);c.strokeStyle=`rgb(${15+hi*96|0},${8+hi*54|0},${6+hi*24|0})`;c.lineWidth=3+j*5;if(!ps){c.strokeStyle='#160b07';c.lineWidth=34;}c.beginPath();pts.forEach((p,q)=>q?c.lineTo(...p):c.moveTo(...p));c.stroke();
  if(ps&&i%3===0){const a=Math.floor(pts.length*(.18+.36*(lk%2)+.05*j)),b=Math.floor(pts.length*(.40+.36*(lk%2)+.06*j));if(b-a>2){c.strokeStyle=`rgba(236,176,92,${.20+.3*hi})`;c.lineWidth=1.6;c.beginPath();for(let q=a;q<b;q++)q>a?c.lineTo(...pts[q]):c.moveTo(...pts[q]);c.stroke()}}}
 c.restore()}
// ---------- colour of the silk through the story
const PAL=[[0,[.20,.13,.035],[.60,.42,.16],.9],[4.6,[.17,.13,.04],[.5,.4,.16],.85],[6.4,[.06,.10,.035],[.28,.33,.14],.85],[8.9,[.16,.07,.025],[.52,.26,.10],.85],[12.6,[.20,.09,.03],[.65,.36,.14],1],[13.4,[.22,.012,.022],[.62,.10,.09],.95],[17,[.26,.01,.02],[.72,.10,.09],1.05],[18.2,[.13,.008,.015],[.42,.09,.07],.8],[22.6,[.09,.012,.016],[.32,.10,.08],.75],[26.6,[.12,.04,.025],[.4,.18,.1],.7],[31.2,[.03,.012,.012],[.12,.05,.04],.6],[38,[.05,.045,.05],[.2,.18,.17],.7],[42.8,[.05,.055,.065],[.22,.23,.25],.8],[47,[.07,.075,.09],[.30,.31,.35],1],[50.2,[.06,.05,.05],[.26,.22,.18],.9],[51.13,[.20,.13,.035],[.60,.42,.16],.9]];
function pal(t){let i=0;while(i<PAL.length-2&&t>PAL[i+1][0])i++;const a=PAL[i],b=PAL[i+1],u=cl((t-a[0])/(b[0]-a[0]));const m=k=>a[k].map((v,j)=>lerp(v,b[k][j],u));return{a:m(1),b:m(2),lift:lerp(a[3],b[3],u)}}
// veil opening [cx,cy,rx,ry] or null
function veil(t){const far=[540,800,1500,2300],A=[540,800,390,590];const L=(a,b,u)=>a.map((v,i)=>lerp(v,b[i],u));
 if(t<17.45||t>43.3||(t>23&&t<28.9)||(t>32&&t<37.3))return null;
 if(t<23){if(t<19)return L(far,A,eo((t-17.45)/1.55));const d=[540,800,372,565];const q=L(A,d,(t-19)/3.4);return t<22.3?q:L(q,far,ei((t-22.3)/.7))}
 if(t<32){return t<30.2?L(far,[540,800,400,600],eo((t-28.9)/1.3)):L([540,800,400,600],[540,840,.6,.9],io((t-30.2)/.95))}
 const B=[540,800,380,575];return t<38.7?L(far,B,eo((t-37.3)/1.4)):t<42.5?L(B,[540,800,360,550],(t-38.7)/3.8):L([540,800,360,550],far,ei((t-42.5)/.8))}
const NOI=(()=>{const n=mk(512,512),g=n.getContext('2d'),d=g.createImageData(512,512);let s=1234567;for(let i=0;i<d.data.length;i+=4){s=(s*1103515245+12345)&0x7fffffff;const v=(s>>12)&255;d.data[i]=d.data[i+1]=d.data[i+2]=v;d.data[i+3]=26}g.putImageData(d,0,0);return n})();
const eye=(c,x,y,sd,o,t)=>{c.save();c.translate(x,y);c.rotate(sd*.34);c.scale(1.55,1.55*Math.max(.02,o));const g=c.createRadialGradient(0,0,2,0,0,46);g.addColorStop(0,'#fff0b8');g.addColorStop(.5,'#e8931f');g.addColorStop(1,'#6b1d05');c.shadowColor='rgba(255,140,30,.9)';c.shadowBlur=36;c.fillStyle=g;c.beginPath();c.moveTo(-50,0);c.quadraticCurveTo(0,-40,50,0);c.quadraticCurveTo(0,30,-50,0);c.fill();c.shadowBlur=0;c.fillStyle='#0a0302';c.beginPath();c.ellipse(Math.sin(t*1.4)*7,-3,6,19,0,0,TAU);c.fill();c.restore()};

const HITS=[[3.46,.6],[5.28,.5],[8.42,1.2],[11.1,1],[12.75,1],[13.3,.8],[17.0,1.6],[19.1,.4],[21.02,.4],[22.55,1.3],[25.7,.4],[27.94,.4],[29.92,.4],[32.56,.7],[34.72,1],[39.72,.4],[41.78,.4],[44.08,.7],[46.18,.8],[48.58,1.6]];
const hit=t=>{let v=0;for(const[a,k] of HITS)if(t>=a&&t<a+1.2)v+=k*Math.exp(-(t-a)*5.5)*ss(0,.035,t-a);return v};
const GLW=mk(216,384),GX=GLW.getContext('2d');
const WI=(()=>{const d=SH.falcon.map(p=>Math.hypot(p[0]-48,p[1]-470));let k=0;for(let i=0;i<150;i++)if(d[i]<d[k])k=i;return k})();
function wings(c,P,a){if(a<=0)return;c.save();c.globalAlpha=a;poly(c,P,WI);const g=c.createLinearGradient(0,430,0,1100);g.addColorStop(0,'rgba(255,214,120,.95)');g.addColorStop(.35,'rgba(176,112,34,.92)');g.addColorStop(1,'rgba(52,22,6,.95)');c.fillStyle=g;c.fill();c.clip();c.lineCap='round';
 const m=P[Math.floor(WI+(N-WI)*.02)];for(const sd of[-1,1])for(let r=0;r<3;r++)for(let i=0;i<9;i++){const u=i/8,x0=540+sd*(60+u*(380-r*40)),y0=640-u*120+r*42-Math.sin(u*3)*30;c.strokeStyle=r%2?'rgba(60,26,6,.75)':'rgba(255,232,170,.55)';c.lineWidth=5-r;c.beginPath();c.moveTo(x0,y0);c.quadraticCurveTo(x0+sd*28,y0+60,x0+sd*18*u,y0+130-r*10);c.stroke()}
 for(let r=0;r<6;r++)for(let i=-2;i<=2;i++){c.strokeStyle='rgba(60,26,6,.6)';c.lineWidth=4;c.beginPath();c.arc(540+i*42+(r%2)*21,640+r*46,20,.2,Math.PI-.2);c.stroke()}
 c.fillStyle='#160702';c.beginPath();c.arc(574,517,9,0,TAU);c.fill();c.restore()}
function render(t){
 const c=X;c.setTransform(1,0,0,1,0,0);c.globalAlpha=1;c.filter='none';c.fillStyle='#050304';c.fillRect(0,0,W,H);
 const hv=hit(t),zc=1.025+.010*beat(t)+.055*hv;c.save();c.translate(540+Math.sin(t*83)*11*hv,860+Math.sin(t*97+1)*13*hv);c.rotate(Math.sin(t*61)*.006*hv);c.scale(zc,zc);c.translate(-540,-860);
 const p=pal(t),bt=beat(t);
 // silk
 {const im=glDraw(0,540,960,{t:t>50.2?t-END:t,a:p.a,b:p.b,lift:p.lift*(1+.16*bt+.5*hit(t))});BX.drawImage(...im,0,0,W,H)}
 const rip=t>17.02&&t<18.6?eo((t-17.02)/1.2):t>=18.6?1:0;
 if(rip>0&&rip<1){ // the dagger tears the cloth open
  for(const sd of[-1,1]){c.save();c.translate(sd*rip*640,0);c.beginPath();const ys=48;c.moveTo(sd<0?-900:1980,-10);for(let i=0;i<=ys;i++){const y=i/ys*1940-10;c.lineTo(560+n1(i*.7)*34+sd*0+sd*rip*0,y)}c.lineTo(sd<0?-900:1980,1930);c.closePath();c.clip();c.drawImage(BG,0,0);c.restore();
   c.save();c.translate(sd*rip*640,0);c.strokeStyle='rgba(255,150,110,.55)';c.lineWidth=3;c.beginPath();for(let i=0;i<=ys;i++){const y=i/ys*1940-10;c.lineTo(560+n1(i*.7)*34,y)}c.stroke();c.restore()}
 }
 if(rip>=1||rip<=0){c.globalAlpha=t>=18?ss(18.1,19.4,t):1;c.drawImage(BG,0,0);c.globalAlpha=1}
 const V=veil(t);
 // light held inside the veil
 if(V){const s=t>37?[205,205,215]:[230,120,70];const g=c.createRadialGradient(V[0],V[1]-40,0,V[0],V[1],700);g.addColorStop(0,`rgba(${s},${.30+.07*bt})`);g.addColorStop(1,`rgba(${s},0)`);c.fillStyle=g;c.fillRect(0,0,W,H)}
 // text legibility pool for the lower-third scenes
 if(t<17.4||(t>31.4&&t<35.6)||t>43){const a=t<17.4?1-ss(16.9,17.4,t):t<36?win(t,31.4,35.6):ss(43,43.6,t);const g=c.createLinearGradient(0,1130,0,1920);g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(.35,`rgba(0,0,0,${.62*a})`);g.addColorStop(1,`rgba(0,0,0,${.75*a})`);c.fillStyle=g;c.fillRect(0,1100,W,820)}

 // ===== 1-2 tree, false gold, bitter gourd
 if(t<5.75){const tg=t*1.75+1.0;const z=ei((t-4.45)/1.25);c.save();const s=(1+z*8)*(1+.9*(1-eo(t/1.15))),fx=540,fy=lerp(640,722,z);c.translate(fx,fy);c.scale(s,s);c.translate(-540,-640);c.globalAlpha=1-ss(5.35,5.7,t);
  thread(c,SH.trunk,{b:1,w:15,t});tree(c,t,tg);c.restore()}
 if(t>5.2&&t<9.6){const al=ss(5.2,5.65,t),drop=ei((t-8.72)/.42)*1500;const peel=t<5.7?0:cl((t-5.7)/1.75)*.98+(t>7.5?.05:0),crack=t<8.36?0:eo((t-8.36)/.5);const sw=Math.sin(t*1.3)*10;
  const hg=SH.hang.map(q=>[q[0]+sw*(q[1]/500),q[1]]);thread(c,hg,{w:11,al:al*(1-ss(8.75,8.95,t)),t});
  const im=glDraw(2,720,720,{t,peel:Math.min(1,peel),crack,spin:.3+(t-5.2)*.10});const s=(1+.012*bt)*(1+(1-al)*.0);c.save();c.globalAlpha=al;c.translate(540+sw,730+drop);c.rotate(sw*.004+drop*.0006);c.scale(s,s);
  c.save();c.filter='blur(30px)';c.fillStyle='rgba(0,0,0,.7)';c.beginPath();c.ellipse(26,50,300,300,0,0,TAU);c.fill();c.restore();
  c.strokeStyle='#3d3a16';c.lineCap='round';c.lineWidth=26;c.beginPath();c.moveTo(0,-296);c.quadraticCurveTo(-6,-318,0,-342);c.stroke();c.strokeStyle='#77692c';c.lineWidth=8;c.beginPath();c.moveTo(-6,-296);c.quadraticCurveTo(-12,-318,-6,-340);c.stroke();
  c.drawImage(...im,-330,-330,660,660);
  if(crack>0){c.fillStyle='#12020a';for(let i=0;i<5;i++){const x=[-26,14,44,-58,2][i],L=ss(8.45+i*.07,9.7,t)*[240,330,160,120,280][i],w=[9,13,7,6,8][i],y0=[150,120,60,20,190][i];if(L<4)continue;c.beginPath();c.moveTo(x-w*.5,y0);c.lineTo(x-w*.45,y0+L);c.arc(x,y0+L,w*.95,Math.PI,0,true);c.lineTo(x+w*.5,y0);c.fill();c.fillStyle='rgba(255,190,150,.35)';c.fillRect(x-w*.3,y0+L-w*.2,w*.25,w*.5);c.fillStyle='#12020a'}}
  c.restore();
  // gilding flakes
  for(let i=0;i<90;i++){const t0=5.8+R(i)*1.7,f=t-t0;if(f<0||f>2.2)continue;const a=R(i+200)*TAU,r=300*Math.sqrt(R(i+300));const x=540+Math.cos(a)*r+n1(f*1.5+i)*70,y=720+Math.sin(a)*r+f*f*230+f*40;const s2=5+R(i+400)*13;c.save();c.translate(x,y);c.rotate(i+f*3);c.scale(1,Math.cos(f*6+i));c.globalAlpha=1-ss(1.5,2.2,f);c.fillStyle=R(i+500)>.5?'#f3cf7a':'#b57d25';c.beginPath();c.moveTo(-s2,-s2*.4);c.lineTo(s2*.3,-s2*.7);c.lineTo(s2,s2*.2);c.lineTo(-s2*.2,s2*.6);c.fill();c.restore()}
 }
 // ===== 3-4 fox -> falcon -> dagger
 if(t>9.0&&t<18){let P,hot=0;
  if(t<12.2){const br=1+.008*Math.sin(t*2);P=SH.fox.map(q=>[540+(q[0]-540)*br,700+(q[1]-700)*br]);const b=io((t-9.05)/1.95);
   if(t>10.7){const a=ss(10.7,11.1,t);c.save();c.globalAlpha=a;poly(c,P,FXI[0],FXI[1]);const g=c.createLinearGradient(0,350,0,1050);g.addColorStop(0,'rgba(120,42,10,.85)');g.addColorStop(1,'rgba(20,6,3,.9)');c.fillStyle=g;c.fill();c.restore()}
   thread(c,P,{b,w:11,t});
   const o=t<11.05?0:eo((t-11.05)/.3)*(1-ss(12.08,12.2,t))*(Math.abs(t-11.75)<.09?.08:1);if(o>.03){eye(c,392,672,1,o,t);eye(c,688,672,-1,o,t)}
   if(t>10.9){c.globalAlpha=ss(10.9,11.2,t);c.fillStyle='#120503';c.beginPath();c.ellipse(540,1008,34,22,0,0,TAU);c.fill();c.fillStyle='rgba(255,220,170,.5)';c.beginPath();c.ellipse(530,1001,9,4,-.3,0,TAU);c.fill();c.globalAlpha=1}
  }else if(t<13.45){const u=io((t-12.2)/.55);P=mix(SH.fox,SH.falcon,u,45,t);const fl=Math.sin((t-12.75)*8)*.20*ss(12.7,12.85,t);P=P.map(q=>[q[0],q[1]+Math.abs(q[0]-540)*fl-ss(12.7,13.1,t)*20]);const a=ss(12.6,12.75,t);wings(c,P,a);thread(c,P,{w:11,t,hot:.5*Math.sin(u*Math.PI)+.25*a})}
  else{const u=io((t-13.45)/.65);const fl=Math.sin((t-12.75)*8)*.20*(1-u);const F=SH.falcon.map(q=>[q[0],q[1]+Math.abs(q[0]-540)*fl-20]);const pl=t<16.8?-ss(16.0,16.8,t)*150:-150+ei((t-16.8)/.24)*2600;
   const an=t<16.5?Math.sin((t-14.2)*1.9)*.09*ss(14,14.6,t)*(1-ss(16,16.5,t)):0;P=mix(F,SH.dagger,u,50,t).map(q=>{const y=q[1]+200;return[540+(q[0]-540)*Math.cos(an)-y*Math.sin(an),-200+y*Math.cos(an)+(q[0]-540)*Math.sin(an)+pl]});
   const ff=1-ss(13.4,13.7,t);if(ff>0){wings(c,P,ff*(1-u))}
   const a=ss(14.0,14.4,t);if(a>0){const k0=Math.round(N*.115);c.save();c.globalAlpha=a;poly(c,P,k0);const g=c.createLinearGradient(440,900,650,860);const gs=.12*Math.sin(t*2.2);g.addColorStop(0,'#eef2f6');g.addColorStop(.16,'#6d747f');g.addColorStop(.42+gs,'#cfd6de');g.addColorStop(.5+gs,'#ffffff');g.addColorStop(.6+gs,'#3a3f48');g.addColorStop(1,'#7d8590');c.fillStyle=g;c.fill();
     poly(c,P,k0);c.clip();c.translate(0,pl);c.fillStyle='#2a0b08';c.fillRect(380,250,320,398);const gg=c.createLinearGradient(470,0,610,0);gg.addColorStop(0,'#2b0a07');gg.addColorStop(.4,'#8c2b1d');gg.addColorStop(1,'#1c0605');c.fillStyle=gg;c.fillRect(380,250,320,340);c.strokeStyle='rgba(230,180,90,.7)';c.lineWidth=4;for(let i=0;i<7;i++){c.beginPath();c.moveTo(470,420+i*24);c.lineTo(612,404+i*24);c.stroke()}c.restore()}
   thread(c,P,{w:10,t,hot:.3*Math.sin(u*Math.PI)});
   if(t>16.8&&t<17.5){c.save();c.globalCompositeOperation='lighter';const f=Math.exp(-Math.max(0,t-17.02)*8)*ss(16.98,17.02,t);c.fillStyle=`rgba(255,190,150,${.38*f})`;c.fillRect(0,0,W,H);c.restore()}}
 }
 // ===== 6 the string that carries the weight
 if(t>22.3&&t<27){const al=ss(22.5,23,t)*(1-ss(26.3,26.9,t));const y0=1010;const land=t<22.6?0:eo((t-22.6)/.6),sag=250*land*(1+.05*Math.sin((t-22.6)*9)*Math.exp(-(t-22.6)*1.6))+E('bass',t)*8+ss(24,26,t)*60;
  const P=fn(u=>{const x=-80+u*1240,d=Math.abs(x-540);return[x,y0+sag*(1-ss(150,640,d))]});thread(c,P,{w:10,al,t});
  const sy=y0+sag-62,dy=(1-eo((t-22.42)/.45))*-900;c.save();c.globalAlpha=1;row(c,t,[['عالو',22.42,0,.12],['عليّا',22.5,1,.12]],sy,300,26.6,{max:640,dy});c.restore();
  row(c,t,[['والولي',24.2],['ما',25.38,0,.3],['يدري',25.7,1]],1560,150,26.6)}
 // ===== 7 locks
 hair(c,t,ss(26.4,27.1,t)*(1-ss(31.0,31.3,t)),io((t-26.4)/2.2));
 // ===== veil lines (sung inside the opening; the veil closes over them)
 row(c,t,[['غطّيت',17.92],['شعري',19.10,1]],700,190,22.6,{max:600});row(c,t,[['والوجه',19.9],['والهبري',21.02,1]],920,190,22.6,{max:600});
 row(c,t,[['غطّيت',26.48],['شعري',27.94,1]],700,190,31.6,{max:540});row(c,t,[['والوجه',28.72],['وزلوفي',29.92,1]],920,190,31.6,{max:540});
 row(c,t,[['غطّيت',38.32],['شعري',39.72,1]],700,190,42.9,{max:590});row(c,t,[['والوجه',40.58],['والندّى',41.78,1]],920,190,42.9,{max:590});
 if(V){const wa=t>37,im=glDraw(1,720,1280,{t,a:wa?[.075,.072,.085]:[.085,.05,.055],b:wa?[.46,.45,.48]:[.44,.30,.27],lift:(1+.08*bt)*(t>30.9?1-ss(31.0,31.6,t)*(t<33?1:0):1),opn:V,dew:t>37?ss(39.6,41.9,t):0});c.drawImage(...im,0,0,W,H);
  if(V[2]>30&&V[2]<1400)thread(c,hem(V),{w:11,t,al:t<33?1-ss(30.9,31.1,t):1})}
 // ===== 8 two souls on one thread
 if(t>31.2&&t<38.6){const dk=ss(31.2,31.7,t)*(1-ss(37.2,38.2,t));c.fillStyle=`rgba(4,2,3,${.72*dk})`;c.fillRect(0,0,W,H);
  const go=ss(31.3,32.2,t),u=io((t-32.35)/1.9),an=Math.PI*u;const pos=k=>{const a=an+(k?Math.PI:0);const q=a;return[540+330*Math.cos(q),720+300*Math.sin(q)*Math.cos(q)]};
  const off=1-ss(34.75,35.25,t);const sm=io((t-35.3)/1.5);const S=fn(v=>{const y=720-v*860;return[pos(1)[0]+(540-pos(1)[0])*ss(0,1,v)*.6+n1(v*3-t*.7)*150*v+Math.sin(v*9-t*2)*34*v,y]});
  const I=SH.inf;let P=sm>0?mix(I,S,sm,60,t):I;thread(c,P,{b:sm>0?1:io((t-31.3)/1.2),w:lerp(9,6,sm),t,al:1-ss(36.7,37.6,t)});
  const[a,b]=[pos(0),pos(1)];const al1=go*(1-ss(37,37.9,t));flame(c,a[0],a[1]+10,104*(1+.08*bt),t,1,al1);flame(c,b[0],b[1]+10,104*(1+.08*bt)*(.4+.6*off),t,2,go*off);
  if(off<1){const f=t-34.9;c.save();c.globalCompositeOperation='lighter';for(let i=0;i<26;i++){const g=f-R(i)*.7;if(g<0||g>2.4)continue;c.fillStyle=`rgba(255,${120+R(i)*80|0},50,${(1-g/2.4)*.9})`;c.beginPath();c.arc(b[0]+n1(g*1.3+i)*90*g,b[1]-g*(110+R(i+9)*150),1.5+R(i+4)*2.6,0,TAU);c.fill()}c.restore()}
  row(c,t,[['يا',31.06],['مين',31.62],['يبدّل',32.56,1]],1325,186,35.9);row(c,t,[['روح',33.3],['أخوي',33.86],['بروحي',34.66,1]],1545,186,35.9)}
 // ===== 10 graves, flat line, snap
 if(t>42.6){const SN=48.58;if(t<SN){const u=io((t-46.1)/.95);const P=mix(SH.graves,SH.flat,u,0,t);const a=ss(44.4,45.2,t)*(1-u);if(a>0){c.save();c.globalAlpha=a;poly(c,P);c.lineTo(1160,1240);c.lineTo(-80,1240);c.closePath();const g=c.createLinearGradient(0,520,0,1240);g.addColorStop(0,'rgba(24,25,30,.95)');g.addColorStop(.7,'rgba(6,6,8,.9)');g.addColorStop(1,'rgba(4,4,5,0)');c.fillStyle=g;c.fill();c.restore()}
   const vib=t>48.1?Math.sin(t*90)*3*ss(48.1,48.58,t):0;thread(c,P.map((q,i)=>[q[0],q[1]+vib*Math.sin(i/N*Math.PI*9)]),{b:io((t-42.8)/2.0),w:lerp(11,8,u),t})}
  else{const f=t-SN;for(const sd of[-1,1]){const P=fn(v=>{const r=Math.min(1,f*2.2),k=v;const curl=Math.pow(k,2)*r;const x=540+sd*(620-620*k*(1-.42*r))+sd*Math.sin(k*8+f*3)*26*curl;return[x,1040+f*f*190*Math.pow(k,1.2)+Math.sin(k*10-f*5)*60*curl]});thread(c,P,{w:8,t,al:1-ss(1.0,2.0,f)})}
   if(f<1.4){c.save();c.globalCompositeOperation='lighter';for(let i=0;i<46;i++){const a=R(i)*TAU,v=120+R(i+60)*520;const g=f/(.5+R(i+20)*.9);if(g>1)continue;c.fillStyle=`rgba(255,${190+R(i)*50|0},120,${1-g})`;c.beginPath();c.arc(540+Math.cos(a)*v*f,1040+Math.sin(a)*v*f*.7+f*f*300,2.6*(1-g)+.6,0,TAU);c.fill()}c.restore()}}
  flame(c,540,1022,62,t,5,ss(44.5,45.1,t)*(1-ss(46.1,46.35,t)));
  row(c,t,[['يا',42.68],['أهل',43.2],['الشوارب',44.08,1]],1325,182,48.5);row(c,t,[['بالقبر',45.06],['ممتدّة',46.18,1,.9]],1545,182,48.5);
  row(c,t,[['ثاري',49.0,0,.5],['الحنظل',49.25,1,.6],['ما',49.55,0,.4],['يحلى',49.7,0,.6]],840,150,50.95,{max:900})
  if(t>50.3){c.save();const s=1.9,q=eo((t-50.3)/.8);c.translate(540,640);c.scale(s,s);c.translate(-540,-640);thread(c,SH.trunk,{b:q,w:15,t:t-END});tree(c,t-END,ss(50.8,51.13,t)*1.0-.001,1);c.restore()}}
 // ===== lower-third lyrics, part one
 row(c,t,[['عاشرناهم',.05],['فكّرنا',1.72]],1325,182,4.45);row(c,t,[['العِشرة',2.7],['تثمر',3.46,1]],1545,182,4.45);
 row(c,t,[['ثاري',4.4],['الحنظل',5.28,1],['ما',6.0,0,.3],['يحلى',6.2]],1325,182,8.95);row(c,t,[['يضل',6.92],['طعمه',7.68],['مُر',8.42,1,.35]],1545,182,8.95);
 row(c,t,[['بالك',8.9],['تعاشر',10.06],['ثعلب',11.1,1]],1325,182,13.3);row(c,t,[['ما',11.76,0,.3],['دامك',12.02],['حُر',12.72,1,.22]],1545,182,13.3);
 row(c,t,[['الغدر',13.3,1],['عادة',14.76],['بطبعه',15.36]],1325,182,17.35);row(c,t,[['ويضل',16.08],['خوّان',16.9,1,.35]],1545,182,17.35);
 // drifting gold motes
 for(let i=0;i<46;i++){const z=.4+R(i+3)*1.3,x=((R(i)*1300+n1(t*.12+i)*160)%1200+1200)%1200-60,y=((R(i+50)*2100-t*26*z)%2000+2000)%2000-40,a=(.25+.75*Math.pow(.5+.5*Math.sin(t*(.8+R(i+9))+i*2),3))*(t>43?.35:.75);c.fillStyle=`rgba(255,214,140,${a*.7})`;c.beginPath();c.arc(x,y,1.1+z*1.3,0,TAU);c.fill()}
 c.restore();
 // bloom
 GX.globalCompositeOperation='source-over';GX.filter='blur(7px) contrast(1.5) brightness(.8)';GX.drawImage(document.getElementById('cv'),0,0,216,384);GX.filter='none';c.save();c.globalCompositeOperation='screen';c.globalAlpha=cl(.42+.35*hv);c.imageSmoothingQuality='high';c.drawImage(GLW,0,0,W,H);c.restore();
 // finish
 const vg=c.createRadialGradient(540,860,620,540,960,1250);vg.addColorStop(0,'rgba(0,0,0,0)');vg.addColorStop(1,'rgba(0,0,0,.72)');c.fillStyle=vg;c.fillRect(0,0,W,H);
 c.save();c.globalCompositeOperation='overlay';const fr=Math.floor(t*24);const ox=-Math.floor(R(fr)*400),oy=-Math.floor(R(fr+7)*400);for(let x=ox;x<W;x+=512)for(let y=oy;y<H;y+=512)c.drawImage(NOI,x,y);c.restore();
}
window.render=render;
