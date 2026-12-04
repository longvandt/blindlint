const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:720},deviceScaleFactor:1});
await p.goto('file://'+__dirname+'/video.html');await p.waitForTimeout(500);
const total=await p.evaluate(()=>window.TOTAL);const fps=+process.argv[2]||30;const only=process.argv[3];
fs.mkdirSync('frames',{recursive:true});
if(only){for(const t of only.split(',')){await p.evaluate(t=>render(t),+t);await p.screenshot({path:`peek-${t}.png`});}await b.close();return}
const n=Math.ceil(total*fps);for(let i=0;i<n;i++){await p.evaluate(t=>render(t),i/fps);await p.screenshot({path:`frames/f${String(i).padStart(5,'0')}.png`});}
console.log('frames',n,'total',total);await b.close()})();
