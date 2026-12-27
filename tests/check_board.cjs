// Run against a freshly started local Renode gateway.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');

(async () => {
  const browser = await chromium.launch({channel:'msedge', headless:true,
    args:['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});
  try {
    const page = await browser.newPage({viewport:{width:1600,height:1000}});
    const errors = [], commands = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => {
      if (r.url().endsWith('/api/sim')) commands.push(r.postDataJSON().cmd);
    });
    await page.goto('http://127.0.0.1:8765/', {waitUntil:'domcontentloaded'});
    const wait = fn => page.waitForFunction(fn, null, {timeout:12000});
    await wait(() => latestTelemetry?.distok === 1 && latestTelemetry.mode === 0);
    await page.click('[data-view="top"]');
    await page.waitForSelector('#boardStage.annotated');
    const rect = await page.locator('#pcb').boundingBox();
    // Top view, at this viewport the vertical dimension fits 125 mm plus margins.
    const scale = (rect.height - 18) / 125;
    const at = (x,z) => [rect.x+rect.width/2+(x-96)*scale, rect.y+rect.height/2+(z-60)*scale];
    const click = (x,z) => page.mouse.click(...at(x,z));
    async function drag(x,z,dx) {
      const [u,v] = at(x,z);
      await page.mouse.move(u,v);
      await page.mouse.down();
      await page.mouse.move(u+dx,v,{steps:6});
      await page.mouse.up();
    }
    await click(18.5,102);
    await wait(() => latestTelemetry.mode === 1);
    await drag(48,78,72);
    await wait(() => latestTelemetry.pot >= 78 && latestTelemetry.bright >= 77);
    await click(18.5,102);
    await wait(() => latestTelemetry.mode === 0);
    await click(32.5,102);
    await wait(() => latestTelemetry.pomo === 'FOCUS');
    await click(46.5,102);
    await wait(() => latestTelemetry.page === 1);
    await click(60.5,102);
    await wait(() => latestTelemetry.ct === 1);
    assert.deepEqual(commands.filter(s => s.startsWith('SIM KEY')), [1,1,2,3,4].map(n=>'SIM KEY '+n));
    console.log('Four keys and RV1 confirmed');
    await drag(23,84,-90);
    await wait(() => latestTelemetry.lux < 100);
    await drag(113,114,-115);
    await wait(() => latestTelemetry.distok === 0 && document.querySelector('[data-part="US1"] strong').textContent === '无回波');
    await page.click('#partAction');
    await wait(() => latestTelemetry.distok === 1 && latestTelemetry.dist === 55);
    await drag(7.5,58,66);
    await wait(() => latestTelemetry.fan && document.querySelector('[data-part="M1"] strong').textContent === '运行');
    await page.click('[data-sim="SIM TFAULT 2"]');
    await wait(() => latestTelemetry.tfault && !latestTelemetry.fan && document.querySelector('[data-part="M1"] strong').textContent === '保护停机');
    await click(158,49);
    await page.click('#partAction');
    await wait(() => !latestTelemetry.tfault && !latestTelemetry.fan && latestTelemetry.temp === 254);
    console.log('R1, US1, U4, fan and fault recovery confirmed');
    const count = commands.length;
    await drag(18.5,102,75);
    await page.waitForSelector('#boardStage:not(.annotated)');
    assert.equal(commands.length,count);
    await page.click('#resetView');
    await page.waitForSelector('#boardStage.annotated');
    await page.click('[data-view="meters"]');
    assert.ok(!await page.locator('#pcb').isVisible() && await page.locator('#oledCanvas').isVisible());
    await page.click('[data-view="angle"]');
    await page.evaluate(() => es.close());
    const tick = await page.evaluate(() => {
      const before = latestTelemetry.tick;
      es.onmessage({data:JSON.stringify({type:'tel',data:{tick:before+1}})});
      return [before,latestTelemetry.tick];
    });
    assert.equal(tick[0],tick[1]);
    await page.waitForSelector('#freeze');
    assert.equal(await page.locator('#connPill').getAttribute('data-state'),'stale');
    assert.equal(await page.locator('.hw-key:enabled, .sensor button:enabled, .sensor input:enabled').count(),0);
    await page.addInitScript(() => {
      const context = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function(type,...opts) {
        return type === 'webgl2' ? null : context.call(this,type,...opts);
      };
    });
    await page.reload({waitUntil:'domcontentloaded'});
    await page.waitForSelector('#connPill[data-state=live]');
    assert.ok(!await page.locator('#pcb').isVisible() && await page.locator('#oledCanvas').isVisible());
    await page.click('[data-key="3"]');
    await wait(() => latestTelemetry.page === 2);
    assert.deepEqual(errors,[]);
    console.log('Orbit, meters, stale state and non-WebGL recovery confirmed');
  } finally {
    await browser.close();
  }
})().catch(e => {console.error(e); process.exitCode=1;});
