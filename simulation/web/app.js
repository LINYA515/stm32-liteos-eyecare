const boardView = window.mountStudyBoard?.();
const TASK_NAMES = [
  'Task_Light (1.5K)',
  'Task_Temp  (1.5K)',
  'Task_Post  (1.5K)',
  'Task_Pomo  (1.5K)',
  'Task_UI    (2.0K)',
  'Task_Comm  (2.5K)'
];

const ledsWrap = document.getElementById('ledsWrap');
for (let i = 0; i < 8; i++) {
  const d = document.createElement('div');
  d.className = 'led-dot';
  d.title = `PF${i}`;
  ledsWrap.appendChild(d);
}

const tasksBars = document.getElementById('tasksBars');
TASK_NAMES.forEach((name, idx) => {
  const row = document.createElement('div');
  row.className = 't-row';
  row.innerHTML = `
    <div class="t-lbl"><span>${name}</span><span id="stkVal${idx}">--</span></div>
    <div class="t-track"><div class="t-fill" id="stkBar${idx}" style="width:0%"></div></div>
  `;
  tasksBars.appendChild(row);
});

let audioCtx = null;
let audioOsc = null;
let audioGain = null;
let audioEnabled = false;

function setBuzzerAudio(freq) {
  if (!audioEnabled || !audioCtx) freq = 0;
  if (freq >= 100) {
    if (!audioOsc) {
      audioOsc = audioCtx.createOscillator();
      audioGain = audioCtx.createGain();
      audioOsc.type = 'square';
      audioGain.gain.value = 0.04;
      audioOsc.connect(audioGain);
      audioGain.connect(audioCtx.destination);
      audioOsc.start();
    }
    audioOsc.frequency.setValueAtTime(freq, audioCtx.currentTime);
  } else if (audioOsc) {
    audioOsc.stop();
    audioOsc.disconnect();
    audioOsc = null;
  }
}

document.getElementById('btnAudio').addEventListener('click', () => {
  audioEnabled = !audioEnabled;
  if (audioEnabled && !audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  }
  if (!audioEnabled) setBuzzerAudio(0);
  else if (latestTelemetry && liveTelemetryAvailable()) setBuzzerAudio(latestTelemetry.buzz || 0);
  const audioButton = document.getElementById('btnAudio');
  audioButton.setAttribute('aria-pressed', String(audioEnabled));
  audioButton.querySelector('span').textContent = audioEnabled ? '音效开' : '音效关';
});

async function postApi(url, payload) {
  const abort = new AbortController();
  const timeout = setTimeout(() => abort.abort(), 8000);
  try {
    const response = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload), signal: abort.signal
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    addEvent('request', payload.cmd || '演示 ' + payload.action);
  } catch (error) {
    addEvent('error', `请求未完成：${payload.cmd || payload.action} · ${error.message}`);
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

let latestTelemetry = null;
let previousTelemetry = null;
let lastLiveAt = 0;
let streamConnected = false;
let snapshotFrozen = false;
let sceneRun = null;
let stoppingScene = false;
let telemetryRows = [];
let captureStartedAt = new Date();
let captureSegment = 1;
let captureLimitAnnounced = false;
const CAPTURE_LIMIT = 72000;
const TELEMETRY_FIELDS = ['tick', 'rtc', 'rtcsrc', 'lux', 'pot', 'ntc', 'cap', 'dist', 'distok', 'seat', 'stby', 'near', 'sed', 'temp', 'tfault', 'fan', 'mode', 'tlux', 'ct', 'bright', 'r', 'g', 'b', 'buzz', 'mute', 'leds', 'seg', 'pomo', 'rem', 'tot', 'done', 'comp', 'seat_s', 'spd', 'page', 'cfg', 'heap', 'hpeak', 'stk'];
const eventNames = { firmware: '固件', request: '请求', error: '异常', connection: '连接', capture: '采集', scene: '场景' };

function addEvent(kind, message, tick) {
  const list = document.getElementById('eventTimeline');
  list.querySelector('.timeline-empty')?.remove();
  const item = document.createElement('li');
  item.dataset.kind = kind;
  const meta = document.createElement('span');
  meta.className = 'event-meta';
  meta.textContent = new Date().toLocaleTimeString('zh-CN', { hour12: false });
  const kindLabel = document.createElement('b');
  kindLabel.textContent = eventNames[kind] || kind;
  meta.append(kindLabel);
  if (tick !== undefined) item.title = 'Tick ' + tick + ' ms';
  item.append(meta, document.createTextNode(message));
  list.prepend(item);
  while (list.children.length > 100) list.lastElementChild.remove();
}

function liveTelemetryAvailable() {
  return streamConnected && lastLiveAt > 0 && Date.now() - lastLiveAt < 3000 && !snapshotFrozen;
}

function updateConnection() {
  const live = liveTelemetryAvailable();
  const pill = document.getElementById('connPill');
  pill.dataset.state = live ? 'live' : (streamConnected ? 'stale' : 'offline');
  document.getElementById('connText').textContent = snapshotFrozen ? '单帧截图模式 · 已停止接收' :
    live ? 'Renode 已连接' : !streamConnected ? '网关重连中' :
    lastLiveAt ? '遥测暂停 · 末帧' : '网关已连接 · 等待实时帧';
  const locked = !live || !!sceneRun || stoppingScene || serverDemoActive;
  if (controlsLocked !== locked) {
    controlsLocked = locked;
    document.querySelectorAll(CONTROL_SELECTOR + ', [data-scenario]').forEach(el => { el.disabled = locked; });
    boardView?.refresh();
  }
  document.getElementById('btnStopScene').disabled = stoppingScene || !(sceneRun || serverDemoActive);
  boardView?.connected(live);
  if (!live) {
    setBuzzerAudio(0);
    document.getElementById('fanSvg').parentElement.classList.remove('fan-spinning');
  }
}

function recordTelemetry(t) {
  if (previousTelemetry && t.tick < previousTelemetry.tick) {
    captureSegment++;
    addEvent('firmware', 'Tick 回退：固件重启或计数回绕，开始新的数据段。', t.tick);
    previousTelemetry = null;
    historyPts.length = 0;
  }
  if (telemetryRows.length < CAPTURE_LIMIT) {
    telemetryRows.push({ received_at: new Date().toISOString(), source: 'Renode仿真/非实物测量', segment: captureSegment, scenario_requested: sceneRun?.label || '', ...t });
  } else if (!captureLimitAnnounced) {
    captureLimitAnnounced = true;
    addEvent('capture', '已达 72000 帧采集上限；已保存帧仍可下载。后续实时显示继续，需“新建采集”才能继续记录。');
  }
  const changed = (key, render) => {
    if (previousTelemetry && Object.hasOwn(t, key) && t[key] !== previousTelemetry[key]) {
      addEvent('firmware', render(t[key]), t.tick);
    }
  };
  if (!previousTelemetry) addEvent('firmware', '已收到本段首帧，开始记录。', t.tick);
  changed('distok', v => v === 1 ? '测距恢复有效（distok=1）。' : v === 0 ? '无有效回波，在位计时暂停。' : `测距有效标记：${v}`);
  changed('near', v => v ? '距离过近提醒已触发。' : '距离过近提醒已解除。');
  changed('seat', v => t.distok !== 1 ? `座位标记变为 ${v}，测距有效性不足，不据此判定在座/离座。` : v ? '固件判定在座。' : '固件判定离座。');
  changed('stby', v => v ? '固件进入离座待机状态。' : '固件退出离座待机状态。');
  changed('tfault', v => v ? `温度故障标记=${v}。` : '温度故障标记清除。');
  changed('cap', v => `热敏分压 ${t.ntc}，亮度上限 ${v}%，当前输出 ${t.bright}%。`);
  changed('fan', v => v ? '风扇输出开启。' : '风扇输出关闭。');
  changed('pomo', v => `番茄钟状态 → ${v}`);
  changed('done', v => `固件记录已完成番茄数：${v}`);
  changed('mode', v => `调光模式 → ${v === 0 ? '前馈补光' : '手动调光'}`);
  changed('ct', v => `RGB 配比档位 → ${['名义5500K', '名义4000K', '名义2700K'][v] || v}`);
  changed('spd', v => `演示时间倍率 → ${v}×`);
  changed('sed', v => v ? '久坐提醒已触发。' : '久坐提醒已解除。');
  previousTelemetry = { ...t };
  document.getElementById('btnExportTelemetry').disabled = telemetryRows.length === 0;
}

function updateCaptureSummary() {
  const first = telemetryRows[0];
  const last = telemetryRows[telemetryRows.length - 1];
  document.getElementById('captureSummary').textContent = first ?
    `已采集 ${telemetryRows.length.toLocaleString()} 帧${captureLimitAnnounced ? ' · 已到上限，采集暂停' : ''} · ${captureSegment} 个数据段` : '尚未收到实时帧；网关缓存不计入导出。';
  if (first) document.getElementById('captureRange').textContent = `接收时间 ${new Date(first.received_at).toLocaleTimeString('zh-CN', { hour12: false })} — ${new Date(last.received_at).toLocaleTimeString('zh-CN', { hour12: false })}；最后 Tick ${last.tick} ms。最多保存 72000 帧。`;
}

function exportTelemetryCsv() {
  if (!telemetryRows.length) return;
  const fieldSet = new Set(['received_at', 'source', 'segment', 'scenario_requested', ...TELEMETRY_FIELDS]);
  telemetryRows.forEach(row => Object.keys(row).forEach(key => fieldSet.add(key)));
  const fields = [...fieldSet];
  const cell = value => `"${String(value ?? '').replaceAll('"', '""')}"`;
  const text = '\uFEFF' + [fields.map(cell).join(','), ...telemetryRows.map(row => fields.map(f => cell(row[f])).join(','))].join('\r\n');
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = `Renode_仿真遥测_${captureStartedAt.toISOString().replace(/[:.]/g, '-')}.csv`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  addEvent('capture', `已生成本次 ${telemetryRows.length} 帧 CSV 下载；仅含实时收到的仿真数据，temp 字段单位为 0.1℃，dist 单位为 cm。`);
}

// Render 128x64 SSD1306 Framebuffer onto 256x128 Canvas
const oledCtx = document.getElementById('oledCanvas').getContext('2d');
function renderOledBase64(b64) {
  const bin = atob(b64);
  if (bin.length < 1024) return;
  const img = oledCtx.createImageData(256, 128);
  const d = img.data;
  for (let y = 0; y < 64; y++) {
    const page = y >> 3;
    const bit = 1 << (y & 7);
    const isTop = y < 11;
    for (let x = 0; x < 128; x++) {
      const on = (bin.charCodeAt(page * 128 + x) & bit) !== 0;
      const r = on ? (isTop ? 255 : 130) : 5;
      const g = on ? (isTop ? 196 : 234) : 15;
      const b = on ? (isTop ? 100 : 233) : 20;
      for (let dy = 0; dy < 2; dy++) {
        for (let dx = 0; dx < 2; dx++) {
          const idx = (((y * 2 + dy) * 256) + (x * 2 + dx)) * 4;
          d[idx] = r; d[idx + 1] = g; d[idx + 2] = b; d[idx + 3] = 255;
        }
      }
    }
  }
  oledCtx.putImageData(img, 0, 0);
  boardView?.oled(b64);
}

// Render 8-Digit 74HC595 7-Segment Display
const segCtx = document.getElementById('segCanvas').getContext('2d');
function drawDigit7Seg(ctx, ox, oy, byteVal) {
  const w = 16, h = 16;
  const segs = [
    [[2, 0], [w - 2, 0]],             // a (bit0)
    [[w, 2], [w, h - 1]],             // b (bit1)
    [[w, h + 1], [w, 2 * h - 2]],     // c (bit2)
    [[2, 2 * h], [w - 2, 2 * h]],     // d (bit3)
    [[0, h + 1], [0, 2 * h - 2]],     // e (bit4)
    [[0, 2], [0, h - 1]],             // f (bit5)
    [[2, h], [w - 2, h]]              // g (bit6)
  ];
  ctx.lineCap = 'round';
  ctx.lineWidth = 3.0;
  for (let b = 0; b < 7; b++) {
    const on = (byteVal & (1 << b)) !== 0;
    ctx.strokeStyle = on ? '#ff714f' : '#331d18';
    ctx.shadowBlur = on ? 2 : 0;
    ctx.shadowColor = '#ff714f';
    ctx.beginPath();
    ctx.moveTo(ox + segs[b][0][0], oy + segs[b][0][1]);
    ctx.lineTo(ox + segs[b][1][0], oy + segs[b][1][1]);
    ctx.stroke();
  }
  const dp = (byteVal & 0x80) !== 0;
  ctx.fillStyle = dp ? '#ff714f' : '#331d18';
  ctx.shadowBlur = dp ? 5 : 0;
  ctx.beginPath();
  ctx.arc(ox + w + 4, oy + 2 * h, 2, 0, Math.PI * 2);
  ctx.fill();
  ctx.shadowBlur = 0;
}

function renderSegHex(hex16) {
  if (!hex16 || hex16.length < 16) return;
  segCtx.clearRect(0, 0, 236, 52);
  for (let i = 0; i < 8; i++) {
    const v = parseInt(hex16.slice(i * 2, i * 2 + 2), 16);
    drawDigit7Seg(segCtx, 10 + i * 28, 10, v);
  }
}

// Multi-Channel Scrolling Oscilloscope
const scopeCtx = document.getElementById('scopeCanvas').getContext('2d');
const historyPts = [];
function pushScopeSample(t) {
  const scale = (value, max, min = 0) => Number.isFinite(value) ? Math.min(100, Math.max(0, (value - min) / (max - min) * 100)) : null;
  historyPts.push({
    pwm: scale(t.bright, 100),
    lux10: scale(t.lux, 1000),
    dist: t.distok === 1 ? scale(t.dist, 160) : null,
    temp: t.tfault === 0 ? scale(t.temp / 10, 40, 15) : null
  });
  if (historyPts.length > 140) historyPts.shift();

  drawScope();
}

const palette = getComputedStyle(document.documentElement);
const channels = ['pwm', 'lux10', 'dist', 'temp'].map(key =>
  [key, palette.getPropertyValue('--' + (key === 'lux10' ? 'lux' : key)).trim()]);

function drawScope() {
  const ctx = scopeCtx, canvas = ctx.canvas;
  const W = canvas.clientWidth, H = canvas.clientHeight;
  const density = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(W * density) || canvas.height !== Math.round(H * density)) {
    canvas.width = Math.round(W * density);
    canvas.height = Math.round(H * density);
  }
  ctx.setTransform(density, 0, 0, density, 0, 0);
  ctx.clearRect(0, 0, W, H);
  const x = i => 39 + i / 139 * (W - 45);
  const y = pct => H - 12 - pct / 100 * (H - 24);
  ctx.lineWidth = 1;
  ctx.strokeStyle = palette.getPropertyValue('--line');
  ctx.fillStyle = palette.getPropertyValue('--mute');
  ctx.font = '12px Consolas, monospace';
  ctx.textAlign = 'right';
  ctx.beginPath();
  for (let p = 0; p <= 100; p += 25) {
    ctx.fillText(p + '%', 32, y(p) + 4);
    ctx.moveTo(x(0), y(p)); ctx.lineTo(x(139), y(p));
  }
  for (let i = 0; i <= 8; i++) {
    ctx.moveTo(x(139 * i / 8), y(0)); ctx.lineTo(x(139 * i / 8), y(100));
  }
  ctx.stroke();
  for (const [key, color] of channels) {
    ctx.strokeStyle = ctx.fillStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    let gap = true;
    historyPts.forEach((pt, i) => {
      if (pt[key] === null) { gap = true; return; }
      if (gap) ctx.moveTo(x(i), y(pt[key])); else ctx.lineTo(x(i), y(pt[key]));
      gap = false;
    });
    ctx.stroke();
    const last = historyPts.at(-1)?.[key];
    if (last != null) {
      ctx.beginPath(); ctx.arc(x(historyPts.length - 1), y(last), 3, 0, Math.PI * 2); ctx.fill();
    }
  }
}
new ResizeObserver(drawScope).observe(scopeCtx.canvas);

const sliders = document.querySelectorAll('input[type=range]');
function paintSlider(input) {
  const ratio = (input.value - input.min) / (input.max - input.min);
  input.style.setProperty('--pos', (ratio * 100) + '%');
}
sliders.forEach(paintSlider);

// A drag must not delay feedback on the other three channels.
const sliderLocks = new Map();
function syncSlider(id, value) {
  if (Date.now() < (sliderLocks.get(id) || 0)) return;
  const input = document.getElementById(id);
  input.value = value;
  paintSlider(input);
}

function updateTelemetry(t, live = false) {
  if (!t || t.tick === undefined) return;
  document.getElementById('tickBadge').textContent = `Tick ${t.tick} ms`;
  document.getElementById('rtcDisplay').textContent = `RTC ${t.rtc || '--:--:--'}`;

  const ctNames = ['专注 5500 K', '暖光 4000 K', '休息 2700 K'];
  const modeStr = t.stby ? '离座待机' : (t.mode === 0 ? '自动补光' : '手动调光');
  document.getElementById('modeBadge').textContent = `${modeStr} · ${ctNames[t.ct || 0]}`;

  // RGB Lamp Glow
  const r = Math.round(45 + (t.r || 0) * 2.1);
  const g = Math.round(45 + (t.g || 0) * 2.1);
  const b = Math.round(50 + (t.b || 0) * 2.05);
  const peak = Math.max(t.r,t.g,t.b);
  const alpha = peak / 100 * 0.48;
  const tube = document.getElementById('lampTube');
  tube.style.background = `rgb(${r}, ${g}, ${b})`;
  tube.style.boxShadow = `0 0 ${4 + peak * 0.16}px rgba(${r}, ${g}, ${b}, ${alpha})`;
  document.getElementById('valBright').textContent = `${t.bright}% (目标 ${t.tlux} lx)`;
  document.getElementById('valRgb').textContent = `R ${t.r}% · G ${t.g}% · B ${t.b}%`;

  // 7-Segment & LEDs
  renderSegHex(t.seg);
  const ledNodes = ledsWrap.children;
  const isAlarm = t.near || t.tfault || t.sed;
  for (let i = 0; i < 8; i++) {
    const on = ((t.leds || 0) & (1 << i)) !== 0;
    ledNodes[i].className = 'led-dot' + (on ? (isAlarm ? ' on alarm' : ' on') : '');
  }

  // Fan & Buzzer
  const fanSvg = document.getElementById('fanSvg');
  if (t.fan) {
    fanSvg.parentElement.classList.add('fan-spinning');
    document.getElementById('valFan').textContent = '运行';
  } else {
    fanSvg.parentElement.classList.remove('fan-spinning');
    document.getElementById('valFan').textContent = t.tfault ? '保护停机' : '停转';
  }

  const buzzCard = document.getElementById('buzzCard');
  if (t.buzz > 0) {
    buzzCard.classList.add('buzz-active');
    document.getElementById('valBuzz').textContent = `${t.buzz} Hz`;
  } else {
    buzzCard.classList.remove('buzz-active');
    document.getElementById('valBuzz').textContent = t.mute ? '已静音' : '关闭';
  }
  if (live) setBuzzerAudio(t.buzz || 0);

  // Sensor Labels & Sliders
  document.getElementById('lblLux').textContent = `${t.lux} lx`;
  document.getElementById('lblPot').textContent = `${t.pot}%`;
  document.getElementById('lblDist').textContent = t.distok === 0 ? '无回波' :
    t.distok === 1 ? `${t.dist} cm${t.seat ? '' : '（离座）'}` : '有效性未知';
  const validity = document.getElementById('distanceValidity');
  validity.dataset.valid = t.distok === 0 || t.distok === 1 ? String(t.distok) : 'unknown';
  validity.textContent = t.distok === 0 ? 'distok = 0' :
    t.distok === 1 ? 'distok = 1' : '未收到 distok';
  document.getElementById('lblTemp').textContent = t.tfault ? '故障' : `${(t.temp / 10).toFixed(1)} °C`;

  document.getElementById('lblNtc').textContent = t.ntc;
  const ntcOutput = document.getElementById('ntcOutput');
  ntcOutput.textContent = `上限 ${t.cap}% · 输出 ${t.bright}%`;
  ntcOutput.dataset.limited = String(t.cap < 100);

  syncSlider('sldLux', t.lux);
  syncSlider('sldNtc', t.ntc);
  syncSlider('sldPot', Math.round(t.pot / 100 * 4095));
  if (t.distok === 0 || t.distok === 1) syncSlider('sldDist', t.distok ? Math.min(160, t.dist) : 0);
  if (!t.tfault) syncSlider('sldTemp', t.temp);

  // Posture & Pomodoro Badges
  const pBadge = document.getElementById('postureBadge');
  pBadge.dataset.warn = String(t.distok !== 1 || !!t.near || !!t.tfault);
  pBadge.textContent = t.distok === 0 ? '测距无效 · 在位计时暂停' :
    t.distok !== 1 ? '测距状态未知' : t.near ? '距离过近' :
    t.tfault ? '温度探头故障' : !t.seat ? '已离座' : '在座 · 距离合规 ' + t.comp + '%';
  document.getElementById('lblDist').dataset.error = String(t.distok !== 1);
  document.getElementById('lblTemp').dataset.error = String(!!t.tfault);

  // Use confirmed device state for the preset highlights.
  const active = new Set([
    'SIM NTC ' + t.ntc, 'SIM LUX ' + t.lux, 'SIM DIST ' + (t.distok === 0 ? 0 : t.distok === 1 ? t.dist : ''),
    t.tfault ? null : 'SIM TFAULT 0;SIM TEMP ' + t.temp,
    t.mode === 0 ? 'MODE AUTO' : 'MODE MANUAL',
    'COLOR ' + ['FOCUS','WARM','REST'][t.ct], 'SPEED ' + t.spd
  ]);
  document.querySelectorAll('[data-sim], [data-bt]').forEach(btn => {
    const on = String(active.has(btn.dataset.sim || btn.dataset.bt));
    if (btn.getAttribute('aria-pressed') !== on) btn.setAttribute('aria-pressed', on);
  });

  const mm = String(Math.floor((t.rem || 0) / 60)).padStart(2, '0');
  const ss = String((t.rem || 0) % 60).padStart(2, '0');
  document.getElementById('lblPomo').textContent = `${t.pomo} · ${mm}:${ss} (${t.spd}× | 完成 ${t.done})`;

  // Kernel Heap & Task Stack Watermarks
  document.getElementById('lblHeap').textContent = `剩余堆: ${t.heap} B | 峰值已用: ${t.hpeak} / 24576 B`;
  if (t.stk) {
    t.stk.split('/').forEach((v, idx) => {
      const elV = document.getElementById(`stkVal${idx}`);
      const elB = document.getElementById(`stkBar${idx}`);
      if (elV && elB) {
        elV.textContent = `${v}%`;
        elB.style.width = `${Math.min(100, parseInt(v, 10) || 0)}%`;
      }
    });
  }

  boardView?.update(t);
  if (live) pushScopeSample(t);
}

function appendConsole(line) {
  const pre = document.getElementById('consolePre');
  const lines = (pre.textContent + '\n' + line).split('\n').slice(-45);
  pre.textContent = lines.join('\n');
  pre.scrollTop = pre.scrollHeight;
}

function updateBanner(b) {
  const box = document.getElementById('demoBanner');
  serverDemoActive = !!b?.active;
  if (b && b.active) {
    box.classList.remove('hidden');
    document.getElementById('demoChapter').textContent = b.chapter || '答辩演示';
    document.getElementById('demoSub').textContent = b.subtitle || '';
  } else {
    box.classList.add('hidden');
  }
}

// Scenes only issue real gateway commands; completion requires received telemetry.
const SCENE_LABELS = { study: '开始专注学习', near: '过近提醒 → 恢复', noecho: '测距无回波 → 恢复', thermal: '温升 / 故障 → 恢复' };
const CONTROL_SELECTOR = '.hw-key, [data-sim], [data-bt], input[type="range"], #btnDemo, #btnStatus, #btnCsv, #btnSendCmd, #txtCmd';
let serverDemoActive = false;
let controlsLocked;

function setSceneStatus(message) {
  document.getElementById('scenarioStatus').textContent = message;
}

function checkScene(run) {
  if (run.cancelled) throw new Error('场景已停止');
  if (!liveTelemetryAvailable()) throw new Error('实时遥测中断，场景未完成');
}

async function sceneStep(run, title, commands, predicate, timeoutMs = 12000) {
  checkScene(run);
  setSceneStatus(`${run.label} · ${title}（等待固件回传）`);
  addEvent('scene', `${run.label}：${title}`);
  const previousTick = latestTelemetry?.tick;
  for (const [port, cmd] of commands) {
    checkScene(run);
    await postApi(`/api/${port}`, { cmd });
  }
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    checkScene(run);
    if (latestTelemetry.tick !== previousTick && predicate(latestTelemetry)) {
      addEvent('scene', `收到匹配遥测：${title}`, latestTelemetry.tick);
      // Leave the confirmed state visible before issuing the next stimulus.
      const holdUntil = Date.now() + 1200;
      while (Date.now() < holdUntil) {
        checkScene(run);
        await new Promise(resolve => setTimeout(resolve, 100));
      }
      return;
    }
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error(`等待“${title}”超时，未确认完成`);
}

async function runScenario(name) {
  if (sceneRun || stoppingScene || !liveTelemetryAvailable()) return;
  const run = { label: SCENE_LABELS[name], cancelled: false };
  const trigger = document.querySelector('[data-scenario="' + name + '"]');
  trigger.setAttribute('aria-pressed', 'true');
  sceneRun = run;
  updateConnection();
  try {
    await postApi('/api/demo', { action: 'stop' });
    await sceneStep(run, '恢复演示基线', [
      ['bt', 'SPEED 1'], ['bt', 'MODE AUTO'], ['bt', 'COLOR FOCUS'], ['bt', 'PAGE 1'], ['bt', 'POMO RESET'],
      ['sim', 'SIM TFAULT 0'], ['sim', 'SIM TEMP 254'], ['sim', 'SIM DIST 55'], ['sim', 'SIM NTC 2048'], ['sim', 'SIM LUX 450']
    ], t => t.ntc === 2048 && t.cap === 100 && t.distok === 1 && t.dist >= 50 && t.dist <= 60 && t.near === 0 && t.tfault === 0 && t.temp >= 250 && t.temp <= 258 && t.fan === 0 && t.mode === 0 && t.ct === 0 && t.lux >= 420 && t.lux <= 480 && t.spd === 1 && t.pomo === 'IDLE');
    if (name === 'study') {
      await sceneStep(run, '启动专注计时', [['bt', 'POMO START']], t => t.pomo === 'FOCUS');
      await sceneStep(run, '降低环境照度，观察前馈补光', [['sim', 'SIM LUX 80']], t => t.lux <= 100);
      await sceneStep(run, '恢复明亮书桌', [['sim', 'SIM LUX 450']], t => t.lux >= 420 && t.lux <= 480);
    } else if (name === 'near') {
      await sceneStep(run, '注入 21 cm，等待过近提醒', [['sim', 'SIM DIST 21']], t => t.distok === 1 && t.near === 1);
      await sceneStep(run, '恢复 55 cm，等待提醒解除', [['sim', 'SIM DIST 55']], t => t.distok === 1 && t.near === 0 && t.dist >= 50 && t.dist <= 60);
    } else if (name === 'noecho') {
      await sceneStep(run, '注入 SIM DIST 0，确认测距不可用', [['sim', 'SIM DIST 0']], t => t.distok === 0);
      await sceneStep(run, '恢复 55 cm，确认有效回波', [['sim', 'SIM DIST 55']], t => t.distok === 1 && t.dist >= 50 && t.dist <= 60);
    } else if (name === 'thermal') {
      await sceneStep(run, '注入 29.5℃，等待风扇开启', [['sim', 'SIM TEMP 295']], t => t.tfault === 0 && t.fan === 1);
      await sceneStep(run, '注入 CRC 故障，等待故障标记与风扇停机', [['sim', 'SIM TFAULT 2']], t => t.tfault !== 0 && t.fan === 0);
      await sceneStep(run, '恢复 25.4℃ 正常温度', [['sim', 'SIM TFAULT 0'], ['sim', 'SIM TEMP 254']], t => t.tfault === 0 && t.fan === 0 && t.temp >= 250 && t.temp <= 258);
    }
    setSceneStatus(`${run.label} · 已收到各步骤匹配遥测。`);
    addEvent('scene', `${run.label}完成：以上各步骤已收到匹配遥测。`, latestTelemetry.tick);
  } catch (error) {
    setSceneStatus(`${run.label} · ${error.message}。可用“恢复测距 55 cm”或正常温度按钮恢复输入。`);
    addEvent(run.cancelled ? 'scene' : 'error', `${run.label}：${error.message}`);
  } finally {
    trigger.removeAttribute('aria-pressed');
    sceneRun = null;
    updateConnection();
  }
}

function runUi(action) {
  Promise.resolve().then(action).catch(error => setSceneStatus(`操作未完成，${error.message}，详情见事件记录。`));
}

// Original controls remain available outside a running scene.
document.querySelectorAll('.hw-key').forEach(btn => {
  btn.addEventListener('click', () => {
    boardView?.press(Number(btn.dataset.key));
    runUi(() => postApi('/api/sim', { cmd: `SIM KEY ${btn.dataset.key}` }));
  });
});
document.querySelectorAll('[data-sim]').forEach(btn => {
  btn.addEventListener('click', () => runUi(async () => {
    sliderLocks.delete(btn.closest('.sensor').querySelector('input').id);
    for (const c of btn.dataset.sim.split(';')) await postApi('/api/sim', { cmd: c.trim() });
  }));
});
document.querySelectorAll('[data-bt]').forEach(btn => {
  btn.addEventListener('click', () => runUi(() => postApi('/api/bt', { cmd: btn.dataset.bt })));
});
function bindSlider(id, fmtCmd) {
  const el = document.getElementById(id);
  let timer, lastSent = 0;
  el.addEventListener('input', () => {
    paintSlider(el);
    sliderLocks.set(id, Date.now() + 500);
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (el.disabled || !liveTelemetryAvailable()) return;
      lastSent = Date.now();
      runUi(() => postApi('/api/sim', { cmd: fmtCmd(el.value) }));
    }, Math.max(0, 130 - (Date.now() - lastSent)));
  });
}
bindSlider('sldLux', v => `SIM LUX ${v}`);
bindSlider('sldPot', v => `SIM POT ${v}`);
bindSlider('sldDist', v => `SIM DIST ${v}`);
bindSlider('sldNtc', v => `SIM NTC ${v}`);
bindSlider('sldTemp', v => `SIM TEMP ${v}`);

document.querySelectorAll('[data-scenario]').forEach(btn => {
  btn.addEventListener('click', () => runScenario(btn.dataset.scenario));
  btn.disabled = true;
});
document.getElementById('btnStopScene').addEventListener('click', () => runUi(async () => {
  if (stoppingScene) return;
  stoppingScene = true;
  if (sceneRun) sceneRun.cancelled = true;
  updateConnection();
  try {
    await postApi('/api/demo', { action: 'stop' });
    await postApi('/api/sim', { cmd: 'SIM NTC 2048' });
    await postApi('/api/sim', { cmd: 'SIM DIST 55' });
    await postApi('/api/bt', { cmd: 'SPEED 1' });
    setSceneStatus('停止请求与恢复 55 cm / NTC 2048 / 1× 命令已交给网关，恢复结果见事件记录。');
  } finally {
    stoppingScene = false;
    updateConnection();
  }
}));
document.getElementById('btnDemo').addEventListener('click', () => runUi(() => postApi('/api/demo', { action: 'start' })));
document.getElementById('btnStatus').addEventListener('click', () => runUi(() => postApi('/api/console', { cmd: 'STATUS' })));
document.getElementById('btnCsv').addEventListener('click', () => runUi(() => postApi('/api/console', { cmd: 'EXPORT CSV' })));
document.getElementById('btnExportTelemetry').addEventListener('click', exportTelemetryCsv);
document.getElementById('btnNewSession').addEventListener('click', () => {
  telemetryRows = [];
  captureStartedAt = new Date();
  captureSegment = 1;
  captureLimitAnnounced = false;
  document.getElementById('btnExportTelemetry').disabled = true;
  document.getElementById('captureRange').textContent = 'CSV 保留原始字段、接收时间与固件 Tick；刷新页面结束当前采集。';
  updateCaptureSummary();
  addEvent('capture', '新建采集：旧会话缓存已清空，随后收到的实时帧将记入新 CSV。');
});
function sendTypedCommand() {
  const inp = document.getElementById('txtCmd');
  const cmd = inp.value.trim();
  if (!cmd || inp.disabled) return;
  const endpoint = cmd.startsWith('SIM ') ? '/api/sim' : /^(STATUS|EXPORT|HELP|GUARD)\b/.test(cmd) ? '/api/console' : '/api/bt';
  runUi(async () => {
    await postApi(endpoint, { cmd });
    if (inp.value.trim() === cmd) inp.value = '';
  });
}
document.getElementById('btnSendCmd').addEventListener('click', sendTypedCommand);
document.getElementById('txtCmd').addEventListener('keydown', event => { if (event.key === 'Enter') sendTypedCommand(); });

// Init is an undated gateway snapshot, never a newly collected sample.
const oneshotMode = new URLSearchParams(window.location.search).get('oneshot') === '1';
let oneshotTelCount = 0;
function completeFrame(t) {
  return t && Number.isFinite(t.tick) && /^[0-9A-F]{16}$/i.test(t.seg) &&
    TELEMETRY_FIELDS.every(key => key in t);
}

updateConnection();
const es = new EventSource('/api/events');
es.onopen = () => {
  streamConnected = true;
  addEvent('connection', '网关已连接，等待固件数据。');
  updateConnection();
};
es.onmessage = ev => {
  try {
    const pkt = JSON.parse(ev.data);
    if (pkt.type === 'init') {
      streamConnected = true;
      if (pkt.oled_b64) renderOledBase64(pkt.oled_b64);
      if (completeFrame(pkt.tel)) updateTelemetry(pkt.tel, false);
      if (pkt.console?.length) document.getElementById('consolePre').textContent = pkt.console.join('\n');
      updateBanner(pkt.banner);
    } else if (pkt.type === 'tel') {
      if (!completeFrame(pkt.data)) {
        addEvent('error', '遥测帧缺失字段或段码无效，保留上一帧。');
        return;
      }
      const wasLive = liveTelemetryAvailable();
      lastLiveAt = Date.now();
      streamConnected = true;
      latestTelemetry = pkt.data;
      if (!wasLive) {
        addEvent('connection', '已连接固件遥测流。', pkt.data.tick);
        if (!sceneRun) setSceneStatus('运行场景时会重置专注计时，并恢复 1× 倍速。');
      }
      recordTelemetry(pkt.data);
      updateTelemetry(pkt.data, true);
      if (oneshotMode && ++oneshotTelCount >= 28) {
        es.close();
        snapshotFrozen = true;
      }
    } else if (pkt.type === 'oled') renderOledBase64(pkt.b64);
    else if (pkt.type === 'console' || pkt.type === 'bt') appendConsole(pkt.line);
    else if (pkt.type === 'banner') updateBanner(pkt.data);
    updateConnection();
  } catch (error) {
    addEvent('error', `无法处理网关消息：${error.message}`);
  }
};
es.onerror = () => {
  if (streamConnected) addEvent('connection', '网关连接中断；保留末帧，等待自动重连。');
  streamConnected = false;
  updateConnection();
};
let reportedStale = false;
setInterval(() => {
  const stale = lastLiveAt > 0 && Date.now() - lastLiveAt >= 3000 && !snapshotFrozen;
  if (stale && !reportedStale) addEvent('connection', '超过 3 秒没有实时遥测；当前画面为末帧，未生成补点。');
  reportedStale = stale;
  updateConnection();
  updateCaptureSummary();
}, 500);
