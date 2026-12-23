const W=1080,H=1920,TAU=Math.PI*2,BP=.7431,B0=.467;
const mk=()=>{const c=document.createElement('canvas');c.width=W;c.height=H;return c};
const CA=mk(),CB=mk(),TC=mk(),T2=TC.getContext('2d'),FC=mk(),F2=FC.getContext('2d',{willReadFrequently:true});
const cl=(v,a=0,b=1)=>Math.max(a,Math.min(b,v)),lerp=(a,b,u)=>a+(b-a)*u,ss=(a,b,x)=>{x=cl((x-a)/(b-a));return x*x*(3-2*x)};
const io=u=>{u=cl(u);return u<.5?4*u*u*u:1-Math.pow(-2*u+2,3)/2},eo=u=>1-Math.pow(1-cl(u),3),ei=u=>Math.pow(cl(u),3);
const R=i=>{const x=Math.sin(i*127.1+311.7)*43758.5453;return x-Math.floor(x)};
const n1=x=>{const i=Math.floor(x),f=x-i,u=f*f*(3-2*f);return lerp(R(i),R(i+1),u)*2-1};
const bt=t=>{const v=(t-B0)/BP;return v<0?0:Math.exp(-(v-Math.floor(v))*4)};
const S=(d,a=1)=>`rgba(${Math.round(cl(d)*255)},0,0,${a})`;
const path=(c,d,f,s,w)=>{const p=new Path2D(d);if(f){c.fillStyle=f;c.fill(p)}if(s){c.strokeStyle=s;c.lineWidth=w;c.lineCap='round';c.lineJoin='round';c.stroke(p)}};
const line=(c,pts,w,col)=>{c.strokeStyle=col;c.lineWidth=w;c.lineCap='round';c.lineJoin='round';c.beginPath();pts.forEach((p,i)=>i?c.lineTo(...p):c.moveTo(...p));c.stroke()};
// --- terrain
function sky(c,base,sx,sy,r,edge=.0){c.fillStyle=S(base);c.fillRect(0,0,W,H);const g=c.createRadialGradient(sx,sy,r*.97,sx,sy,r*3.4);g.addColorStop(0,S(base*.35));g.addColorStop(1,S(base,0));c.fillStyle=g;c.fillRect(0,0,W,H);
 c.fillStyle=S(0);c.beginPath();c.arc(sx,sy,r,0,TAU);c.fill();c.strokeStyle=S(base*1.6,.5);c.lineWidth=7;c.beginPath();c.arc(sx,sy,r+5,0,TAU);c.stroke();
 for(let i=0;i<26;i++){const y=R(i)*1000,x=R(i+40)*W,l=140+R(i+70)*420;c.strokeStyle=S(base*1.9,.28);c.lineWidth=2+R(i+9)*9;c.beginPath();c.moveTo(x-l/2,y);c.quadraticCurveTo(x,y+n1(i)*26,x+l/2,y+n1(i+5)*14);c.stroke()}}
const dy=(x,y,a,s)=>y+a*(.6*n1(x/420+s)+.3*n1(x/170+s*3)+.05*n1(x/50+s*7));
function dune(c,y,a,s,d,rip=1){c.beginPath();c.moveTo(-10,H+10);for(let x=-10;x<=W+10;x+=10)c.lineTo(x,dy(x,y,a,s));c.lineTo(W+10,H+10);c.closePath();const g=c.createLinearGradient(0,y-a,0,y+260);g.addColorStop(0,S(d*.78));g.addColorStop(1,S(d));c.fillStyle=g;c.fill();
 if(rip){c.save();c.clip();for(let k=1;k<9;k++){c.strokeStyle=S(d*.62,.42);c.lineWidth=3+k*.5;c.beginPath();for(let x=-10;x<=W+10;x+=14){const yy=dy(x,y,a,s)+k*k*3.2+k*15+n1(x/90+k*3+s)*9;x<0?c.moveTo(x,yy):c.lineTo(x,yy)}c.stroke()}c.restore()}}
// lyrics drawn by a fingertip: cleared channel with a pushed-up rim
function row(c,t,ws,y,size,o={}){if(t<ws[0][1]-.1)return;let sz=size;const f=()=>{T2.font=`${sz}px Am`;return ws.map(w=>T2.measureText(w[0]).width)};T2.setTransform(1,0,0,1,0,0);let m=f();const gp=()=>sz*.2,tot=()=>m.reduce((a,b)=>a+b,0)+gp()*(ws.length-1);const mw=o.max??930;if(tot()>mw){sz*=mw/tot();m=f()}
 let x=(o.x??540)+tot()/2;ws.forEach((w,i)=>{const wd=m[i],x0=x-wd;x-=wd+gp();const u=(t-w[1]+.08)/(w[3]??.5);if(u<=0)return;const pad=sz*.35,sx=x0-pad,sw=wd+pad*2,sy=y-sz*1.15,shh=sz*2;
  T2.globalCompositeOperation='source-over';T2.clearRect(sx-2,sy-2,sw+4,shh+4);T2.direction='rtl';T2.textAlign='right';T2.textBaseline='alphabetic';T2.font=`${sz}px Am`;T2.lineJoin='round';
  T2.filter='blur(5px)';T2.strokeStyle=S(1);T2.lineWidth=26;T2.strokeText(w[0],x0+wd,y);T2.filter='none';T2.strokeStyle=T2.fillStyle=w[2]?'rgb(0,235,0)':'rgb(0,70,0)';T2.lineWidth=w[2]?5:3;T2.strokeText(w[0],x0+wd,y);T2.fillText(w[0],x0+wd,y);
  if(u<1){const fe=sz*.25,ex=lerp(x0+wd+pad,sx-fe,cl(u));const g=T2.createLinearGradient(ex,0,ex+fe,0);g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,'#000');T2.globalCompositeOperation='destination-in';T2.fillStyle=g;T2.fillRect(sx-2,sy-2,sw+4,shh+4);
   for(let k=0;k<26;k++){const a=R(k+i*40)*TAU,q=R(k*3+Math.floor(t*30))*sz*.45;c.fillStyle=S(1);c.fillRect(ex+Math.cos(a)*q,y-sz*.3+Math.sin(a)*q,5,5)}}
  c.drawImage(TC,Math.max(0,sx),sy,Math.min(W,sx+sw)-Math.max(0,sx),shh,Math.max(0,sx),sy,Math.min(W,sx+sw)-Math.max(0,sx),shh)})}
const Y1=1395,Y2=1645,Z=205;
const two=(c,t,a,b)=>{row(c,t,a,Y1,Z);row(c,t,b,Y2,Z)};
// ================= 1 palm
function palm(c,t){
 sky(c,.17,560,560,285);dune(c,1060,60,1,.30,0);dune(c,1130,70,4,.55);
 const g=eo(t/1.5),bx=470,by=1190,sw=Math.sin(t*1.1)*12,N=26,pt=[];for(let i=0;i<=N*g;i++){const u=i/N;pt.push([bx+Math.sin(u*1.5)*105*u+sw*u*u,by-u*700])}
 for(let i=1;i<pt.length;i++){const w=54-25*i/N;line(c,[pt[i-1],pt[i]],w,S(1));c.strokeStyle=S(.42);c.lineWidth=4;c.beginPath();c.moveTo(pt[i][0]-w*.45,pt[i][1]+5);c.quadraticCurveTo(pt[i][0],pt[i][1]+15,pt[i][0]+w*.45,pt[i][1]+3);c.stroke()}
 const T=pt[pt.length-1];const fg=eo((t-.55)/1.5);
 if(T)for(let k=0;k<11;k++){const a=-Math.PI/2+(k-5)*.40+n1(k+2)*.10,L=(385+R(k)*70)*fg,bl=n1(t*.8+k)*.05,pr=[];for(let i=0;i<=22;i++){const u=i/22;pr.push([T[0]+Math.cos(a+bl*u)*L*u,T[1]+Math.sin(a+bl*u)*L*u*.82+L*u*u*(.16+.52*Math.abs(Math.cos(a)))])}
  line(c,pr,8,S(1));for(let i=2;i<22;i++){const u=i/22,p=pr[i],q=pr[i-1],an=Math.atan2(p[1]-q[1],p[0]-q[0]),l=(14+70*Math.sin(Math.PI*Math.pow(u,.6)))*fg;for(const s of[-1,1])line(c,[p,[p[0]+Math.cos(an+s*.75)*l,p[1]+Math.sin(an+s*.75)*l+l*.24]],6-3*u,S(.96))}}
 // dates ripen on "تثمر"
 for(let b=0;b<6;b++){const bg=eo((t-2.7-b*.07)/.7);if(bg<=0||!T)break;const s=b%2?1:-1,ex=T[0]+s*(42+Math.floor(b/2)*50),ey=T[1]+120-Math.floor(b/2)*22;line(c,[T,[lerp(T[0],ex,.7),T[1]+20],[ex,lerp(T[1],ey,bg)]],7,S(1));for(let i=0;i<34;i++){const x=ex+(R(i+b*50)-.5)*62*bg*(1-.4*R(i+7)),y=lerp(T[1],ey,bg)+R(i+b*90)*125*bg;c.fillStyle=S(i%3?1:.6);c.beginPath();c.ellipse(x,y,9*bg,13*bg,0,0,TAU);c.fill()}}
 for(let i=0;i<7;i++){const x=(t*46+i*62)%1300-60,y=330+(i%2?i:-i)*17+Math.sin(t+i)*8,f=Math.sin(t*8+i)*13;c.strokeStyle=S(.95);c.lineWidth=6;c.beginPath();c.moveTo(x-26,y-f);c.quadraticCurveTo(x-10,y-6,x,y+4);c.quadraticCurveTo(x+10,y-6,x+26,y-f);c.stroke()}
 dune(c,1215,50,9,1);two(c,t,[['عاشرناهم',.05],['فكّرنا',1.72]],[['العِشرة',2.7],['تثمر',3.46,1]]);
 // opening: a fistful of sand hits the glass
 if(t<.9){for(let i=0;i<900;i++){const a=R(i)*TAU,v=Math.pow(R(i+1e3),.6)*1500,q=eo(t/.55);const s=(4+R(i+2e3)*13)*(1-ss(.35,.9,t));if(s<.5)continue;c.fillStyle=S(1);c.beginPath();c.arc(560+Math.cos(a)*v*q,700+Math.sin(a)*v*q,s,0,TAU);c.fill()}}}
// ================= 2 dallah
const DAL='M-96 250 L96 250 C158 214 172 140 124 74 C96 34 62 8 56 -40 C54 -82 84 -112 94 -152 L-84 -152 C-150 -176 -228 -214 -304 -182 C-318 -174 -314 -158 -298 -156 C-236 -148 -186 -96 -136 -46 C-108 -18 -74 -8 -66 18 C-98 48 -166 116 -154 166 C-148 212 -124 238 -96 250Z';
function coffee(c,t){
 sky(c,.15,540,640,360);dune(c,1090,34,12,.5);
 const ti=io((t-4.7)/.8)*(1-io((t-8.75)/.5)),an=-.60*ti;const ox=690,oy=570+Math.sin(t*1.7)*6;c.save();c.translate(ox,oy);c.rotate(an);c.scale(1.12,1.12);
 path(c,'M90 -128 C236 -168 262 40 134 92',null,S(1),30);path(c,DAL,S(1));path(c,'M-86 -156 C-80 -214 -34 -238 -13 -250 L-9 -292 L15 -292 L17 -250 C40 -238 88 -214 96 -156Z',S(1));c.fillStyle=S(1);c.beginPath();c.arc(3,-306,19,0,TAU);c.fill();c.beginPath();c.moveTo(-6,-318);c.lineTo(3,-368);c.lineTo(12,-318);c.fill();
 for(const[y,w] of [[-150,88],[-132,82],[-36,54],[-22,58],[212,128],[226,118]]){c.strokeStyle=S(.28);c.lineWidth=5;c.beginPath();c.moveTo(-w,y);c.quadraticCurveTo(0,y+13,w,y);c.stroke()}
 for(let i=0;i<9;i++){const x=(i-4)*31;c.strokeStyle=S(.3);c.lineWidth=5;c.beginPath();c.moveTo(x,85+Math.abs(i-4)*3);c.quadraticCurveTo(x*1.25-16,130,x*1.12,188-Math.abs(i-4)*3);c.stroke();c.fillStyle=S(.3);c.beginPath();c.arc(x*1.05,66,5,0,TAU);c.fill()}
 c.restore();
 const tx=ox+(-306*Math.cos(an)+168*Math.sin(an))*1.12,tyy=oy+(-306*Math.sin(an)-168*Math.cos(an))*1.12;
 const cx=300,cy=1085,fl=ss(5.5,7.9,t);
 // stream of sand
 const a=ss(5.2,5.45,t),z=ss(8.7,9.0,t),yb=lerp(tyy,cy-40,ei((t-5.2)/.35)),ya=lerp(tyy,cy,z);if(a>0&&z<1){for(let k=0;k<3;k++){const pts=[];for(let i=0;i<=24;i++){const y=lerp(ya,yb,i/24),q=(y-tyy)/(cy-tyy);pts.push([lerp(tx,cx+8,Math.sqrt(cl(q)))+n1(y/40-t*22+k*9)*(3+7*q),y])}line(c,pts,[26,15,8][k],S([.62,.85,1][k]))}
  for(let i=0;i<120;i++){const q=(t*2.6+R(i))%1,y=lerp(ya,yb,q);c.fillStyle=S(1);c.fillRect(lerp(tx,cx+8,Math.sqrt(q))+(R(i+9)-.5)*46*q,y,5,8)}}
 // finjan
 path(c,`M${cx-120} ${cy-120} C${cx-112} ${cy-10} ${cx-78} ${cy+44} ${cx-52} ${cy+52} L${cx-60} ${cy+72} L${cx+60} ${cy+72} L${cx+52} ${cy+52} C${cx+78} ${cy+44} ${cx+112} ${cy-10} ${cx+120} ${cy-120}Z`,S(.34),S(1),13);
 if(fl>0){c.save();c.beginPath();c.moveTo(cx-114,cy-120);c.bezierCurveTo(cx-106,cy-10,cx-74,cy+40,cx-50,cy+50);c.lineTo(cx+50,cy+50);c.bezierCurveTo(cx+74,cy+40,cx+106,cy-10,cx+114,cy-120);c.clip();c.fillStyle=S(1);c.beginPath();const ly=lerp(cy+50,cy-118,fl);c.moveTo(cx-130,cy+80);for(let x=-130;x<=130;x+=10)c.lineTo(cx+x,ly+Math.sin(x*.05+t*12)*4-30*fl*Math.exp(-x*x/3000));c.lineTo(cx+130,cy+80);c.fill();c.restore();
  if(fl>.9){const o=ss(7.7,8.4,t);c.fillStyle=S(1);c.beginPath();c.moveTo(cx-128,cy-116);c.quadraticCurveTo(cx,cy-116-110*o,cx+128,cy-116);c.fill()}}
 // "مُر": the cup bursts black
 const m=t-8.42;if(m>0){const q=eo(m/.5);for(let i=0;i<520;i++){const a=-Math.PI*R(i),v=Math.pow(R(i+500),.7)*900;c.fillStyle=S(1);c.beginPath();c.arc(cx+Math.cos(a)*v*q,cy-90+Math.sin(a)*v*q+m*m*900,(3+R(i+900)*12),0,TAU);c.fill()}}
 dune(c,1200,34,22,1);two(c,t,[['ثاري',4.4],['الحنظل',5.28,1],['ما',6,0,.3],['يحلى',6.2]],[['يضل',6.92],['طعمه',7.68],['مُر',8.42,1,.3]])}
// ================= 3 fox
function fox(c,t){
 sky(c,.24,610,560,330);for(let i=0;i<60;i++){c.fillStyle=S(0);c.beginPath();c.arc(R(i)*W,R(i+80)*900,1.5+R(i+30)*3.5,0,TAU);c.fill()}
 dune(c,1040,80,31,.6);c.save();const br=Math.sin(t*2.2)*4;c.translate(30-(1-eo((t-8.6)/1.3))*-260,0);
 // tail
 const tw=Math.sin(t*1.8)*24;path(c,`M690 1085 C850 1120 985 1040 ${965+tw} 880 C${955+tw} 800 ${900+tw} 745 ${872+tw} 700 C${868+tw} 790 ${820+tw} 830 790 885 C755 950 715 985 650 1010Z`,S(1));path(c,`M${872+tw} 700 C${868+tw} 760 ${845+tw} 795 ${822+tw} 832 Q${862+tw} 812 ${880+tw} 838 Q${905+tw} 800 ${934+tw} 812 C${915+tw} 770 ${890+tw} 735 ${872+tw} 700Z`,S(.30));
 // body, sitting, facing left
 path(c,`M420 ${610+br} C470 ${640+br} 560 700 625 800 C690 890 735 990 715 1085 C700 1110 560 1112 520 1108 L455 1108 C440 1095 455 1080 478 1078 C470 1010 455 960 440 925 C436 990 432 1040 430 1078 L428 1108 L345 1108 C335 1092 350 1080 378 1076 C372 960 345 860 340 790 C335 740 330 700 330 660Z`,S(1));
 path(c,`M352 ${745+br} C350 800 372 880 392 940 C400 880 420 820 428 770 C400 790 375 775 352 ${745+br}Z`,S(.32));path(c,'M560 1090 C540 1010 580 930 650 905',null,S(.45),6);
 // head
 path(c,`M452 ${640+br} C470 ${570+br} 455 ${520+br} 440 ${490+br} C446 ${440+br} 440 ${385+br} 424 ${345+br} C388 ${385+br} 362 ${420+br} 350 ${455+br} C338 ${420+br} 318 ${385+br} 292 ${362+br} C286 ${410+br} 288 ${450+br} 294 ${478+br} C262 ${520+br} 212 ${572+br} 158 ${600+br} C150 ${612+br} 156 ${626+br} 170 ${628+br} C232 ${640+br} 290 ${668+br} 335 ${700+br} C380 ${715+br} 430 ${690+br} 452 ${640+br}Z`,S(1));
 path(c,`M196 ${622+br} C250 ${612+br} 300 ${600+br} 345 ${622+br} C370 ${650+br} 372 ${680+br} 352 ${694+br} C300 ${655+br} 245 ${636+br} 196 ${622+br}Z`,S(.32));path(c,`M424 ${372+br} C402 ${400+br} 384 ${428+br} 378 ${452+br} C400 ${456+br} 418 ${462+br} 430 ${472+br} C434 ${440+br} 432 ${400+br} 424 ${372+br}Z`,S(.4));
 const o=t>11.05?1-(Math.abs(t-11.75)<.07?.9:0):.0;if(o>0){c.save();c.translate(312,545+br);c.rotate(-.35);c.scale(1,o);path(c,'M-34 6 Q0 -26 34 -4 Q4 18 -34 6Z','rgb(0,255,0)');c.fillStyle=S(1);c.beginPath();c.ellipse(-2,-3,5,12,.2,0,TAU);c.fill();c.restore()}
 c.fillStyle=S(1);c.beginPath();c.arc(163,612+br,15,0,TAU);c.fill();for(let i=0;i<3;i++)line(c,[[205,618+br+i*5],[120-i*8,640+br+i*20]],2.5,S(.9));c.restore();
 dune(c,1150,60,35,1);two(c,t,[['بالك',8.9],['تعاشر',10.06],['ثعلب',11.1,1]],[['ما',11.76,0,.3],['دامك',12.02]])}
// ================= 3b free horse
function horse(c,t){const u=t-12.3;sky(c,.12,470,600,390);dune(c,1080,60,41,.45);c.save();c.translate(70-eo(u/.9)*70,-14*Math.sin(u*5));
 for(let i=0;i<130;i++){const s=i/129,x0=lerp(505,830,Math.pow(s,.9)),y0=lerp(318,900,Math.pow(s,1.25))-Math.sin(s*3.1)*36,L=230+R(i)*210,pts=[];for(let k=0;k<=12;k++){const q=k/12;pts.push([x0+q*L*.95+q*q*40,y0-Math.sin(q*2.4)*60*(1-s*.4)+n1(q*2.2-t*3.2+i*.06)*78*q+q*q*70+(R(i+200)-.5)*30*q])}line(c,pts,9-5*R(i+7),S(i%4===0?.55:1))}
 path(c,'M470 300 C486 262 486 226 476 196 C510 214 540 250 545 300 C640 350 730 470 790 620 C840 740 900 900 960 1200 L420 1200 C470 1080 500 960 486 860 C476 790 446 742 408 716 C372 742 330 742 296 760 C268 790 226 812 190 800 C160 794 142 768 150 740 C146 716 156 690 178 670 C228 600 290 500 336 400 C360 352 410 316 470 300Z',S(1));path(c,'M430 306 C432 262 424 230 410 206 C446 222 470 254 476 300Z',S(1));
 path(c,'M345 452 Q378 420 408 446 Q382 470 345 452Z','rgb(0,170,0)');c.fillStyle=S(1);c.beginPath();c.arc(380,446,8,0,TAU);c.fill();path(c,'M196 720 Q184 706 200 692',null,S(.25),8);path(c,'M176 770 Q214 772 246 752',null,S(.3),6);path(c,'M412 700 C470 650 500 590 498 520',null,S(.5),8);path(c,'M560 420 C640 560 700 760 700 1000',null,S(.62),9);path(c,'M300 560 C330 600 372 620 420 610',null,S(.6),6);c.restore();
 dune(c,1175,46,45,1);two(c,t,[['بالك',8.9],['تعاشر',10.06],['ثعلب',11.1]],[['ما',11.76,0,.3],['دامك',12.02],['حُر',12.72,1,.25]])}
// ================= 4 snake
function snake(c,t){c.fillStyle=S(.30);c.fillRect(0,0,W,H);for(let k=0;k<44;k++){const y=k*32-20;c.strokeStyle=S(.52,.75);c.lineWidth=11;c.beginPath();for(let x=-10;x<=W+10;x+=14){const yy=y+n1(x/210+k*.16)*34+n1(x/70+k*.5)*8;x<0?c.moveTo(x,yy):c.lineTo(x,yy)}c.stroke()}
 const st=ei((t-16.72)/.22),hd=lerp(-.05,1,1-Math.pow(1-cl((t-13)/2.9),2));const C=s=>{const y=lerp(-140,1010,s);return[540+Math.sin(s*9.2+.5)*(330-120*s)*(1-.0*st)+Math.sin(t*2+s*7)*10,y]};
 const N=150,pts=[],len=.92;for(let i=0;i<=N;i++){const s=hd-len*i/N;let p=C(s);const f=Math.pow(1-i/N,5)*st;p=[p[0]+(540-p[0])*f*.9,p[1]+-f*50];pts.push(p)}
 // track pressed in the sand
 line(c,pts.concat([C(hd-len-.2)]),118,S(.62,.7));line(c,pts,96,S(.08));
 for(let i=N;i>=0;i--){const u=i/N,w=(u<.10?lerp(46,74,u/.10):lerp(74,12,Math.pow((u-.1)/.9,1.6)));c.fillStyle=S(1);c.beginPath();c.arc(...pts[i],w/2,0,TAU);c.fill()}
 for(let i=6;i<N-6;i+=4){const p=pts[i],q=pts[i+2],a=Math.atan2(q[1]-p[1],q[0]-p[0]),w=lerp(23,4,Math.pow(i/N,1.5));c.save();c.translate(...p);c.rotate(a);c.fillStyle=S(.22);c.beginPath();c.moveTo(-9,0);c.lineTo(0,-w);c.lineTo(9,0);c.lineTo(0,w);c.fill();c.fillStyle=S(1);c.beginPath();c.moveTo(-4,0);c.lineTo(0,-w*.45);c.lineTo(4,0);c.lineTo(0,w*.45);c.fill();c.restore()}
 const p=pts[0],q=pts[4],a=Math.atan2(p[1]-q[1],p[0]-q[0]),k=1.25+1.7*st;c.save();c.translate(...p);c.rotate(a);c.scale(k,k);
 const tg=.5+.5*Math.sin(t*15);line(c,[[78,0],[78+44*tg,0]],6,S(1));if(tg>.4){line(c,[[78+44*tg,0],[100+50*tg,-13]],4,S(1));line(c,[[78+44*tg,0],[100+50*tg,13]],4,S(1))}
 path(c,'M-42 -24 C-14 -52 28 -50 58 -26 C82 -12 86 12 58 26 C28 50 -14 52 -42 24Z',S(1));path(c,'M-20 -20 Q10 -8 46 -14 M-20 20 Q10 8 46 14',null,S(.3),4);for(const s of[-1,1])path(c,`M14 ${s*31} Q30 ${s*18} 46 ${s*25} Q30 ${s*38} 14 ${s*31}Z`,'rgb(0,255,0)');c.restore();
 if(st>.5){const m=t-16.9;for(let i=0;i<420;i++){const b=R(i)*TAU,v=Math.pow(R(i+500),.6)*1000*eo(m/.6);c.fillStyle=S(1);c.beginPath();c.arc(p[0]+Math.cos(b)*v,p[1]+Math.sin(b)*v,(3+R(i+90)*11)*(1-ss(.3,.8,m)),0,TAU);c.fill()}}
 dune(c,1215,40,52,1);two(c,t,[['الغدر',13.3,1],['عادة',14.76],['بطبعه',15.36]],[['ويضل',16.08],['خوّان',16.85,1,.3]])}
// ================= the sister, seen from behind. cov = how far the shawl has come over
function sister(c,x,y,s,t,cov,o={}){c.save();c.translate(x,y);c.scale(s,s);const w=o.wind??1,gst=q=>n1(t*1.3+q)*.5+.5;
 // cloak
 const hem=[];for(let i=0;i<=16;i++){const u=i/16;hem.push([lerp(-150,170+w*70,u)+n1(t*1.6+u*3)*12*w,Math.sin(u*Math.PI)*16+n1(u*6+t*1.4)*10*w-u*w*24])}
 c.fillStyle=S(1);c.beginPath();c.moveTo(-34,-520);c.bezierCurveTo(-104,-500,-122,-450,-124,-390);c.bezierCurveTo(-128,-260,-140,-130,-150,0);hem.forEach(p=>c.lineTo(...p));c.bezierCurveTo(150+w*20,-140,130,-260,124,-390);c.bezierCurveTo(120,-450,104,-500,34,-520);c.fill();
 for(let i=0;i<6;i++){const a=(i-2.5)/2.5;c.strokeStyle=S(.42);c.lineWidth=5;c.beginPath();c.moveTo(a*70,-400+Math.abs(a)*30);c.bezierCurveTo(a*84,-270,a*100+w*8,-140,a*122+w*26+n1(t+i)*8,-24);c.stroke()}
 // head
 c.fillStyle=S(1);c.fillRect(-20,-556,40,60);c.beginPath();c.ellipse(0,-588,47,56,0,0,TAU);c.fill();
 // hair in the wind
 const hv=1-cov;if(hv>0.01&&!o.braid)for(let i=0;i<90;i++){const u=i/89,a0=lerp(-2.7,-.2,u),x0=Math.cos(a0)*45,y0=-592+Math.sin(a0)*52,L=(300+R(i)*190)*(.35+.65*hv),pts=[];for(let k=0;k<=14;k++){const q=k/14;pts.push([x0*(1-q*.4)+q*q*L*.85*w+n1(q*2-t*2.1*w+u*1.5)*52*q*w+(u-.5)*70*q,y0+q*L*(1.02-.55*w*q)+n1(q*2.4-t*1.9+u*2+9)*46*q*w])}line(c,pts,8-4*R(i+4),S(i%5===0?.5:1,1))}
 if(o.braid){for(let k=0;k<9;k++){const a=(k-4)/4;c.strokeStyle=S(.3);c.lineWidth=3.5;c.beginPath();c.moveTo(a*5,-642+Math.abs(a)*4);c.bezierCurveTo(a*44,-625,a*52,-585,a*46,-558);c.stroke()}}
 if(o.braid)for(const sd of[-1,1]){for(let k=0;k<13;k++){const q=k/13,yy=-575+q*400,xx=sd*(50+62*Math.sin(q*2.3))+Math.sin(t*1.5+q*3)*7*q;c.save();c.translate(xx,yy);c.rotate((k%2?1:-1)*.5);c.fillStyle=S(1);c.beginPath();c.ellipse(0,0,31-11*q,22,0,0,TAU);c.fill();c.strokeStyle=S(.12);c.lineWidth=4;c.beginPath();c.arc(0,3,24-9*q,.1,2.9);c.stroke();c.restore()}}
 // shawl sweeps over the head from the right, tail on the wind
 if(cov>0){const e=cov;c.save();if(e<1){c.beginPath();c.rect(lerp(150,-190,e),-760,900,900);c.clip()}
  c.fillStyle=S(1);c.beginPath();c.moveTo(-126,-392);c.bezierCurveTo(-112,-500,-78,-540,-68,-590);c.bezierCurveTo(-60,-672,60,-672,68,-590);c.bezierCurveTo(78,-540,112,-500,126,-392);c.bezierCurveTo(60,-340,-60,-340,-126,-392);c.fill();
  c.beginPath();const up=[],dn=[];for(let k=0;k<=16;k++){const q=k/16,xx=50+q*330*w,yy=-560+q*70+n1(q*2.3-t*2.4)*70*q*w;up.push([xx,yy-34*(1-q*.3)]);dn.push([xx-10,yy+62*(1-q*.25)+n1(q*3-t*2+5)*22*q])}up.forEach((p,i)=>i?c.lineTo(...p):c.moveTo(...p));dn.reverse().forEach(p=>c.lineTo(...p));c.fill();
  c.strokeStyle=S(.34);c.lineWidth=5;for(let k=0;k<4;k++){c.beginPath();for(let j=0;j<=14;j++){const q=j/14,xx=40+q*320*w,yy=-560+q*70+n1(q*2.3-t*2.4)*70*q*w-18+k*20;j?c.lineTo(xx,yy):c.moveTo(xx,yy)}c.stroke()}
  for(let k=0;k<7;k++){const a=(k-3)/3;c.beginPath();c.moveTo(a*30,-634+Math.abs(a)*22);c.bezierCurveTo(a*62,-580,a*62,-520,a*104,-398+(1-a*a)*30);c.stroke()}
  c.restore()}
 if(o.arm){path(c,`M-104 -450 C-150 -400 ${-200-60*o.arm} ${-400-10*o.arm} ${-230-90*o.arm} ${-392-24*o.arm} L${-226-90*o.arm} ${-364-24*o.arm} C-190 -350 -150 -330 -112 -330Z`,S(1))}
 c.restore()}
function brother(c,x,y,s,t){c.save();c.translate(x,y);c.scale(s,s);c.fillStyle=S(1);path(c,'M-40 -590 C-120 -574 -150 -520 -152 -450 C-156 -300 -150 -140 -160 0 L160 0 C150 -140 156 -300 152 -450 C150 -520 120 -574 40 -590Z',S(1));path(c,'M150 -480 C196 -430 236 -404 300 -412 L304 -380 C236 -360 180 -376 140 -400Z',S(1));
 c.beginPath();c.ellipse(0,-660,54,64,0,0,TAU);c.fill();path(c,'M-66 -640 C-78 -750 78 -750 66 -640 C82 -580 104 -540 100 -500 C50 -470 -50 -470 -100 -500 C-104 -540 -82 -580 -66 -640Z',S(1));for(const yy of[-694,-676])path(c,`M-64 ${yy} Q0 ${yy+22} 64 ${yy}`,null,S(.2),6);
 for(let i=0;i<5;i++)path(c,`M${-52+i*26} -640 C${-60+i*30} -590 ${-70+i*35} -540 ${-72+i*36} -496`,null,S(.45),4);for(const q of[-70,0,70])path(c,`M${q} -440 C${q*1.05} -300 ${q*1.1} -140 ${q*1.2} -20`,null,S(.42),5);c.restore()}
function cover1(c,t){sky(c,.20,600,640,350);dune(c,1070,70,61,.42,0);dune(c,1120,60,64,.62);sister(c,500,1180,1.12,t,io((t-19.75)/1.35));dune(c,1185,40,66,1);two(c,t,[['غطّيت',17.92],['شعري',19.1,1]],[['والوجه',19.9],['والهبري',21.02,1]])}
// ================= 6 they rose above me
function wave(c,t){sky(c,.20,640,770,200);dune(c,1130,30,71,.6);const g=eo((t-22.3)/1.7),lg=ss(24,26.4,t);
 for(let l=0;l<3;l++){const G=g*(1-.0*l),ox=[-120,-60,0][l]*(1),h=[1010,900,1040][l]*G+lg*60,d=[.42,.66,1][l],dx=[300,150,0][l];c.save();c.translate(dx*.8+ox,0);
  c.fillStyle=S(d);c.beginPath();c.moveTo(-400,1300);c.lineTo(-400,1230-h*.75);c.bezierCurveTo(-100,1230-h*1.12,250,1230-h*1.16,480+lg*50,1230-h*.93);c.bezierCurveTo(600+lg*60,1230-h*.80,640+lg*60,1230-h*.62,585+lg*60,1230-h*.52);c.bezierCurveTo(580+lg*50,1230-h*.66,500,1230-h*.74,400,1230-h*.70);c.bezierCurveTo(250,1230-h*.62,200,1230-h*.36,270,1300);c.fill();c.clip();
  for(let k=1;k<11;k++){c.strokeStyle=S(d*.42,.8);c.lineWidth=5;c.beginPath();c.moveTo(-400,1230-h*.75+k*62);c.bezierCurveTo(-100,1230-h*1.12+k*52,250-k*12,1230-h*1.16+k*44,430-k*24,1230-h*.93+k*30);c.bezierCurveTo(300-k*14,1230-h*.62+k*14,180-k*10,1230-h*.36,230-k*22,1300);c.stroke()}c.restore();
  for(let i=0;i<150;i++){const a=(t*.7+R(i+l*200))%1;c.fillStyle=S(d);c.beginPath();c.arc(dx*.8+ox+lerp(420,640,R(i+7))+lg*55+a*120*(R(i+3)-.2),1230-h*lerp(.95,.52,R(i+7))+a*a*330,2+R(i+5)*8*(1-a),0,TAU);c.fill()}}
 sister(c,820,1200,.42,t,1);dune(c,1195,30,75,1);row(c,t,[['عالو',22.42,0,.3],['عليّا',22.9,1,.4]],Y1+20,290);row(c,t,[['والولي',24.2],['ما',25.38,0,.3],['يدري',25.7,1]],Y2+25,190)}
function cover2(c,t){sky(c,.24,540,560,430);sister(c,540,1700,1.95,t,io((t-28.7)/1.5),{wind:.35,braid:1});c.fillStyle=(()=>{const g=c.createLinearGradient(0,1080,0,1260);g.addColorStop(0,S(1,0));g.addColorStop(1,S(1));return g})();c.fillRect(0,1080,W,H);two(c,t,[['غطّيت',26.48],['شعري',27.94,1]],[['والوجه',28.72],['وزلوفي',29.92,1]])}
// ================= 8 brother turns to dust
let DP=null;function dustPts(){if(DP)return DP;F2.clearRect(0,0,W,H);brother(F2,300,1190,1.08,0);const d=F2.getImageData(0,0,W,H).data;DP=[];for(let i=0;DP.length<9000&&i<90000;i++){const x=Math.floor(60+R(i)*620),y=Math.floor(380+R(i+.5)*830);if(d[(y*W+x)*4+3]>128)DP.push([x,y,R(i*1.7),R(i*2.3)])}return DP}
const thr=(x,y,r)=>34.62+(y-380)/830*1.75+(1-(x-60)/620)*.25+(r-.5)*.5;
function soul(c,t){const nt=ss(34.6,37,t);sky(c,.20+.12*nt,540,640,lerp(300,235,nt));for(let i=0;i<70;i++){const a=ss(35.2+R(i)*2,36+R(i)*2,t);if(a>0){c.fillStyle=S(0,a);c.beginPath();c.arc(R(i+5)*W,R(i+80)*900,1.5+R(i+30)*4.5,0,TAU);c.fill()}}
 dune(c,1090,50,81,.6);
 const cut=t<34.5?null:t;const D=dustPts();if(!cut)brother(c,300,1190,1.08,t);else{F2.globalCompositeOperation='source-over';F2.clearRect(0,0,W,H);brother(F2,300,1190,1.08,t);F2.globalCompositeOperation='destination-out';
   // eat the silhouette away, grain-clump by grain-clump
   for(const p of D){const e=(t-thr(p[0],p[1],p[2]))/.28;if(e>0){F2.beginPath();F2.arc(p[0],p[1],17*cl(e),0,TAU);F2.fill()}}const yy=380+(t-35.05)/1.75*830;if(yy>380)F2.clearRect(0,0,W,yy-60);F2.globalCompositeOperation='source-over';c.drawImage(FC,0,0);
   for(const p of D){const e=t-thr(p[0],p[1],p[2]);if(e<0||e>2.6)continue;const k=e*(170+p[3]*330),x=p[0]+k*1.05+e*e*90+n1(p[1]/90+e*1.7)*70*e,y=p[1]-e*e*(60+p[2]*120)-e*30+n1(p[0]/80+e*2+9)*80*e,s=(2.2+p[3]*4.6)*(1-e/2.6);c.fillStyle=S(1);c.fillRect(x,y,s*1.6,s*1.6)}}
 const kn=0;sister(c,775,1190,.98,t,1,{wind:.8,arm:ss(33.2,34.2,t)*(1-.55*ss(36.6,37.6,t))});dune(c,1190,40,85,1);two(c,t,[['يا',31.06],['مين',31.62],['يبدّل',32.56,1]],[['روح',33.3],['أخوي',33.86],['بروحي',34.66,1]])}
// ================= 9 at the grave
function mourn(c,t){sky(c,.30,330,430,150);for(let i=0;i<60;i++){c.fillStyle=S(0);c.beginPath();c.arc(R(i+5)*W,R(i+80)*900,1.5+R(i+30)*3.5,0,TAU);c.fill()}dune(c,1040,60,91,.62);
 path(c,'M250 1180 L250 800 Q250 690 340 630 Q430 690 430 800 L430 1180Z',S(1));path(c,'M284 1150 L284 810 Q284 720 340 674 Q396 720 396 810 L396 1150',null,S(.35),6);path(c,'M180 1190 Q420 1070 660 1190Z',S(1));
 // kneeling, bowed
 const b=Math.sin(t*1.5)*7;c.save();c.translate(0,b*.3);path(c,`M560 1200 C545 1120 590 1060 640 1010 C600 ${985+b} 560 ${960+b} 556 ${905+b} C552 ${838+b} 622 ${806+b} 676 ${842+b} C742 ${870+b} 800 940 836 1010 C880 1080 905 1150 960 1200Z`,S(1));path(c,`M640 1010 C590 1030 540 1060 500 1108 L520 1130 C570 1110 620 1090 660 1080Z`,S(1));
 for(let i=0;i<5;i++)path(c,`M${690+i*22} ${880+i*22+b} C${720+i*26} ${960+i*20} ${720+i*36} 1080 ${700+i*52} 1190`,null,S(.36),5);path(c,`M590 ${860+b} C566 ${890+b} 580 ${950+b} 640 ${985+b}`,null,S(.36),5);c.restore();
 dune(c,1190,34,95,1);two(c,t,[['غطّيت',38.32],['شعري',39.72,1]],[['والوجه',40.58],['والندّى',41.78,1]]);
 // drops pit the sand
 for(let i=0;i<80;i++){const t0=39.6+R(i)*2.9,e=t-t0;if(e<0)continue;const x=R(i+300)*W,y=R(i+500)*1180+30,r=(4+R(i+700)*8)*eo(e/.18);c.strokeStyle=S(1);c.lineWidth=5;c.beginPath();c.arc(x,y,r*1.35,0,TAU);c.stroke();c.fillStyle=`rgb(0,${Math.round(150*(1-ss(.2,1.2,e)))},0)`;c.beginPath();c.arc(x,y,r,0,TAU);c.fill()}}
// ================= 10 graves without end
function graves(c,t){sky(c,.26,540,420,190);dune(c,700,20,101,.30,0);const hz=720;const ex=io((t-45.7)/1.1),mv=t*.05;
 for(let r=16;r>=0;r--){const z=1+((r-mv*4)%17+17)%17*.62;const far=(z-1)/10.5;const vis=ss(lerp(.34,1.2,ex),lerp(.24,1.02,ex),far);if(vis<=0)continue;const s=1/z,y=hz+560*s,d=lerp(1,.62,far);c.strokeStyle=S(d,.5*vis);
  for(let i=-9;i<=9;i++){const off=(Math.floor(z*7)%2)*.0,x=540+(i+.5+off)*330*s;if(x<-160||x>1240)continue;const h=(270+R(i*7+r)*70)*s*vis,w=74*s;c.fillStyle=S(.5,.8*vis);c.beginPath();c.ellipse(x+50*s,y+4*s,130*s,20*s,0,0,TAU);c.fill();c.fillStyle=S(d,vis);c.beginPath();c.moveTo(x-w,y+8*s);c.lineTo(x-w,y-h*.62);c.quadraticCurveTo(x-w,y-h*.85,x,y-h);c.quadraticCurveTo(x+w,y-h*.85,x+w,y-h*.62);c.lineTo(x+w,y+8*s);c.fill();c.strokeStyle=S(.22,.8*vis);c.lineWidth=6*s;c.beginPath();c.moveTo(x-w*.62,y-10*s);c.lineTo(x-w*.62,y-h*.6);c.quadraticCurveTo(x-w*.6,y-h*.75,x,y-h*.86);c.quadraticCurveTo(x+w*.6,y-h*.75,x+w*.62,y-h*.6);c.lineTo(x+w*.62,y-10*s);c.stroke()}}
 sister(c,540,1250,.44,t,1);dune(c,1225,26,105,1);two(c,t,[['يا',42.68],['أهل',43.2],['الشوارب',44.08,1]],[['بالقبر',45.06],['ممتدّة',46.18,1,.8]])}
// ================= outro: one word in clean sand, wind takes it
function last(c,t){c.fillStyle=S(.86);c.fillRect(0,0,W,H);for(let k=0;k<56;k++){const y=k*36-20;c.strokeStyle=S(1,.6);c.lineWidth=12;c.beginPath();for(let x=-10;x<=W+10;x+=14){const yy=y+n1(x/230+k*.13)*36;x<0?c.moveTo(x,yy):c.lineTo(x,yy)}c.stroke()}
 row(c,t,[['أخوي',47.9,1,1.0]],1010,520,{max:900})}
function blank(c){c.fillStyle=S(.05);c.fillRect(0,0,W,H)}
// scenes: start, painter, sweep direction, duration
const SC=[[0,palm],[4.12,coffee,[-1,.12],.75],[8.62,fox,[-1,-.1],.7],[12.12,horse,[1,-.25],.5],[13.0,snake,[-.2,1],.55],[17.55,cover1,[-1,.2],.75],[22.1,wave,[.25,-1],.6],[26.12,cover2,[-1,0],.75],[30.7,soul,[-1,.1],.75],[37.7,mourn,[-1,-.15],.95],[42.3,graves,[0,-1],.8],[47.15,last,[-1,.05],1.0],[49.75,blank,[1,-.12],1.45]];
// backlight colours
const c3=(a)=>a.map(v=>v/255);const LT=[[0,[255,226,150],[226,120,22],[26,9,3]],[4.3,[255,222,150],[214,108,20],[24,8,3]],[8.4,[255,214,150],[205,84,16],[22,7,3]],[9,[178,232,226],[24,122,128],[3,14,18]],[12.1,[178,232,226],[24,122,128],[3,14,18]],[12.5,[255,236,170],[240,140,20],[30,11,2]],[13,[255,236,170],[240,140,20],[30,11,2]],[13.6,[255,150,96],[206,26,14],[24,2,3]],[17.5,[255,120,80],[190,14,12],[22,1,3]],[18.2,[255,190,150],[214,72,58],[26,6,10]],[22.2,[255,176,140],[190,58,62],[22,5,10]],[26.2,[250,176,170],[150,48,92],[17,5,15]],[30.8,[255,206,160],[206,88,60],[22,7,12]],[34.5,[255,206,160],[206,88,60],[22,7,12]],[37.2,[206,218,255],[74,84,176],[8,8,24]],[42,[200,220,255],[56,84,160],[6,9,22]],[47,[196,214,240],[52,74,130],[6,9,18]],[48.4,[255,222,160],[200,104,30],[20,8,4]],[51.2,[255,226,150],[226,120,22],[26,9,3]]];
function light(t){let i=0;while(i<LT.length-2&&t>LT[i+1][0])i++;const a=LT[i],b=LT[i+1],u=ss(a[0],b[0],t);return[1,2,3].map(k=>c3(a[k].map((v,j)=>lerp(v,b[k][j],u))))}
const HITS=[[3.46,.5],[5.28,.3],[8.42,1.1],[11.1,.8],[12.72,.8],[16.9,1.4],[19.1,.3],[21.02,.3],[22.9,.9],[25.7,.3],[27.94,.3],[29.92,.3],[32.56,.5],[34.66,1.1],[39.72,.3],[41.78,.4],[44.08,.5],[46.18,.8]];
const hit=t=>{let v=0;for(const[a,k] of HITS)if(t>=a&&t<a+1)v+=k*Math.exp(-(t-a)*6)*ss(0,.03,t-a);return v};
const SUN=[[560,600],[540,640],[610,560],[470,600],[540,640],[600,640],[640,770],[540,600],[540,640],[330,500],[540,480],[540,900],[540,800]];
function render(t){let i=0;SC.forEach((s,k)=>{if(t>=s[0])i=k});const s=SC[i],p=i&&s[3]&&t<s[0]+s[3]?Math.max(1e-4,(t-s[0])/s[3]):0;const dr=(c,k)=>{const x=c.getContext('2d');x.setTransform(1,0,0,1,0,0);x.globalAlpha=1;SC[k][1](x,t)};
 dr(CA,p>0?i-1:i);if(p>0)dr(CB,i);const hv=hit(t),q=p>0?io(p):1,s0=SUN[Math.max(0,i-1)],s1=SUN[i];const st=s[0],nx=SC[i+1]?SC[i+1][0]:51.2;
 shade({A:CA,B:p>0?CB:null,p,t,hit:hv,beat:bt(t),zoom:1.012+.008*bt(t)+.05*hv,shake:hv*9,dir:s[2]||[-1,0],L:light(t),sun:[lerp(s0[0],s1[0],q),lerp(s0[1],s1[1],q)]})}
window.render=render;
