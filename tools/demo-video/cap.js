// Capture the web UI at each step of the demo. Run `preflight ui --no-browser --port 8765` first.
const {chromium}=require('playwright');
const URL=process.env.PF_URL||'http://127.0.0.1:8765/';
const PDF=process.env.PF_PDF||require('path').resolve(__dirname,'../../examples/leaky-paper.pdf');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1440,height:900},deviceScaleFactor:2});
await p.goto(URL);await p.waitForTimeout(1500);
await p.screenshot({path:'s1-empty.png'});
await p.setInputFiles('#file',PDF);await p.waitForTimeout(2500);
const top=async()=>{await p.evaluate(()=>window.scrollTo(0,0));await p.waitForTimeout(300)};await top();
await p.screenshot({path:'s2-file.png'});
await p.click('#venue');await top();await p.type('#venue','iclr',{delay:60});await p.waitForTimeout(400);await top();
await p.screenshot({path:'s3-venue.png'});
await p.keyboard.press('Enter');await p.waitForTimeout(300);
await p.click('#identity');await p.waitForTimeout(300);
await p.screenshot({path:'s3b-identity.png'});
await p.click('#run');await p.waitForTimeout(4000);
await p.screenshot({path:'s4-results.png',fullPage:true});
await p.screenshot({path:'s4-view.png'});
await b.close()})();
