// node thr_r.js <dir> <out> fps worker workers | node thr_r.js <dir> <out> at t1,t2,...
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const [,,dir,out,a3,a4,a5]=process.argv;const b=await chromium.launch({args:['--allow-file-access-from-files','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const p=await b.newPage({viewport:{width:1080,height:1920}});
let bad=0;p.on('pageerror',e=>{bad=1;console.log('ERR',e.message)});
await p.goto('file://'+dir+'/index.html');await p.evaluate(async()=>{await document.fonts.load('60px Am','روح');await document.fonts.ready});if(bad)process.exit(1);
fs.mkdirSync(out,{recursive:true});const jobs=[];if(a3==='at')a4.split(',').forEach(s=>jobs.push([+s,`${(+s).toFixed(2).padStart(5,'0')}.jpg`]));else{const f=+a3,n=Math.round(51.1333*f);for(let i=+a4;i<n;i+=+a5)jobs.push([i/f,String(i).padStart(5,'0')+'.jpg'])}
const t0=Date.now();for(const[t,n] of jobs){if(a3!=='at'&&fs.existsSync(`${out}/${n}`))continue;const d=await p.evaluate(async t=>{await render(t);return document.getElementById('cv').toDataURL('image/jpeg',.93)},t);fs.writeFileSync(`${out}/${n}.tmp`,Buffer.from(d.split(',')[1],'base64'));fs.renameSync(`${out}/${n}.tmp`,`${out}/${n}`)}
console.log('ms/frame',((Date.now()-t0)/jobs.length)|0);await b.close()})();
