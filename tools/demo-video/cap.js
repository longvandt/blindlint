// capture UI states for README + video
const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:800},deviceScaleFactor:2});
await p.goto('http://127.0.0.1:8765/');await p.waitForTimeout(800);
await p.screenshot({path:'s1-empty.png'});
await p.setInputFiles('#file','/home/user/paper-preflight/examples/leaky-paper.pdf');await p.waitForTimeout(400);
await p.screenshot({path:'s2-file.png'});
await p.click('#venue');await p.type('#venue','iclr',{delay:60});await p.waitForTimeout(300);
await p.screenshot({path:'s3-venue.png'});
await p.keyboard.press('Enter');await p.waitForTimeout(200);
await p.click('#run');await p.waitForTimeout(2500);
await p.screenshot({path:'s4-results.png',fullPage:true});
await b.close()})();
