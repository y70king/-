// ---------- REAL PHOTO SCENES
const SHOTS={0:4,1:3,2:3,3:3,4:3,5:3,6:3,7:3,8:3};
const IMG={};
function loadImgs(){const ps=[];for(const k in SHOTS)for(let i=0;i<SHOTS[k];i++){const im=new Image();im.src=`gen/s${k}_${i}.png`;IMG[`${k}_${i}`]=im;ps.push(im.decode().catch(()=>{}))}return Promise.all(ps)}
const NOISE=(()=>{const n=mk();n.width=360;n.height=640;const g=n.getContext('2d');const d=g.createImageData(360,640);for(let i=0;i<d.data.length;i+=4){const v=Math.random()*255;d.data[i]=d.data[i+1]=d.data[i+2]=v;d.data[i+3]=28}g.putImageData(d,0,0);return n})();
// draw a shot with dance-cam motion
function photo(c,t,k,shot,tShot,opt={}){
 const im=IMG[`${k}_${shot}`];if(!im||!im.naturalWidth){c.fillStyle='#222';c.fillRect(0,0,W,H);return}
 const kk=kick(t);const dirn=R(k*10+shot)>0.5?1:-1;
 const z=(opt.z??1.08)+tShot*0.09+0.05*kk;
 const sc=Math.max(W/im.naturalWidth,H/im.naturalHeight)*z;
 const iw=im.naturalWidth*sc,ih=im.naturalHeight*sc;
 const px=dirn*tShot*30, py=8*kk;
 c.save();c.translate(W/2,H/2);c.rotate(0.022*Math.sin(TAU*((t-B0)/(2*BP))));
 c.filter=opt.filter||'contrast(1.12) saturate(1.15)';
 c.drawImage(im,-iw/2+px,-ih/2+py+(opt.oy||0),iw,ih);
 // ghost on cut
 if(tShot<0.12){c.globalAlpha=0.45*(1-tShot/0.12);c.globalCompositeOperation='screen';c.drawImage(im,-iw/2+px+18,-ih/2+py,iw,ih);c.drawImage(im,-iw/2+px-18,-ih/2+py,iw,ih)}
 c.restore();c.filter='none';
}
function shotAt(t,start,n,len=2*BP){const j=Math.floor((t-start)/len);return[((j%n)+n)%n,(t-start-j*len)/len]}
function tint(c,col,mode='soft-light',a=0.5){c.save();c.globalCompositeOperation=mode;c.globalAlpha=a;c.fillStyle=col;c.fillRect(0,0,W,H);c.restore()}
function grain(c,t){c.save();c.globalCompositeOperation='overlay';const ox=Math.floor(R(Math.floor(t*30))*300),oy=Math.floor(R(Math.floor(t*30)+1)*500);c.drawImage(NOISE,-ox,-oy,W*1.5,H*1.5);c.restore()}
function letterbox(c,a=0.55){const g=c.createLinearGradient(0,0,0,H);g.addColorStop(0,`rgba(0,0,0,${a})`);g.addColorStop(0.3,'rgba(0,0,0,0)');g.addColorStop(0.75,'rgba(0,0,0,0)');g.addColorStop(1,`rgba(0,0,0,${a})`);c.fillStyle=g;c.fillRect(0,0,W,H)}

function rIntro(c,t){
 const b1=0.537,bt=2.621;
 if(t<4.7){photo(c,t,0,0,(t-b1)/4.2,{z:1.05})}
 else{const [s,ts]=shotAt(t,4.7,3,BP);photo(c,t,0,1+s,ts,{z:1.15})}
 tint(c,'#ff2d8a','soft-light',0.45);letterbox(c);
 if(t>bt&&t<4.7){const u=t-bt;for(let e=2;e>=0;e--){const ee=e*0.12*kick(t);c.save();c.globalAlpha=e?0.3:1;bigText(c,'ترند',W/2,H*0.2-e*14,200*(1+ee),e?'transparent':'#fff',e?'#18e0ff':'#ff2d8a',0,eBack(u*3));c.restore()}
  c.save();c.globalAlpha=cl((t-bt)*4);bigText(c,'TREND FACTORY',W/2,H*0.2+125,44,'#ffd34d','#000',0,1,'Cx');c.restore()}
 if(t>=4.7){const n=['لانا 🎤','ديما 🎤','سارة 🎤'][bidx(t)%3];bigText(c,n,W/2,H*0.74,54,'#fff','#ff2d8a',-0.04,eBack((bph(t))*4),'Cx')}
 grain(c,t);
 if(t<b1+0.05){c.fillStyle='#000';c.fillRect(0,0,W,H);const p=0.6+0.4*Math.sin(t*12);c.save();c.translate(W/2,H/2);c.scale(p,p);c.fillStyle='#fff';c.beginPath();c.moveTo(-40,-55);c.lineTo(60,0);c.lineTo(-40,55);c.fill();c.restore();bigText(c,'جاري تحميل الترند...',W/2,H/2+130,38,'#fff',null)}
}
function rTravel(c,t,u){const ls=lineStart(0);const [s,ts]=shotAt(t,ls,3);photo(c,t,1,s,ts);tint(c,'#ff8a3d','soft-light',0.5);letterbox(c);
 const codes=['DXB','IST','LDN','PAR','NYC','BGW','TYO','SEL'];for(let i=0;i<8;i++){const tb=ls+i*BP*0.5;stamp(c,codes[i],120+R(i+30)*480,420+R(i+40)*420,(R(i+20)-0.5)*0.8,i%2?'rgba(200,20,60,.85)':'rgba(255,255,255,.85)',46,(t-tb)/0.4)}
 c.fillStyle='rgba(10,10,20,.88)';c.fillRect(30,110,W-60,170);c.fillStyle='#ffd34d';c.font='26px Cx';c.textAlign='left';c.fillText('DEPARTURES  ✈  رحلات',50,140);
 wordLine(c,LINES[0],ls,t,215,64,{fill:'#ffd34d',stroke:'#000',box:'#222'});grain(c,t)}
function rMoney(c,t,u){const ls=lineStart(1);const [s,ts]=shotAt(t,ls,3);photo(c,t,2,s,ts);tint(c,'#00ff88','soft-light',0.35);letterbox(c);
 for(let i=0;i<30;i++){const x=R(i+11)*W+Math.sin(t*3+i)*40;const y=((R(i+5)*H+(t-ls)*(380+R(i)*300))%(H+120))-60;bill(c,x,y,t*(1+R(i+2)*3)+i,0.8+R(i+8)*0.6)}
 const amt=Math.floor(eIO(u)*999999);bigText(c,'$'+amt.toLocaleString('en'),W/2,330,70,'#ffd34d','#003d1a',0,1+0.1*kick(t),'Cx');
 wordLine(c,LINES[1],ls,t,190,74,{fills:['#fff','#6dff9e'],stroke:'#00230f',glow:'#00ff88'});grain(c,t)}
function rMood(c,t,u){const ls=lineStart(2);const [s,ts]=shotAt(t,ls,3,BP);photo(c,t,3,s,ts);const b=bidx(t);const hues=[330,190,75,270,20,140];tint(c,`hsl(${hues[b%6]} 90% 55%)`,'color',0.35);letterbox(c,0.4);
 const em=['😎','💅','🔥','👑','✨','💖'];for(let i=0;i<3;i++)bigText(c,em[(b+i)%6],W*(0.2+0.3*i),H*0.16+Math.sin(t*4+i)*10,80*(1+0.25*kick(t)),'#fff',null);
 for(let i=0;i<3;i++){const x0=40+i*W/3,y=H*0.9;c.fillStyle='rgba(0,0,0,.6)';c.beginPath();c.roundRect(x0-10,y-14,W/3-60,28,14);c.fill();const v=0.5+0.45*Math.sin(t*3+i*2);c.fillStyle='#fff';c.beginPath();c.roundRect(x0-10,y-14,(W/3-60)*v,28,14);c.fill();c.beginPath();c.arc(x0-10+(W/3-60)*v,y,22,0,TAU);c.fill()}
 wordLine(c,LINES[2],ls,t,290,72,{fill:'#fff',stroke:'#000',box:'rgba(0,0,0,.55)'});grain(c,t)}
function rPress(c,t,u){const ls=lineStart(3);const [s,ts]=shotAt(t,ls,3);photo(c,t,4,s,ts,{filter:'contrast(1.3) saturate(0.6)'});tint(c,'#ffd400','soft-light',0.4);letterbox(c);
 // slam: squash frame on beats 1 and 3
 c.save();c.fillStyle='#ffd400';for(let i=-2;i<14;i++){c.beginPath();c.moveTo(i*70+((t*80)%70),H-70);c.lineTo(i*70+35+((t*80)%70),H-70);c.lineTo(i*70-5+((t*80)%70),H);c.lineTo(i*70-40+((t*80)%70),H);c.fill()}c.restore();
 c.save();c.translate(W-130,470);c.scale(0.6,0.6);c.lineWidth=26;for(const[col,a,b] of [['#2ecc71',Math.PI,Math.PI*1.4],['#ffd400',Math.PI*1.4,Math.PI*1.7],['#ff2a2a',Math.PI*1.7,TAU]]){c.strokeStyle=col;c.beginPath();c.arc(0,0,150,a,b);c.stroke()}const nd=Math.PI*(1.05+0.9*eIO(u))+0.08*Math.sin(t*40)*u;c.strokeStyle='#fff';c.lineWidth=10;c.beginPath();c.moveTo(0,0);c.lineTo(Math.cos(nd)*140,Math.sin(nd)*140);c.stroke();c.restore();
 shock(c,t,ls+BP,W/2,H*0.5,'#ffd400');shock(c,t,ls+BP*3,W/2,H*0.5,'#ffd400');
 wordLine(c,LINES[3],ls,t,230,78,{fill:'#ffd400',stroke:'#000',sc:(i,d)=>1+0.25*Math.exp(-d*6)});grain(c,t)}
function rDrum(c,t,u){const ls=lineStart(4),bt=Math.floor((t-ls)/BP);const [s,ts]=shotAt(t,ls,3,BP);photo(c,t,5,s,ts,{z:1.12+0.1*kick(t)});tint(c,'#ff0022','soft-light',0.55);if(bt%2)tint(c,'#000','multiply',0.3);
 speedLines(c,t,'#fff',50);
 for(const [w,bb] of [['دم',1],['دم',2],['طخ',3]]){const tb=ls+bb*BP;if(t<tb||t>tb+BP*0.98)continue;const d=t-tb;shock(c,t,tb,W/2,H*0.42,bb===3?'#ffd400':'#fff');bigText(c,w,W/2+(bb===2?60:bb===1?-60:0),H*0.42,bb===3?340:260,bb===3?'#ffd400':'#fff','#000',(bb-2)*0.12,lerp(1.8,1,eOut(d/0.15)))}
 if(t>ls+3*BP){c.save();c.strokeStyle='#fff';c.lineWidth=4;for(let i=0;i<9;i++){let x=W/2,y=H*0.45;c.beginPath();c.moveTo(x,y);for(let k=0;k<6;k++){const a=i/9*TAU+(R(i*10+k)-0.5)*0.8;x+=Math.cos(a)*(50+R(i+k)*70);y+=Math.sin(a)*(50+R(i*3+k)*70);c.lineTo(x,y)}c.stroke()}c.restore()}
 wordLine(c,LINES[4],ls,t,190,58,{fill:'#fff',stroke:'#000',step:BP*0.45});grain(c,t)}
function rParty(c,t,u){const ls=lineStart(5);const [s,ts]=shotAt(t,ls,3);photo(c,t,6,s,ts);tint(c,'#8a2be2','soft-light',0.5);letterbox(c,0.4);
 c.save();c.globalCompositeOperation='lighter';for(let i=0;i<6;i++){const a=Math.sin(t*1.6+i)*0.6+Math.PI/2;c.fillStyle=['rgba(255,45,138,.14)','rgba(24,224,255,.14)','rgba(198,255,26,.12)'][i%3];c.beginPath();c.moveTo(W/2,60);c.lineTo(W/2+Math.cos(a-0.08)*1600,60+Math.sin(a-0.08)*1600);c.lineTo(W/2+Math.cos(a+0.08)*1600,60+Math.sin(a+0.08)*1600);c.fill()}c.restore();
 confetti(c,t,60,['#ff2d8a','#18e0ff','#c6ff1a','#ffd34d','#fff']);
 wordLine(c,LINES[5],ls,t,300,80,{fills:['#fff','#ff9de2','#fff','#c6ff1a'],stroke:'#3a0066',glow:'#ff2d8a'});
 if(t>ls+BP*2.6){const d=t-ls-BP*2.6;c.save();c.translate(W/2+190,390);c.scale(eBack(d*4),eBack(d*4));c.strokeStyle='#c6ff1a';c.lineWidth=26;c.lineCap='round';c.lineJoin='round';c.shadowColor='#c6ff1a';c.shadowBlur=30;c.beginPath();c.moveTo(-50,0);c.lineTo(-10,40);c.lineTo(60,-50);c.stroke();c.restore()}grain(c,t)}
function rArena(c,t,u){const ls=lineStart(6);const [s,ts]=shotAt(t,ls,3);photo(c,t,7,s,ts);tint(c,'#ff6a00','soft-light',0.45);letterbox(c);
 c.save();c.globalCompositeOperation='lighter';for(let i=0;i<4;i++){const sx=[60,250,470,660][i];const tx=W/2+Math.sin(t*2+i*1.7)*220;const g=c.createLinearGradient(sx,0,tx,H*0.8);g.addColorStop(0,'rgba(255,240,200,.35)');g.addColorStop(1,'rgba(255,240,200,0)');c.fillStyle=g;c.beginPath();c.moveTo(sx-10,0);c.lineTo(sx+10,0);c.lineTo(tx+130,H*0.82);c.lineTo(tx-130,H*0.82);c.fill()}c.restore();
 for(let i=0;i<14;i++){const x=i*55+R(i)*20,j=Math.abs(Math.sin(t*TAU/BP/2+i))*25*(0.5+bass(t));c.fillStyle='#050505';c.beginPath();c.arc(x,H-110-j+R(i+1)*30,38,0,TAU);c.fill();c.fillRect(x-48,H-90-j+R(i+1)*30,96,200);if(i%3===0){c.fillRect(x+20,H-230-j,16,110);c.fillStyle='rgba(255,255,255,.9)';c.beginPath();c.arc(x+28,H-250-j,7,0,TAU);c.fill()}}
 wordLine(c,LINES[6],ls,t,230,82,{fill:'#ff8a1a',stroke:'#000',glow:'#ff6a00'});grain(c,t)}
function rTrend(c,t,u){const ls=lineStart(7);const [s,ts]=shotAt(t,ls,3);photo(c,t,8,s,ts);tint(c,'#2bff88','soft-light',0.35);letterbox(c);
 const pr=eIO(cl(u*1.2));c.save();c.strokeStyle='#2bff88';c.lineWidth=14;c.lineJoin='round';c.shadowColor='#2bff88';c.shadowBlur=30;c.beginPath();const pts=[[40,1100],[140,1000],[220,1040],[320,860],[400,900],[500,640],[580,680],[680,300]];let last;const n=pts.length-1;const pos=pr*n;for(let i=0;i<=Math.floor(pos);i++){const p=pts[i];i?c.lineTo(p[0],p[1]):c.moveTo(p[0],p[1]);last=p}const fi=Math.floor(pos);if(fi<n){const a=pts[fi],b=pts[fi+1],f=pos-fi;last=[lerp(a[0],b[0],f),lerp(a[1],b[1],f)];c.lineTo(last[0],last[1])}c.stroke();
 const ang=Math.atan2(pts[Math.min(fi+1,n)][1]-pts[Math.min(fi,n-1)][1],pts[Math.min(fi+1,n)][0]-pts[Math.min(fi,n-1)][0]);c.translate(last[0],last[1]);c.rotate(ang);c.fillStyle='#2bff88';c.beginPath();c.moveTo(40,0);c.lineTo(-20,-34);c.lineTo(-20,34);c.fill();c.restore();
 confetti(c,t,40,['#2bff88','#ffd34d','#fff'],50);
 const cnt=t<ls+BP*3?Math.floor(Math.pow(10,lerp(6,9,cl(u*1.25)))).toLocaleString('en'):'∞';
 bigText(c,cnt,W/2,350,t<ls+BP*3?64:170,'#fff','#000',0,1+0.15*kick(t),'Cx');
 wordLine(c,LINES[7],ls,t,210,76,{fills:['#fff','#fff','#ffd34d','#2bff88','#2bff88'],stroke:'#000',glow:'#2bff88',sc:(i,d)=>i===3?1.25:1});grain(c,t)}
SC.splice(0,9,rIntro,rTravel,rMoney,rMood,rPress,rDrum,rParty,rArena,rTrend);
window.ready=loadImgs();
