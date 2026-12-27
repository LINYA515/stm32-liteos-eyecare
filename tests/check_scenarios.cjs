// Run against a started local gateway, with Playwright and Microsoft Edge installed.
const {chromium} = require('playwright');
const fs=require('node:fs'), path=require('node:path');
const root=path.join(__dirname,'..'), out=path.join(root,'docs','figures'), evidence=path.join(__dirname,'results');
(async () => {
 const browser=await chromium.launch({channel:'msedge',headless:true,args:['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});
 try {
 const p=await browser.newPage({viewport:{width:1600,height:1000},deviceScaleFactor:1.5,acceptDownloads:true});
 const checks={errors:[],scenes:[],layout:[]};
 p.on('pageerror',e=>checks.errors.push(e.message));
 await p.goto('http://127.0.0.1:8765',{waitUntil:'domcontentloaded'});
 await p.waitForFunction(()=>document.getElementById('connPill').dataset.state==='live');
 await p.waitForSelector('#boardStage.annotated');
 const status=p.locator('#scenarioStatus');
 async function layout(width,height){
    await p.setViewportSize({width,height});await p.waitForTimeout(350);
    const dims=await p.evaluate(()=>({viewport:innerWidth,body:document.documentElement.scrollWidth}));
    checks.layout.push(dims);
    if(dims.body>width+2)throw Error('horizontal overflow '+JSON.stringify(dims));
 }
 await layout(390,844);
 await p.screenshot({path:path.join(out,'ui_mobile.png')});
 await layout(1600,1000);
 for (const scene of ['study','noecho','near','thermal']){
   await p.locator('[data-scenario="'+scene+'"]').click();
   await p.waitForFunction(()=>document.getElementById('btnStopScene').disabled===false);
   if(scene==='noecho'){
      await p.waitForFunction(()=>document.getElementById('distanceValidity').dataset.valid==='0',null,{timeout:14000});
      await p.waitForTimeout(755);
      if(await p.locator('#distanceValidity').getAttribute('data-valid')!=='0')throw Error('No echo lost too early');
      await p.screenshot({path:path.join(out,'ui_noecho.png')});
   }
   await p.waitForFunction(()=>document.getElementById('btnStopScene').disabled===true,null,{timeout:42000});
   const message=await status.innerText();
   console.log(scene,message);if(!message.includes('已收到各步骤匹配遥测'))throw Error(message);
   checks.scenes.push({scene,message});
 }
 await p.screenshot({path:path.join(out,'ui_session.png'),fullPage:true});
 await p.locator('#btnCsv').click();
 await p.waitForFunction(()=>document.getElementById('consolePre').textContent.includes('CSV_END'),null,{timeout:7000});
 const d=p.waitForEvent('download');await p.locator('#btnExportTelemetry').click();
 const download=await d;await download.saveAs(path.join(evidence,'web_session.csv'));
 checks.export=download.suggestedFilename();
 checks.events=await p.locator('#eventTimeline').innerText();
 fs.writeFileSync(path.join(evidence,'web_verification.json'),JSON.stringify(checks,null,2));
 if(checks.errors.length)throw Error(checks.errors.join('\n'));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
