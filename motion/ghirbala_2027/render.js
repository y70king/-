const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const [,, dir, out, list]=process.argv;
const b=await chromium.launch({args:['--allow-file-access-from-files']});const p=await b.newPage({viewport:{width:1080,height:1920}});
p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('file://'+dir+'/index.html');await p.evaluate(async()=>{await document.fonts.load('60px Rq','الزين');await document.fonts.load('60px Ms','الزين A');await document.fonts.load('60px Cz','2027');await document.fonts.ready});
fs.mkdirSync(out,{recursive:true});
const frames=list?list.split(',').map(Number):[...Array(1005).keys()];
for(const f of frames){const d=await p.evaluate(t=>{render(t);return document.getElementById('cv').toDataURL('image/jpeg',0.92)},f/60);
fs.writeFileSync(`${out}/${String(f).padStart(4,'0')}.jpg`,Buffer.from(d.split(',')[1],'base64'))}
await b.close()})();
