const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const {createHash} = require('node:crypto');
const sha = data => createHash('sha256').update(data).digest('hex');
const root = path.resolve(__dirname, '..');
const base = 'http://127.0.0.1:8765';
const delay = ms => new Promise(r=>setTimeout(r,ms));
(async () => {
  const browser = await chromium.launch({headless:true, channel:'msedge',
    args:['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});
  const page = await browser.newPage({viewport:{width:1600,height:1000}});
  const res = {axf_sha256:sha(fs.readFileSync(path.join(root,'firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf'))),
    errors:[], crc:[], frames:[], wdg:[]};
  const click = id=>page.locator('#lab-'+id).click({timeout:5000});
  const until = (fn, timeout=9000)=>page.waitForFunction(fn,null,{timeout});
  const state = ()=>page.evaluate(()=>window.eyeLab.state);
  page.on('pageerror',e=>res.errors.push(e.message));
  try {
    await page.goto(base,{waitUntil:'domcontentloaded'});
    await until(()=>liveTelemetryAvailable() && !!window.eyeLab && eyeLab.state.wdg.n>=3,16000);
    await page.locator('#btnValidation').click();
    await page.locator('[data-sim="SIM LUX 80"]').click();
    await until(()=>latestTelemetry.bright===70 && latestTelemetry.ntc===2048);
    await delay(2500);
    for(const [button,expected] of [['crcRead','ok'],['corrupt','bad'],['crcRead','ok']]) {
      await click(button);
      await until(()=>['ok','bad'].includes(eyeLab.state.crc.stage));
      const q=(await state()).crc;
      const entry=await page.evaluate(()=>eyeLab.log.findLast(e=>e[1]==='CRC')[2]);
      assert.deepEqual(entry,q);
      assert.equal(entry.last,await page.locator('#log-CRC').textContent());
      q.download=await page.locator('#lab-download').isEnabled();
      console.log('CRC',q);
      assert.equal(q.stage,expected);
      assert.equal(q.download,expected==='ok');
      assert(q.rows>0 && q.bytes>0 && q.bytes===q.expectedBytes);
      assert.equal(q.local===q.remote,expected==='ok');
      res.crc.push(q);
    }
    assert.equal(res.crc[0].bytes,res.crc[1].bytes);
    assert.equal(res.crc[0].remote,res.crc[1].remote);
    const download=page.waitForEvent('download',{timeout:4000});
    await click('download');
    const data=fs.readFileSync(await (await download).path());
    assert.equal(data.length,res.crc.at(-1).bytes);
    res.csv_sha256=sha(data);
    for(const [button,cap] of [['listen',100],['hot',40],['cool',100]]) {
      let old=(await state()).can.count;
      await click(button);
      await page.waitForFunction(([old,cap])=>{
        const q=eyeLab.state.can;
        return q.count>old && q.ok && q.tx===q.rx && q.cap===cap && q.bright===(cap===40?40:70);
      },[old,cap],{timeout:6500});
      const {count,tx,rx,cap:limit,bright,frames}= (await state()).can;
      const frame=frames.at(-1);
      assert.equal(frame.id,801); assert.equal(frame.dlc,4);
      res.frames.push({count,tx,rx,cap:limit,bright,frame});
      console.log('CAN',res.frames.at(-1));
    }
    await click('stop');
    const tick=await page.evaluate(()=>latestTelemetry.tick);
    await click('miss');
    await until(()=>eyeLab.state.wdg.stage==='blocked',3300);
    await delay(1100);
    const stalled=(await state()).wdg.n;
    await delay(2200);
    assert.equal((await state()).wdg.n,stalled);
    await until(()=>eyeLab.state.wdg.stage==='resumed',14500);
    await page.waitForFunction(before=>latestTelemetry.tick<before &&
      latestTelemetry.bright===70 && latestTelemetry.distok===1,tick,{timeout:9000});
    const wdg=(await state()).wdg;
    const log=await page.evaluate(()=>eyeLab.log);
    const tickAfter=await page.evaluate(()=>latestTelemetry.tick);
    assert(wdg.csrFlag===1 && wdg.flag===1 && (wdg.csr & (1<<29)) && tickAfter<tick);
    const at=log.findIndex(e=>e[1]==='WDG');
    const timeout=log.findIndex(e=>e[1]==='TIMEOUT');
    const reboot=log.findIndex(e=>e[1]==='REBOOT');
    assert(at>=0 && timeout>at && reboot>=timeout);
    const last=log.slice(0,timeout).findLast(e=>e[1]==='FEED');
    const ms=log[timeout][2].ms-last[2].ms;
    assert(ms>6000 && ms<6800);
    res.wdg={tick, tickAfter, stalled, timeoutMs:ms, csr:wdg.csr,
      log:log.slice(Math.max(0,at-2)).map(([t,k,o])=>[t-log[at][0],k,o])};
    console.log('IWDG',ms,tick,tickAfter,wdg.csr);
    assert.deepEqual(res.errors,[]);
    for (const width of [390,920,1600]) {
      await page.setViewportSize({width,height:1000}); await delay(240);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    }
    await page.locator('#validation').screenshot({path:path.join(root,'docs/figures/ui_validation.png')});
    fs.writeFileSync(path.join(__dirname,'results/validation.json'),JSON.stringify(res,null,2)+'\n');
  } catch(e) {
    console.log(await state().catch(()=>null));
    console.log(await page.evaluate(()=>window.eyeLab?.log.slice(-9)));
    throw e;
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
