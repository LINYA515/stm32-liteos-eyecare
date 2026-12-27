import * as T from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
import {mergeGeometries} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {createBoard} from './geometry.js';

const $ = id => document.getElementById(id);
const keys = [...document.querySelectorAll('.hw-key')];
const controlsFor = {R1:'sldLux', RV1:'sldPot', US1:'sldDist', U4:'sldTemp'};

// Batch fixed copper, pins, housings and lettering. Outputs must remain independent.
function batchFixed(board, parts) {
  const movable = new Set(Object.values(parts).flat(2));
  const batches = new Map();
  board.traverse(mesh => {
    if (!mesh.isMesh || movable.has(mesh) || movable.has(mesh.parent) || mesh.material.map) return;
    if (!batches.has(mesh.material)) batches.set(mesh.material, []);
    batches.get(mesh.material).push(mesh);
  });
  for (const [mat, meshes] of batches) {
    if (meshes.length < 2) continue;
    const pieces = meshes.map(mesh => {
      mesh.updateMatrix();
      mesh.removeFromParent();
      const geo = mesh.geometry;
      return (geo.index ? geo.toNonIndexed() : geo).applyMatrix4(mesh.matrix);
    });
    const merged = new T.Mesh(mergeGeometries(pieces), mat);
    merged.castShadow = merged.receiveShadow = true;
    board.add(merged);
  }
}

function mount() {
  const stage = $('boardStage'), canvas = $('pcb'), panel = stage.closest('section');
  const info = $('partInfo'), action = $('partAction'), wires = $('wires');
  const views = [...document.querySelectorAll('[data-view]')];
  function fallback() {
    panel.classList.remove('model');
    stage.hidden = true;
    views.forEach(b => b.onclick = null);
    info.hidden = false;
    info.querySelector('b').textContent = '仪表模式';
    info.querySelector('span').textContent = '三维视图需要 WebGL，仍可使用下方按键和传感器。';
    action.hidden = true;
    views.forEach(b => { b.disabled = b.dataset.view !== 'meters'; b.setAttribute('aria-pressed', !b.disabled); });
  }
  const context = canvas.getContext('webgl2', {alpha:true, antialias:true});
  if (!context) { fallback(); return; }
  const renderer = new T.WebGLRenderer({canvas, context, antialias:true, alpha:true});
  const scene = new T.Scene(), camera = new T.OrthographicCamera(-110,110,72,-72,1,1000);
  const orbit = new OrbitControls(camera, canvas);
  orbit.minZoom = .72; orbit.maxZoom = 5; orbit.maxPolarAngle = 1.35;
  orbit.zoomToCursor = true;
  const key = new T.DirectionalLight(0xffedda, 2.35);
  key.position.set(-80,175,80);
  key.castShadow = true;
  Object.assign(key.shadow.camera, {left:-130,right:130,top:120,bottom:-120,near:1,far:440});
  key.shadow.mapSize.set(1536,1536);
  key.shadow.bias = -.00024; key.shadow.normalBias = .08;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;
  const rim = new T.DirectionalLight(0xb7e5ff, 1.7);
  rim.position.set(120,90,-130);
  scene.add(key, rim, new T.HemisphereLight(0xd8eeff,0xeae0cb,1.6));
  const {board,defs,parts} = createBoard(scene, true);
  batchFixed(board, parts);

  const oled = new T.CanvasTexture($('oledCanvas'));
  oled.colorSpace = T.SRGBColorSpace;
  oled.anisotropy = 4; oled.magFilter = T.NearestFilter;
  const screen = new T.Mesh(new T.PlaneGeometry(23.7,11.85), new T.MeshBasicMaterial({map:oled}));
  screen.rotation.x = -Math.PI/2;
  screen.position.set(33,7.35,42); board.add(screen);
  const unlit = new T.MeshBasicMaterial({color:0x36282a});
  const red = new T.MeshBasicMaterial({color:0xff6f4d});
  const idle = new T.MeshBasicMaterial({color:0x566862});
  const green = new T.MeshBasicMaterial({color:0x73ffbe});
  parts.rgb.material = new T.MeshBasicMaterial({color:0x414951});
  parts.ldr.material = parts.ldr.material.clone();
  parts.digits.flat().forEach(m => m.material = unlit);
  parts.leds.forEach(m => m.material = idle);
  // A diffuser around D9 makes PWM changes legible even at full-board scale.
  const lens = document.createElement('canvas');
  lens.width = lens.height = 96;
  const ctx = lens.getContext('2d');
  const falloff = ctx.createRadialGradient(48,48,0,48,48,48);
  falloff.addColorStop(0,'#fff'); falloff.addColorStop(.22,'#ffffff9c'); falloff.addColorStop(1,'#ffffff00');
  ctx.fillStyle = falloff; ctx.fillRect(0,0,96,96);
  const glow = new T.Sprite(new T.SpriteMaterial({map:new T.CanvasTexture(lens),blending:T.AdditiveBlending,depthWrite:false}));
  glow.position.set(152,3,12); glow.scale.setScalar(24); glow.visible = false; board.add(glow);
  const ring = new T.Mesh(new T.RingGeometry(7.2,7.9,48), red);
  ring.position.set(124,8.2,44); ring.rotation.x = -Math.PI/2;
  ring.visible = false; board.add(ring);

  let mode = 'angle', live = false, telemetry, previousOled;
  let pending = false, lastDraw = 0, moving = false, visible = true;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const spinning = () => live && telemetry?.fan && !reduced.matches;
  function draw() {
    if (pending || stage.hidden || !visible) return;
    pending = true;
    requestAnimationFrame(now => {
      pending = false;
      if (stage.hidden || !visible) return;
      if (spinning()) {
        if (now - lastDraw < 40) { draw(); return; }
        parts.rotor.rotation.y += Math.min(80,now-lastDraw) * .004;
      }
      lastDraw = now;
      renderer.render(scene,camera);
      if (spinning()) draw();
    });
  }

  // PCB coordinates are x, height, z. Hit boxes cover caps and the protruding sonar cans.
  const boxes = {
    R1:[23,3,84,10,6,10], RV1:[48,8,78,15,16,15], U4:[7.5,5,58,10,10,10],
    US1:[100,11,109,46,22,16], D9:[152,2,12,11,4,10], M1:[158,6,49,40,12,40],
    BZ1:[124,4,44,14,9,14], OLED1:[33,4,42,28,8,28], DS1:[94,4,14,78,8,15],
    'D1–D8':[30,1,12,41,3,7], U1:[92,1,57,24,3,24]
  };
  keys.forEach((_,i) => boxes['KB'+(i+1)] = [18.5+14*i,3,102,12,6,12]);
  const targets = Object.entries(boxes).map(([id,[x,y,z,w,h,d]]) => {
    const center = new T.Vector3(x-96,y,z-60);
    return {id, box:new T.Box3().setFromCenterAndSize(center,new T.Vector3(w,h,d))};
  });
  const ray = new T.Raycaster();
  function hit(e) {
    const r = canvas.getBoundingClientRect();
    ray.setFromCamera({x:(e.clientX-r.left)*2/r.width-1, y:1-(e.clientY-r.top)*2/r.height},camera);
    let best = Infinity, found = '';
    for (const {box,id} of targets) {
      const p = ray.ray.intersectBox(box,new T.Vector3());
      if (!p) continue;
      const distance = ray.ray.origin.distanceTo(p);
      if (distance < best) { best = distance; found = id; }
    }
    return found;
  }

  const names = {U4:'温度', RV1:'旋钮', R1:'光照', US1:'测距', D9:'PWM', BZ1:'蜂鸣器', M1:'风扇', OLED1:'屏幕'};
  const pins = {};
  const points = {OLED1:[20,7,42],U4:[7.5,9,58],RV1:[44,15,78],R1:[23,4,84],
    D9:[152,3,12],BZ1:[124,8,44],M1:[158,11,49],US1:[120,12,115]};
  for (const [i,id] of ['OLED1','U4','RV1','R1','D9','BZ1','M1','US1'].entries()) {
    const left = i < 4;
    const button = document.createElement('button');
    button.className = left ? 'input-pin' : 'output-pin';
    button.dataset.part = id;
    button.innerHTML = '<span>'+id+' '+names[id]+'</span><strong>—</strong>';
    button.style.top = [20,38,55,74,20,39,60,84][i]+'%';
    button.onclick = () => select(id);
    $('pins').append(button);
    const path = document.createElementNS(wires.namespaceURI,'path');
    wires.append(path);
    const anchor = new T.Vector3(...points[id]).add(board.position);
    pins[id] = {button, path, left, value:button.lastElementChild, anchor};
  }
  let annotated = true;
  function project() {
    $('labels').setAttribute('aria-pressed',annotated && !moving);
    const show = annotated && !moving && stage.clientWidth >= 535;
    stage.classList.toggle('annotated', show);
    if (!show) return;
    camera.updateMatrixWorld();
    for (const {button,path,left,anchor} of Object.values(pins)) {
      const p = anchor.clone().project(camera);
      const x = (p.x+1)*stage.clientWidth/2, y = (1-p.y)*stage.clientHeight/2;
      const inset = stage.clientWidth < 680 ? 74 : 88;
      const start = left ? inset : stage.clientWidth-inset;
      const top = button.offsetTop;
      const bend = start + (left ? 10 : -10);
      const elbow = button.dataset.part === 'BZ1' ? ' L'+(x+16)+' '+(y-stage.clientHeight*(mode === 'top' ? .128 : .061)) : '';
      path.setAttribute('d', 'M'+start+' '+top+' H'+bend+elbow+' L'+x+' '+y+' m-2.5 0 a2.5 2.5 0 1 0 5 0 a2.5 2.5 0 1 0 -5 0');
    }
  }
  function fit() {
    if (stage.hidden) return;
    const w = stage.clientWidth, h = stage.clientHeight;
    const extra = annotated && w >= 535 ? (w<680 ? 158 : 195) : 18;
    const scale = Math.min((w-extra)/(mode==='top'?194:220), (h-18)/(mode==='top'?125:142));
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    renderer.setSize(w,h,false);
    camera.left = -w/(2*scale); camera.right = -camera.left;
    camera.top = h/(2*scale); camera.bottom = -camera.top;
    camera.updateProjectionMatrix(); project(); draw();
  }
  function pose(next) {
    mode = next;
    const meters = mode === 'meters';
    panel.classList.toggle('model', !meters);
    stage.hidden = info.hidden = meters;
    views.forEach(b => b.setAttribute('aria-pressed', b.dataset.view === mode));
    if (meters) return;
    $('freeze').hidden = live;
    orbit.target.set(0,3,0);
    camera.zoom = 1;
    camera.position.set(...(mode === 'top' ? [0,350,.001] : [61,226,205]));
    orbit.update(); moving = false; fit();
  }
  function enableViews() {
    views.forEach(b => { b.disabled = false; b.onclick = () => pose(b.dataset.view); });
  }
  enableViews();
  $('resetView').onclick = () => pose(mode);
  $('labels').onclick = () => {
    annotated = moving || !annotated;
    pose(mode);
  };
  orbit.addEventListener('change',() => { moving = true; project(); draw(); });
  new ResizeObserver(fit).observe(stage);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; draw(); }).observe(stage);

  let selected = '', drag;
  const shortcuts = {
    R1:['切换光照',t => t.lux < 200 ? '[data-sim="SIM LUX 520"]' : '[data-sim="SIM LUX 80"]'],
    RV1:['调光模式',() => '[data-key="1"]'],
    US1:['切换回波',t => t.distok ? '#btnNoEcho' : '#btnDistanceRecover'],
    U4:['切换温度',t => t.fan || t.tfault ? '[data-sim$="TEMP 254"]' : '[data-sim$="TEMP 295"]'],
    OLED1:['屏幕翻页',() => '[data-key="3"]'],
    D9:['调光模式',() => '[data-key="1"]'],
    'D1–D8':['计时启停',() => '[data-key="2"]'],
    U1:['查询状态',() => '#btnStatus']
  };
  shortcuts.M1 = shortcuts.U4;
  function inspect() {
    const t = telemetry;
    const part = defs.find(d => d.id === selected);
    const key = selected.startsWith('KB') && keys[Number(selected[2])-1];
    const details = info.querySelector('span');
    let text = '拖动空白处旋转，滚轮缩放。点击器件查看信号，左右拖动旋钮或传感器调整输入。';
    if (key) text = key.title+'　'+key.lastChild.textContent;
    if (part) text = part.pins;
    if (t && part) {
      const extra = {
        RV1: t.mode ? '手动调光' : '自动模式，按 KB1 切至手动',
        DS1: t.seg, M1: t.tfault ? '故障保护停机' : '28.5 °C 启动，26.5 °C 停转',
        US1: !t.distok ? '回波无效' : t.near ? '过近告警' : '五点中值滤波',
        D9: 'PWM '+t.r+' / '+t.g+' / '+t.b+' %', 'D1–D8': '0x'+t.leds.toString(16).toUpperCase().padStart(2,'0'),
        U4: t.tfault ? '探头故障' : '左右拖动调节温度', R1:'左右拖动调节光照'
      };
      if (pins[selected]) text += '　'+pins[selected].value.textContent;
      if (extra[selected]) text += '　'+extra[selected];
    }
    if (drag?.input && drag.moved) {
      const v = drag.input.value;
      text = '模拟输入　'+(selected==='RV1' ? Math.round(v/4095*100)+'%' : selected==='U4' ? (v/10).toFixed(1)+' °C' : selected==='US1' ? (+v ? v+' cm' : '无回波') : v+' lx');
    }
    if (details.textContent !== text) details.textContent = text;
    const shortcut = shortcuts[selected];
    action.hidden = !shortcut;
    if (shortcut) {
      const [label,selector] = shortcut;
      if (action.textContent !== label) action.textContent = label;
      action.disabled = !live || !t || document.querySelector(selector(t)).disabled;
    }
  }
  function select(id) {
    selected = id;
    const part = defs.find(d => d.id === id);
    info.querySelector('b').textContent = part ? id+' '+part.n : id || '操作';
    for (const [key,{button}] of Object.entries(pins)) button.classList.toggle('selected',key === id);
    for (const [key,control] of Object.entries(controlsFor))
      $(control).closest('.sensor').classList.toggle('selected',id === key);
    inspect();
  }
  action.onclick = () => {
    if (live && telemetry && shortcuts[selected]) document.querySelector(shortcuts[selected][1](telemetry)).click();
  };
  canvas.addEventListener('pointerdown',e => {
    if (!e.isPrimary || e.button !== 0) return;
    const id = hit(e);
    if (!id) { select(''); return; }
    const input = controlsFor[id] && $(controlsFor[id]);
    // Keep the dial and the camera from capturing the same gesture.
    if (input) {
      e.stopImmediatePropagation();
      canvas.setPointerCapture(e.pointerId);
    }
    drag = {id,x:e.clientX,y:e.clientY,input,start:Number(input?.value),pointer:e.pointerId};
    if (input) select(id);
  },true);
  canvas.addEventListener('pointermove',e => {
    if (!drag) {
      const id = hit(e);
      canvas.style.cursor = controlsFor[id] ? 'ew-resize' : id ? 'pointer' : 'grab';
      canvas.title = id ? id+' '+(defs.find(d => d.id===id)?.n || keys[Number(id[2])-1]?.lastChild.textContent) : '';
      return;
    }
    if (drag.pointer !== e.pointerId) return;
    const dx = e.clientX - drag.x;
    if (Math.hypot(dx,e.clientY-drag.y)>4) drag.moved = true;
    const input = drag.input;
    if (!drag.moved || !live || !input || input.disabled) return;
    input.value = drag.start + dx*(input.max-input.min)/Math.min(240,canvas.clientWidth*.62);
    input.dispatchEvent(new Event('input',{bubbles:true}));
    inspect();
  });
  canvas.addEventListener('pointerup',e => {
    if (drag?.pointer !== e.pointerId) return;
    const {id,moved} = drag;
    drag = null;
    if (!moved) {
      select(id);
      if (live && id.startsWith('KB')) keys[Number(id[2])-1].click();
    } else inspect();
  });
  canvas.addEventListener('pointercancel',() => { drag = null; inspect(); });
  canvas.addEventListener('webglcontextlost',e => { e.preventDefault(); fallback(); });
  canvas.addEventListener('webglcontextrestored',() => { renderer.shadowMap.needsUpdate = true;
    enableViews();
    select(''); pose('angle'); });
  select(''); pose('angle');

  const timers = [];
  return {
    press(n) {
      const cap = parts.keys[n-1];
      cap.position.y = 3.3;
      keys[n-1].classList.add('pressed');
      clearTimeout(timers[n-1]);
      timers[n-1] = setTimeout(() => {
        cap.position.y = 4.575;
        keys[n-1].classList.remove('pressed'); draw();
      },180);
      draw();
    },
    oled(b64) {
      if (previousOled === b64) return;
      previousOled = b64;
      oled.needsUpdate = true; draw();
    },
    refresh:inspect,
    connected(isLive) {
      if (live === isLive) return;
      live = isLive;
      $('freeze').hidden = live;
      inspect(); draw();
    },
    update(t) {
      const prior = telemetry;
      telemetry = t;
      if (prior && ['leds','seg','r','g','b','pot','lux','near','sed','tfault','buzz','fan',
                    'mute','page','temp','dist','distok','bright','mode'].every(k => prior[k] === t[k])) return;
      const peak = Math.max(t.r,t.g,t.b);
      const values = {
        OLED1:'第 '+(t.page+1)+' 页', U4:t.tfault?'故障':(t.temp/10).toFixed(1)+' °C',
        RV1:t.pot+'%', R1:t.lux+' lx', D9:peak+'%', M1:t.tfault?'保护停机':t.fan?'运行':'停转',
        BZ1:t.buzz?t.buzz+' Hz':t.mute?'静音':'关闭',
        US1:t.distok===1?t.dist+' cm':t.distok===0?'无回波':'未知'
      };
      for (const [id,{value}] of Object.entries(pins)) {
        if (value.textContent !== values[id]) value.textContent = values[id];
        value.classList.toggle('warn', !!({U4:t.tfault,M1:t.tfault,US1:t.distok!==1||t.near,BZ1:t.buzz})[id]);
      }
      const alert = t.near || t.sed || t.tfault;
      parts.leds.forEach((m,i) => m.material = (t.leds & (1<<i)) ? (alert ? red : green) : idle);
      parts.digits.forEach((digit,i) => {
        const mask = parseInt(t.seg.slice(2*i,2*i+2),16);
        digit.forEach((m,j) => m.material = mask & (1<<j) ? red : unlit);
      });
      parts.rgb.material.color.setRGB(.025+t.r*.00975,.025+t.g*.00975,.025+t.b*.00975);
      glow.visible = peak > 0;
      glow.material.color.copy(parts.rgb.material.color);
      glow.material.opacity = peak/100;
      parts.ldr.material.color.setHSL(.075,.79,.36+.43*Math.min(1,t.lux/1000));
      const angle = (50-t.pot)*Math.PI*.015;
      parts.pointer.rotation.y = angle;
      parts.pointer.position.set(48-3.5*Math.sin(angle),15.375,78-3.5*Math.cos(angle));
      ring.visible = t.buzz>0;
      inspect(); draw();
    }
  };
}
window.mountStudyBoard = mount;
