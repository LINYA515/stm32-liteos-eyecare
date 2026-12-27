// Run with the gateway on port 8765 and the enhanced AXF loaded.
const {chromium}=require('playwright');
const fs=require('node:fs'), path=require('node:path');
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true,args:['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});
 try {
   const p=await browser.newPage({viewport:{width:1600,height:1000},deviceScaleFactor:1.5});
   const checks={errors:[],steps:[],layout:[]};
   p.on('pageerror',e=>checks.errors.push(e.message));
   await p.goto('http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});
   await p.waitForSelector('#connPill[data-state="live"]');
   await p.waitForSelector('#boardStage.annotated');
   await p.locator('[data-sim="SIM LUX 80"]').click();
   for(const [code,cap,output] of [[2048,100,70],[1350,100,70],[1100,40,40],[1350,40,40],[4095,10,10],[2048,100,70]]){
     await p.locator('[data-sim="SIM NTC '+code+'"]').click();
     await p.waitForFunction(([code,text])=>document.querySelector('#lblNtc').textContent===String(code) &&
       document.querySelector('#ntcOutput').textContent===text,[code,'上限 '+cap+'% · 输出 '+output+'%'],{timeout:9000});
     const display=await p.locator('#ntcOutput').textContent();
     checks.steps.push({code,display}); console.log(code,display);
     if(code===1350 && cap===40){
       await p.locator('#sldNtc').evaluate(el=>el.scrollIntoView({block:'center'}));
       await p.waitForTimeout(420);
       await p.screenshot({path:path.join(__dirname,'../docs/figures/ui_ntc.png')});
     }
   }
   for (const width of [1600,390]){
     await p.setViewportSize({width,height:900});
     await p.waitForTimeout(300);
     const body=await p.evaluate(()=>document.documentElement.scrollWidth);
     if(body>width+2)throw Error('horizontal overflow');
     checks.layout.push({width,body});
   }
   if(checks.errors.length)throw Error(checks.errors.join('\n'));
   fs.writeFileSync(path.join(__dirname,'results/ntc_web.json'),JSON.stringify(checks,null,2));
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
