const {chromium}=require("playwright");
const path=require("path"),fs=require("fs");
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true,args:['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});
 try{
  const p=await browser.newPage({viewport:{width:1600,height:1000}});
  await p.goto('http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});
  await p.waitForSelector('#connPill[data-state="live"]');
  await p.waitForSelector('#boardStage.annotated');
  await p.locator('#btnDemo').click();
  await p.waitForSelector('#demoBanner:not(.hidden)');
  const start=Date.now(), phases=new Set(),seen={};
  while(Date.now()-start<80000){
   const r=await p.request.get('http://127.0.0.1:8765/api/state');
   const s=await r.json(), t=s.tel;
   if(!s.banner.active)break;
   phases.add(s.banner.chapter);
   if(t.near===1)seen.near=true;
   if(t.stby===1 && t.bright<=10)seen.standby=true;
   if(t.tfault===1 && t.fan===0)seen.fault=true;
   if(t.pomo==='BREAK')seen.break=true;
   if(t.distok===0&&!seen.echo){
    seen.echo=true;
    await p.waitForTimeout(770);
    if ((await (await p.request.get('http://127.0.0.1:8765/api/state')).json()).tel.distok!==0) throw Error('echo loss ended early');
   }
   await p.waitForTimeout(160);
  }
  await p.waitForTimeout(1600);
  const s=await (await p.request.get('http://127.0.0.1:8765/api/state')).json();
  const evidence={phases:[...phases],seen,finished:!s.banner.active,history:s.console.includes('CSV_END'),end:s.tel};
  console.log(JSON.stringify(evidence));
  fs.writeFileSync(path.join(__dirname,'results/demo_verification.json'),JSON.stringify(evidence,null,2));
  if(Object.keys(seen).length!==5||!evidence.finished||!evidence.history||s.tel.distok!==1||s.tel.spd!==1||s.tel.tfault!==0)throw Error('incomplete demo');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
