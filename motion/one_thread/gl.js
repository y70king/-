// WebGL surfaces: mode 0 silk backdrop, mode 1 veil with face opening (alpha), mode 2 gilded fruit (alpha)
const glc=document.createElement('canvas');glc.width=720;glc.height=1280;
const gl=glc.getContext('webgl',{alpha:true,premultipliedAlpha:true,preserveDrawingBuffer:true,antialias:false});
const FS=`precision highp float;
uniform vec2 res;uniform float t;uniform int mode;uniform vec3 colA,colB;uniform float lift;
uniform vec4 opn;uniform float dew;uniform float peel,crack,spin;
float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*ns(p);p=p*2.03+7.1;a*=.5;}return s;}
float cloth(vec2 p){p.x+=.35*p.y;float w=ns(p*vec2(1.1,.7)+vec2(t*.05,-t*.035));float w2=ns(p*vec2(2.3,1.1)+vec2(9.-t*.04,t*.05));
 return .60*sin(p.x*4.2+w*6.5)+.26*sin(p.x*9.5+w2*7.+w*3.)+.07*sin(p.x*21.+w2*9.);}
vec3 satin(vec3 n,vec3 base,vec3 sheen,float g){vec3 l=normalize(vec3(-.45,-.55,.7)),l2=normalize(vec3(.7,.35,.45)),v=vec3(0,0,1);
 float d=max(dot(n,l),0.),d2=max(dot(n,l2),0.);float s=pow(max(dot(n,normalize(l+v)),0.),g),s2=pow(max(dot(n,normalize(l2+v)),0.),g*.7);
 return base*(.10+.75*d*d+.25*d2)+sheen*(s*.55+s2*.22);}
void main(){
 vec2 fc=vec2(gl_FragCoord.x,res.y-gl_FragCoord.y);vec2 uv=fc/res;
 if(mode==0){vec2 p=vec2(uv.x,uv.y*1.7778)*1.15;float e=.004;float a=cloth(p),b=cloth(p+vec2(e,0)),c=cloth(p+vec2(0,e));
  vec3 n=normalize(vec3(-(b-a)/e*.16,-(c-a)/e*.16,1.));vec3 col=satin(n,colA,colB,14.)*(.75+.25*a)*lift;
  float vg=smoothstep(1.05,.2,length((uv-vec2(.5,.42))*vec2(1.1,.95)));gl_FragColor=vec4(col*(.25+.75*vg),1.);return;}
 if(mode==1){ // opn = cx,cy,rx,ry in 1080x1920 px
  vec2 P=uv*vec2(1080.,1920.);float qy=(P.y-opn.y)/opn.w;float k=1.-.22*clamp(qy,-1.6,1.6);vec2 q=vec2((P.x-opn.x)/(opn.z*k),qy);
  float r=length(q);float d=(r-1.)*min(opn.z,opn.w);float an=atan(q.x,-q.y);
  if(d<-3.){gl_FragColor=vec4(0.);return;}
  float D=d/1000.;
  #define VH(DD,AA) (sin((DD)*30.+4.5*ns(vec2(sin(AA),-cos(AA))*1.5+vec2(5.,(DD)*2.5+t*.05))+1.5*sin((AA)*2.+t*.2))*.55+.25*sin((DD)*62.+7.*ns(vec2(sin(AA),-cos(AA))*2.6+vec2(20.,(DD)*4.-t*.04)))+.10*sin((DD)*120.+(AA)*3.))
  float e=.003;float a0=VH(D,an),a1=VH(D+e,an),a2=VH(D,an+e*4.);
  vec2 rad=normalize(q+1e-4),tan2=vec2(-rad.y,rad.x);vec2 g=rad*(a1-a0)/e*.022+tan2*(a2-a0)/(e*4.)*.12;
  vec3 n=normalize(vec3(-g.x,-g.y,1.));vec3 col=satin(n,colA,colB,18.)*lift;
  col*=.55+.45*smoothstep(0.,60.,d);                       // hem turns under
  col*=1.-.55*smoothstep(250.,900.,d);
  // embroidered band
  float band=smoothstep(16.,20.,d)*smoothstep(66.,62.,d);float s=an*64./6.2831853;float cx=abs(fract(s)-.5);float cy=abs((d-41.)/46.);
  float dia=smoothstep(.03,.0,abs(cx+cy-.36)-.025)+smoothstep(.03,.0,cx+cy-.13);float ln=smoothstep(2.,.5,abs(d-19.))+smoothstep(2.,.5,abs(d-63.));
  float gd=clamp(dia*band+ln,0.,1.);vec3 gold=vec3(.86,.62,.27)*(.35+.9*pow(max(dot(n,normalize(vec3(-.4,-.5,.9))),0.),3.));
  col=mix(col,gold*lift*1.1,gd*.85);
  // dew
  if(dew>0.){vec2 c=P/80.;vec2 id=floor(c);float rr=h1(id+3.7);if(rr<dew*.42&&d>76.){vec2 o=vec2(h1(id+1.3),h1(id+8.1))*.5+.25;float rad2=.06+.13*h1(id+5.);vec2 w=(fract(c)-o)/rad2;float m=length(w);
    if(m<1.){vec3 dn=normalize(vec3(w,sqrt(1.-m*m)));col=col*1.5+vec3(.05)*dn.y+vec3(1.,.93,.82)*(pow(max(dot(dn,normalize(vec3(-.5,-.6,.65))),0.),40.)*1.4+.35*pow(clamp(dn.y,0.,1.),4.)*(.5+.5*m));}
    else col*=1.-.35*smoothstep(1.5,1.,length(w-vec2(.1,.25)));}}
  float al=smoothstep(-2.,1.,d);gl_FragColor=vec4(col*al,al);return;}
 // fruit
 vec2 p=(uv*720.-360.)/330.;float r=length(p);if(r>1.){gl_FragColor=vec4(0.);return;}
 vec3 n=vec3(p,sqrt(max(0.,1.-r*r)));float lon=atan(n.x,n.z)+spin;float lat=asin(clamp(n.y,-1.,1.));
 float nn=fb(vec2(lon*2.2+4.,lat*2.2));float st=sin(lon*9.+2.2*(ns(vec2(lon*4.+20.,lat*7.))-.5)+.8*(ns(vec2(lon*9.+30.,lat*16.))-.5));
 vec3 rind=mix(vec3(.10,.15,.035),vec3(.60,.50,.13),smoothstep(-.75,-.1,st));rind*=.75+.5*ns(vec2(lon*30.,lat*30.));
 float edge=peel*1.25-.12;float m=smoothstep(edge-.02,edge+.02,fb(vec2(lon*2.+1.,lat*2.4+3.))*.9+(.5+.5*n.y)*.25-.02);if(peel<=0.)m=1.;if(peel>=1.)m=0.;
 float rim=smoothstep(.07,.0,abs(fb(vec2(lon*2.+1.,lat*2.4+3.))*.9+(.5+.5*n.y)*.25-.02-edge))*step(.001,peel)*step(peel,.999);
 vec3 nb=normalize(n+.09*vec3(ns(vec2(lon,lat)*16.)-.5,ns(vec2(lon,lat)*16.+9.)-.5,0.));
 vec3 l=normalize(vec3(-.5,-.65,.62));float dif=max(dot(nb,l),0.);float sp=pow(max(dot(nb,normalize(l+vec3(0,0,1))),0.),mix(26.,50.,m));
 float env=.5+.5*sin(nb.y*7.+nb.x*3.+1.);vec3 gold=vec3(.62,.40,.13)*(.12+.8*dif)+vec3(1.,.80,.42)*(.38*env*env*(.3+dif))+vec3(1.,.93,.75)*sp;
 vec3 rc=rind*(.12+1.25*dif)+vec3(.8,.85,.6)*sp*.28;vec3 col=mix(rc,gold,m)+vec3(1.,.75,.3)*rim*.35*(.2+dif);
 col+=vec3(.75,.48,.2)*pow(1.-n.z,3.)*.35*max(0.,.4+p.x*.7+p.y*.3);
 if(crack>0.){float path=(ns(vec2(p.y*5.+2.,1.))-.5)*.34+(ns(vec2(p.y*16.,5.))-.5)*.12;float wd=crack*.15*smoothstep(1.02,.1,abs(p.y+.05)/(.25+.72*crack));float dd=abs(p.x-path)-wd;
  if(wd>.002){float in1=smoothstep(.012,-.012,dd);vec3 fl=mix(vec3(.34,.27,.12),vec3(.008,.004,.004),smoothstep(-.004,-.035,dd))*(.6+.9*ns(p*26.));col=mix(col,fl,in1);col+=vec3(.55,.42,.2)*smoothstep(.02,.0,abs(dd))*.5*dif;}}
 col*=1.-.5*smoothstep(.75,1.,r);float al=smoothstep(1.,.992,r);gl_FragColor=vec4(col*al,al);
}`;
const sh=(ty,s)=>{const o=gl.createShader(ty);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(o));return o};
const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}'));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);gl.useProgram(pr);
gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.bindAttribLocation(pr,0,'p');gl.vertexAttribPointer(gl.getAttribLocation(pr,'p'),2,gl.FLOAT,false,0,0);
const U={};['res','t','mode','colA','colB','lift','opn','dew','peel','crack','spin'].forEach(n=>U[n]=gl.getUniformLocation(pr,n));
// returns {canvas, sx,sy,sw,sh}: rendered area sits in the bottom-left of the GL canvas
function glDraw(mode,w,h,o){gl.viewport(0,0,w,h);gl.enable(gl.SCISSOR_TEST);gl.scissor(0,0,w,h);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);
 gl.uniform2f(U.res,w,h);gl.uniform1f(U.t,o.t||0);gl.uniform1i(U.mode,mode);gl.uniform3fv(U.colA,o.a||[0,0,0]);gl.uniform3fv(U.colB,o.b||[0,0,0]);gl.uniform1f(U.lift,o.lift??1);
 gl.uniform4fv(U.opn,o.opn||[0,0,1,1]);gl.uniform1f(U.dew,o.dew||0);gl.uniform1f(U.peel,o.peel||0);gl.uniform1f(U.crack,o.crack||0);gl.uniform1f(U.spin,o.spin||0);gl.drawArrays(gl.TRIANGLES,0,3);return[glc,0,1280-h,w,h]}
