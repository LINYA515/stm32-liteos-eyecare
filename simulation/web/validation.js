(() => {
  const t = window.benchTerms;
  const $ = id => document.getElementById(id);
  const hex = n => n == null ? '—' : '0x' + n.toString(16).toUpperCase().padStart(8, '0');
  const btn = k => '<button type="button" id="lab-' + k + '">' + t[k] + '</button>';
  const panel = document.createElement('section');
  panel.id = 'validation';
  panel.hidden = true;
  panel.innerHTML = [
    ['CRC', 'crcTitle', 'crcHelp', ['mcuCRC', 'localCRC', 'rows', 'bytes'], ['crcRead','corrupt','download']],
    ['CAN', 'canTitle', 'canHelp', ['txNode','rxNode','count','cap'], ['listen','hot','cool','stop']],
    ['IWDG', 'wdgTitle', 'wdgHelp', ['feed','uptime','cause','reset'], ['miss']]
  ].map(([key,title,help,fields,buttons],i) =>
    '<article id="lab' + key + '"><header><small>0' + (i+1) + ' / ' + key + '</small><strong id="lab-' + key + '"></strong></header>' +
    '<h2>' + t[title] + '</h2><p>' + t[help] + '</p><dl>' +
    fields.map(k => '<dt>' + t[k] + '</dt><dd id="lab-' + k + '">—</dd>').join('') +
    '</dl><div class="lab-buttons">' + buttons.map(btn).join('') + '</div><samp id="log-' + key + '"></samp></article>'
  ).join('');
  document.querySelector('.cockpit-grid').before(panel);
  const toggle = document.createElement('button');
  toggle.id = 'btnValidation';
  toggle.textContent = t.testTab + '　CRC · CAN · IWDG';
  toggle.setAttribute('aria-controls', panel.id);
  toggle.setAttribute('aria-expanded', 'false');
  document.querySelector('.status-line').append(toggle);
  toggle.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    toggle.setAttribute('aria-expanded', String(!panel.hidden));
  });

  const log = [];
  const state = {
    crc: { stage: 'ready', rows: 0, bytes: 0 },
    can: { active: false, count: 0, frames: [] },
    wdg: { stage: 'start', resets: 0, n: null, mark: null, samples: [] }
  };
  const {crc, can, wdg} = state;
  function mark(type, data) {
    log.push([Date.now(),type,data]);
    if (log.length > 2200) log.shift();
  }
  function show(k,v,color) {
    const e = $('lab-' + k);
    if (e.textContent !== String(v)) e.textContent = String(v);
    if (color) e.style.color = 'var(--' + color + ')';
  }
  function raw(k, s) {
    $( 'log-' + k).textContent = s;
    state[k === 'IWDG' ? 'wdg' : k.toLowerCase()].last = s;
  }
  function crc32(bytes) {
    let code = 0xffffffff;
    for (let i = 0; i < Math.ceil(bytes.length / 4)*4; ++i) {
      code ^= (bytes[i] || 0) << 24;
      for (let bit = 0; bit < 8; ++bit) {
        code = (code << 1) ^ (code & 0x80000000 ? 0x04c11db7 : 0);
      }
    }
    return code >>> 0;
  }
  let lines = null, sample = null, crcTimer;
  function requestCRC() {
    clearTimeout(crcTimer);
    lines = null;
    sample = null;
    Object.assign(crc,{stage:'reading', local:null, remote:null, rows:0, bytes:0, changed:false});
    crcTimer = setTimeout(() => {
      if (crc.stage === 'reading') {
        crc.stage = 'bad';
        raw('CRC', t.crcErr);
        refresh();
      }
    }, 7500);
  }
  function verify() {
    crc.local = crc32(sample);
    crc.stage = crc.local === crc.remote && crc.rows === crc.expectedRows &&
      crc.bytes === crc.expectedBytes && !crc.changed ? 'ok' : 'bad';
    mark('CRC', { ...crc });
    raw('CRC', (crc.changed ? t.copy+' · ' : '') + hex(crc.remote) + ' ' +
      (crc.stage === 'ok' ? '=' : '≠') + ' ' + hex(crc.local));
  }
  function readCSV(pkt, fields) {
    if (pkt.line === 'CSV_BEGIN') {
      requestCRC();
      lines = [];
    } else if (pkt.line === 'CSV_END' && lines) {
      sample = new TextEncoder().encode(lines.join(''));
      crc.rows = lines.length - 1;
      crc.bytes = sample.length;
      lines = null;
    } else if (pkt.line.startsWith('[CRC]') && sample && crc.stage === 'reading') {
      clearTimeout(crcTimer);
      crc.remote = fields.crc;
      crc.expectedRows = fields.rows;
      crc.expectedBytes = fields.bytes;
      verify();
    } else if (lines) lines.push(pkt.raw);
  }
  function record(line, f) {
    if (line.startsWith('[RX]') && f.id === 0x321 && f.dlc === 4) {
      can.rx = f.event;
      can.cap = (f.event >>> 8) & 255;
      can.bright = (f.event >>> 16) & 255;
      can.count++;
      can.frames.push(f);
      if (can.frames.length > 16) can.frames.shift();
      raw('CAN', line);
      mark('RX', f);
    } else if (line.startsWith('[CAN]')) {
      can.tx = f.event;
      can.ok = f.ok;
      mark('TX', f);
    } else if (line.startsWith('[WDG]')) {
      wdg.mark = f.feeds;
      wdg.stage = f.feeds == null ? 'disabled' : 'blocked';
      wdg.since = Date.now();
      raw('IWDG', line);
      mark('WDG', f);
    } else if (line.startsWith('[FEED]')) {
      wdg.n = f.n;
      wdg.lastFeed = f.ms;
      wdg.samples.push([Date.now(),f.n]);
      if (wdg.samples.length > 50) wdg.samples.shift();
      if (wdg.stage === 'start') wdg.stage = 'healthy';
      if (wdg.stage === 'reboot' && wdg.flag && wdg.csrFlag && f.n >= 2) {
        wdg.stage = 'resumed';
        mark('resumed',f);
      }
      if (!['blocked','reboot','resumed'].includes(wdg.stage)) raw('IWDG', line);
      mark('FEED',f);
    } else if (line.startsWith('[TIMEOUT]')) {
      wdg.timeout = f.ms;
      wdg.delay = f.ms - wdg.lastFeed;
      mark('TIMEOUT', f);
    } else if (line.startsWith('[REBOOT]')) {
      if (!f.iwdg) return;
      wdg.flag = f.iwdg;
      wdg.resets++;
      wdg.stage = 'reboot';
      wdg.n = 0;
      can.active = false;
      raw('IWDG', line);
      mark('REBOOT', f);
    } else if (line.startsWith('[RESET]')) {
      wdg.csrFlag = f.iwdg;
      wdg.csr = f.csr;
      if (f.iwdg) raw('IWDG',line);
      mark('RESET', f);
    }
  }
  function refresh() {
    const live = liveTelemetryAvailable() && !sceneRun && !stoppingScene && !serverDemoActive;
    const lock = ['blocked','reboot'].includes(wdg.stage);
    const pending = crc.stage === 'reading';
    if (lock && Date.now()-wdg.since > 18500) wdg.stage = 'failed';
    show('CRC',t[{reading:'crcBusy',ready:'crcReady',ok:'goodCRC',bad:'badCRC'}[crc.stage]],
      crc.stage === 'bad' ? 'temp' : crc.stage === 'ok' ? 'teal' : 'mute');
    show('mcuCRC',hex(crc.remote));
    show('localCRC',hex(crc.local),crc.stage === 'bad' ? 'temp' : 'teal');
    show('rows',crc.rows); show('bytes',crc.bytes);
    const matched = can.tx != null && can.tx === can.rx && can.ok;
    show('CAN',!can.active ? t.off : !matched ? t.waiting : can.cap < 100 ? t.limited : t.normal,
      !can.active ? 'mute' : !matched || can.cap < 100 ? 'rust' : 'teal');
    show('txNode',hex(can.tx)); show('rxNode',hex(can.rx));
    show('count',can.count); show('cap',can.cap == null ? '—' : can.cap+'%');
    show('IWDG',t[wdg.stage],lock ? 'rust' : ['failed','disabled'].includes(wdg.stage) ? 'temp' : 'teal');
    show('feed',wdg.n ?? '—');
    show('reset',wdg.resets);
    show('cause',wdg.csrFlag ? 'IWDG' : '—');
    show('uptime',latestTelemetry ? (latestTelemetry.tick/1000).toFixed(1)+' s' : '—');
    for (const id of ['crcRead','listen','stop','miss','hot','cool']) {
      $('lab-'+id).disabled = !live || lock || pending ||
        (id === 'listen' && can.active) || (id === 'stop' && !can.active) ||
        (id === 'miss' && (can.active || !wdg.n));
    }
    $('lab-corrupt').disabled = $('lab-download').disabled = crc.stage !== 'ok';
  }
  function bind(id, fn) {
    $('lab-'+id).addEventListener('click', () => runUi(async () => { await fn(); refresh(); }));
  }
  const sim = cmd => postApi('/api/sim',{cmd:'SIM '+cmd});
  bind('crcRead', () => {requestCRC(); refresh(); return postApi('/api/console',{cmd:'EXPORT CSV'});});
  bind('corrupt', () => {
    const ix = sample.indexOf(10)+1;
    if (!ix || ix >= sample.length) return;
    sample = sample.slice();
    sample[ix] ^= 1;
    crc.changed = true;
    verify();
  });
  bind('download', () => {
    if (crc.stage !== 'ok') return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([sample], {type:'text/csv'}));
    a.download = 'EyeCare-history.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
  bind('listen', async () => {
    Object.assign(can,{count:0,rx:null,tx:null,cap:null,frames:[],active:true});
    raw('CAN', t.waiting);
    await sim('CAN 1');
  });
  bind('stop',async () => { await sim('CAN 0'); can.active=false; });
  bind('hot',() => sim('NTC 1100'));
  bind('cool',() => sim('NTC 2048'));
  bind('miss',async () => {
    wdg.flag = 0;
    wdg.csrFlag = 0;
    await sim('WDG ONCE');
  });
  function consume(pkt) {
    const line = pkt.line || '';
    const fields = Object.fromEntries([...line.matchAll(/(\w+)=(\d+)/g)].map(m=>[m[1],Number(m[2])]));
    if (pkt.type === 'console') readCSV(pkt,fields);
    if (pkt.type === 'board' || pkt.type === 'console' && line.startsWith('[RESET]')) record(line,fields);
    if (pkt.type === 'init') for (const s of pkt.board || []) {
      if (s.startsWith('[FEED]')) consume({type:'board',line:s});
    }
    if (pkt.type !== 'console' || line[0] === '[' || line === 'CSV_END') refresh();
  }
  es.addEventListener('message', e => {
    const pkt = JSON.parse(e.data);
    if (['init','console','board'].includes(pkt.type)) consume(pkt);
  });
  window.eyeLab = {state,log,hex};
  refresh();
  setInterval(refresh,250);
})();
