// Backlit sand table. Input textures: R = sand thickness, G = extra light (key words, eyes)
const gl=document.getElementById('cv').getContext('webgl2',{preserveDrawingBuffer:true,antialias:false,alpha:false});
const FS=`precision highp float;uniform sampler2D A,B;uniform float t,p,hit,beat,zoom,shake;uniform vec2 dir;uniform vec3 L1,L2,L3;uniform vec2 sun;
float h(vec2 q){q=fract(q*vec2(123.34,456.21));q+=dot(q,q+45.32);return fract(q.x*q.y);}
vec2 h2(vec2 q){return vec2(h(q),h(q+17.3));}
float ns(vec2 q){vec2 i=floor(q),f=fract(q);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
void main(){
 vec2 px=vec2(gl_FragCoord.x,1920.-gl_FragCoord.y);
 vec2 P=(px-vec2(540.,880.))/zoom+vec2(540.,880.)+vec2(sin(t*83.),sin(t*97.+1.))*shake;
 vec2 cell=floor(P/2.2);vec2 r=h2(cell)-.5;
 float jump=hit*26.;vec2 Q=P+r*(5.+jump*step(.55,h(cell+3.)));vec2 uv=Q/vec2(1080.,1920.);
 float d,g=0.;float ridge=0.;
 if(p<=0.||p>=1.){vec4 a=texture2D(A,uv);d=a.r;g=a.g;}
 else{ // a hand of wind pushes the old picture off and leaves the new one behind
  float s=dot((P-vec2(540.,960.))/vec2(1080.,1920.),dir)+.5;
  float n=ns(vec2(dot(P,vec2(-dir.y,dir.x))/46.,dot(P,dir)/420.+3.))*.6+ns(vec2(dot(P,vec2(-dir.y,dir.x))/13.,dot(P,dir)/300.))*.25;
  float m=clamp((p*1.75-s-n*.32)/.34,0.,1.);
  vec4 a=vec4(0.);for(int i=0;i<5;i++)a+=texture2D(A,uv-dir*(float(i)+h(cell+float(i)))*.055*m)*.2;
  vec4 b=texture2D(B,uv+dir*(1.-m)*.05*h(cell+9.));
  float k=smoothstep(.45,1.,m);d=mix(a.r*(1.-.55*m),b.r,k);g=mix(a.g*(1.-smoothstep(0.,.3,m)),b.g,smoothstep(.75,1.,m));
  ridge=exp(-pow((m-.42)/.20,2.))*step(.001,m)*(.35+.9*n);d+=ridge*.62;}
 d=clamp(d,0.,1.25);
 // relief from soft thickness
 vec2 e=vec2(5./1080.,0.),f=vec2(0.,5./1920.);vec2 uv0=P/vec2(1080.,1920.);
 float gx=texture2D(A,uv0+e,2.5).r-texture2D(A,uv0-e,2.5).r,gy=texture2D(A,uv0+f,2.5).r-texture2D(A,uv0-f,2.5).r;if(p>0.&&p<1.){gx*=1.-p;gy*=1.-p;}
 // grains
 float g1=h(cell+1.7),g2=h(floor(P/3.7)+5.),big=ns(P/9.)*.5+ns(P/31.)*.5;
 float th=d*(.80+.42*big)+.0;float cov=clamp(th*1.15+(g1-.5)*(.16+.55*th*(1.-th*.55)),0.,1.3);
 float dustg=step(.994-.03*th,g2)*.26;cov+=dustg*(1.-th);
 float T=exp(-cov*3.9);
 float rad=length((P-sun)/vec2(1080.,1500.));float table=mix(1.42,.66,smoothstep(.10,1.0,rad));table*=1.+.05*beat+.55*hit;
 vec3 col=mix(L3,L2,smoothstep(0.,.32,T));col=mix(col,L1,smoothstep(.24,.92,T));col*=table;
 // dark sand still catches a little raking light
 vec3 body=L2*(.055+.10*g1*g1+.05*big);col+=body*smoothstep(.45,1.,d)*(1.+3.2*clamp(-gx*.7-gy,-.25,1.))*.8;
 col+=mix(L1,vec3(1.),.55)*g*(.55+.12*beat);
 col*=1.-.38*smoothstep(.62,1.2,length((px-vec2(540.,960.))/vec2(760.,1180.)));
 col=mix(col,vec3(1.,.985,.95),smoothstep(.85,1.5,max(col.r,col.b))*.45);col=pow(clamp(col,0.,1.),vec3(.94));gl_FragColor=vec4(col+(h(px+fract(t)*91.)-.5)*.018,1.);}`;
const VS='attribute vec2 q;void main(){gl_Position=vec4(q,0.,1.);}';
const sh=(ty,s)=>{const o=gl.createShader(ty);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(o));return o};
const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,VS));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.bindAttribLocation(pr,0,'q');gl.linkProgram(pr);gl.useProgram(pr);
gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
const TX=[0,1].map(i=>{const x=gl.createTexture();gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,x);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);return x});
const U={};['A','B','t','p','hit','beat','zoom','shake','dir','L1','L2','L3','sun'].forEach(n=>U[n]=gl.getUniformLocation(pr,n));
function up(i,c){gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,TX[i]);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);gl.generateMipmap(gl.TEXTURE_2D)}
function shade(o){up(0,o.A);if(o.B)up(1,o.B);gl.uniform1i(U.A,0);gl.uniform1i(U.B,o.B?1:0);for(const k of['t','p','hit','beat','zoom','shake'])gl.uniform1f(U[k],o[k]||0);gl.uniform2fv(U.dir,o.dir);gl.uniform2fv(U.sun,o.sun);gl.uniform3fv(U.L1,o.L[0]);gl.uniform3fv(U.L2,o.L[1]);gl.uniform3fv(U.L3,o.L[2]);gl.viewport(0,0,1080,1920);gl.drawArrays(gl.TRIANGLES,0,3)}
