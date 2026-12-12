// Capture the web UI at each step of the demo, from the in-browser demo site:
//   python -m blindlint.web /tmp/site && (cd /tmp/site && python -m http.server 8000) &
// Reference lookups are real; they go through Playwright (so a proxy or missing CORS headers can't block them) and
// are slowed down a little so the "Checking references" state is visible. Boxes for scenes.js go to boxes.json.
const {chromium}=require('playwright');
const fs=require('fs');
const URL=process.env.PF_URL||'http://127.0.0.1:8000/';
const SLOW=+(process.env.PF_SLOW||1500);
(async()=>{const b=await chromium.launch(process.env.HTTPS_PROXY?{proxy:{server:process.env.HTTPS_PROXY,bypass:'localhost,127.0.0.1'}}:{});
const p=await b.newPage({viewport:{width:1440,height:900},deviceScaleFactor:2});
await p.route(u=>!/^https?:\/\/(localhost|127\.0\.0\.1)|cdn\.jsdelivr/.test(u.href),async r=>{
  let res;try{res=await r.fetch();}catch(e){return r.abort();}
  await new Promise(x=>setTimeout(x,SLOW));
  r.fulfill({response:res,headers:{...res.headers(),'access-control-allow-origin':'*'}});
});
const top=async()=>{await p.evaluate(()=>window.scrollTo(0,0));await p.waitForTimeout(300)};
const box=async s=>{const e=await p.$(s);if(!e)return null;const r=await e.boundingBox();const y=await p.evaluate(()=>scrollY);
  return [r.x,r.y+y,r.width,r.height].map(v=>Math.round(v*2))};
const boxes={};
await p.goto(URL);
await p.waitForFunction(()=>/Ready|Add your/.test(document.querySelector('#status').textContent),null,{timeout:180000});
await p.screenshot({path:'s1-empty.png'});
await p.click('#sample');await p.waitForSelector('#drop.has-file');await p.waitForTimeout(800);await top();
await p.screenshot({path:'s2-file.png'});
boxes.drop=await box('#drop');boxes.refs=await box('#step-online');boxes.run=await box('.go');
await p.click('#venue');await top();await p.type('#venue','iclr',{delay:60});await p.waitForTimeout(400);await top();
await p.screenshot({path:'s3-venue.png'});
boxes.venue=await box('#step-venue');
await p.keyboard.press('Enter');await p.waitForTimeout(800);await top();
await p.click('#step-you button.help');await p.waitForTimeout(700);
await p.screenshot({path:'s3b-help.png'});
boxes.drawer=await box('#drawer');
await p.keyboard.press('Escape');await p.waitForTimeout(500);
await p.click('#run');
await p.waitForFunction(()=>/of/.test((document.querySelector('#pendingChip')||{}).textContent||''),null,{timeout:120000});
await p.evaluate(()=>document.querySelector('#results').scrollIntoView());await p.waitForTimeout(400);
await p.screenshot({path:'s4-running.png'});
const y=await p.evaluate(()=>scrollY);
boxes.chip=await box('#pendingChip');boxes.scoreRunning=await box('.score');boxes.runningScroll=Math.round(y*2);
await p.waitForSelector('.share',{timeout:300000});await p.waitForTimeout(500);await top();
await p.screenshot({path:'s5-results.png',fullPage:true});
boxes.score=await box('.score .scorehead');boxes.share=await box('.share');boxes.findings=await box('.score + .card');boxes.copy=await box('#copyAI');
await (await p.$('.score')).screenshot({path:'report.png'});
boxes.dtLink=await box('.dt-switch');
// a thesis: detected from its title page, so only the references are checked
await p.setViewportSize({width:820,height:900});await top();await p.setInputFiles('#file',require('path').resolve(__dirname,'../../examples/sample-thesis.pdf'));
await p.waitForTimeout(800);await p.click('#run');
await p.waitForSelector('.doctype',{timeout:120000});await p.waitForSelector('.share',{timeout:300000});await p.waitForTimeout(500);await top();
await p.screenshot({path:'s6-thesis.png',fullPage:true});
boxes.doctype=await box('.doctype');boxes.thesisFindings=await box('.doctype + .card');
await (await p.$('#results')).screenshot({path:'thesis.png'});await p.setViewportSize({width:1440,height:900});
fs.writeFileSync('boxes.json',JSON.stringify(boxes,null,1));console.log(JSON.stringify(boxes));
await b.close()})();
