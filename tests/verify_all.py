"""Firmware simulation (Renode) verification suite with quantitative metrics.

UART4, USART1 and USART3 use virtual terminals. Firmware observations are read
from the 20 Hz $TEL frames emitted by the firmware. Time stamps use the firmware's
own millisecond tick (field `tick`) so latencies are measured on the MCU timeline.
"""
import json
import hashlib
import re
import sys
import pathlib
import socket
import statistics
import subprocess
import time
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "simulation"))
from gateway import RENODE_EXE, RESC_PATH, decode_oled_rle, parse_tel
FIG_DIR = ROOT / 'docs/figures'
DATA_DIR = ROOT / 'tests/results'
FIG_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

LAMP_GAIN = 6.0  # lx per % duty, same constant as firmware LAMP_GAIN_LX_PER_PCT


class LineSocket:
    def __init__(self, port: int):
        self.sock = socket.create_connection(('127.0.0.1', port), timeout=3.0)
        self.sock.setblocking(False)
        self.buf = b''

    def send_cmd(self, cmd: str):
        self.sock.sendall((cmd.strip() + '\n').encode('ascii'))

    def read_lines(self, duration: float = 0.25, raw_lines=False) -> list:
        end = time.time() + duration
        lines = []
        while time.time() < end:
            while True:
                try:
                    chunk = self.sock.recv(16384)
                    if not chunk:
                        break
                    self.buf += chunk
                except BlockingIOError:
                    break
                except Exception:
                    break
            while b'\n' in self.buf:
                raw, self.buf = self.buf.split(b'\n', 1)
                if raw_lines:
                    lines.append(raw + b'\n')
                    continue
                s = raw.decode('ascii', errors='ignore').strip()
                if s:
                    lines.append(s)
            time.sleep(0.01)
        return lines

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


class Rig:
    def __init__(self, sim, console, bt):
        self.sim, self.console, self.bt = sim, console, bt
        self.trace = []
        self.oled = {}

    def pump(self, seconds: float) -> dict:
        for ln in self.sim.read_lines(seconds):
            if ln.startswith('$TEL,'):
                t = parse_tel(ln)
                if 'tick' in t:
                    self.trace.append(t)
            elif ln.startswith('$OLED,'):
                self.oled['latest'] = decode_oled_rle(ln[6:])
        return self.trace[-1] if self.trace else {}

    def last_tick(self) -> int:
        self.pump(0.12)
        return self.trace[-1]['tick']

    def wait_for(self, pred, timeout: float, since_tick: int):
        """Return first telemetry frame (tick > since_tick) satisfying pred, or None."""
        t_end = time.time() + timeout
        scanned = 0
        while time.time() < t_end:
            self.pump(0.1)
            for t in self.trace[scanned:]:
                if t['tick'] > since_tick and pred(t):
                    return t
            scanned = max(0, len(self.trace) - 1)
        return None


def stm32_crc(data):
    crc = 0xFFFFFFFF
    for byte in data + b'\0' * (-len(data) % 4):
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04C11DB7 if crc & 0x80000000 else 0)) & 0xFFFFFFFF
    return crc


def main():
    for port in [3451,3452,3453]:
        with socket.socket() as sock:
            sock.settimeout(0.3)
            if sock.connect_ex(('127.0.0.1',port)) == 0:
                raise RuntimeError(f'端口 {port} 已占用。关闭其他仿真实例后复测，以免使用旧固件。')
    print('[1] Launching Renode headless with EyeCare_LiteOSM.axf ...')
    log_f = open(DATA_DIR / 'renode_run.log', 'w', encoding='utf-8')
    proc = subprocess.Popen([str(RENODE_EXE), '--disable-gui', '--console', '--port', '0', str(RESC_PATH)],
                            stdin=subprocess.PIPE, stdout=log_f, stderr=subprocess.STDOUT, cwd=str(ROOT))
    results = {'tests': [], 'metrics': {}, 'platform': 'Renode SIL, 48 KiB SRAM',
               'axf_sha256': hashlib.sha256((ROOT / 'firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf').read_bytes()).hexdigest()}
    try:
        sim = None
        for _ in range(60):
            try:
                sim = LineSocket(3452); break
            except Exception:
                time.sleep(0.25)
        if sim is None:
            raise RuntimeError('Renode port 3452 not reachable')
        rig = Rig(sim, LineSocket(3451), LineSocket(3453))
        print('[2] Connected to USART1:3451  UART4(SimBridge):3452  USART3(BT):3453')

        def record(tc, name, passed, detail):
            results['tests'].append({'id': tc, 'name': name, 'pass': bool(passed), 'detail': detail})
            print(f"[{'PASS' if passed else 'FAIL'}] {tc} {name}: {detail}")

        # Wait until MCU boots and emits first $TEL frame so UART4 RX ISR is ready
        if not rig.wait_for(lambda t: 'distok' in t, 9.0, -1):
            raise RuntimeError('未收到新版固件遥测，检查构建或端口。')
        # Baseline environment: 450 lx, seated 55 cm, 25.4 C (activates SimBridge stimulus paths)
        for c in ('SIM LUX 450', 'SIM POT 2048', 'SIM DIST 55', 'SIM TEMP 254'):
            sim.send_cmd(c)
            time.sleep(0.05)
        t0 = rig.pump(2.2)

        # ---------- TC-01 boot, kernel, telemetry rate ----------
        ticks = [t['tick'] for t in rig.trace[-30:]]
        periods = [b - a for a, b in zip(ticks, ticks[1:]) if b > a]
        rate = 1000.0 / statistics.mean(periods) if periods else 0.0
        stk = [int(x) for x in t0['stk'].split('/')]
        results['metrics']['telemetry'] = {'mean_period_ms': round(statistics.mean(periods), 1),
                                           'stdev_period_ms': round(statistics.pstdev(periods), 1),
                                           'rate_hz': round(rate, 2)}
        record('TC-01', '内核启动与遥测链路', t0['heap'] > 4000 and all(0 < s < 80 for s in stk) and 15 <= rate <= 25,
               f"free_heap={t0['heap']}B peak={t0['hpeak']}B stk={t0['stk']} rate={rate:.1f}Hz rtcsrc={t0.get('rtcsrc')}")
        rig.oled['page0_normal'] = rig.oled.get('latest', bytes(1024))

        # ---------- TC-02 ambient feed-forward dimming: static curve + step response ----------
        curve = []
        for lx in [550, 450, 380, 300, 220, 150, 80, 20]:
            sim.send_cmd(f'SIM LUX {lx}')
            t = rig.pump(1.4)
            expect = max(0, min(100, int((500 - lx) / LAMP_GAIN)))
            curve.append({'ambient_lux': lx, 'duty_pct': t['bright'], 'expected_pct': expect,
                          'desk_lux_model': lx + LAMP_GAIN * t['bright']})
        max_dev = max(abs(c['duty_pct'] - c['expected_pct']) for c in curve)
        desk_err = [abs(c['desk_lux_model'] - 500) / 500 * 100 for c in curve if c['ambient_lux'] <= 500 and c['expected_pct'] < 100]
        results['metrics']['dimming_curve'] = curve
        # Step 520 -> 100 lx, measure 10-90 % rise and settling (|e| <= 1 %) on MCU ticks
        sim.send_cmd('SIM LUX 520'); rig.pump(1.5)
        k0 = rig.last_tick()
        sim.send_cmd('SIM LUX 100')
        rig.pump(2.0)
        seg = [t for t in rig.trace if t['tick'] > k0]
        final = seg[-1]['bright']; start = next(t['bright'] for t in reversed(rig.trace) if t['tick'] <= k0)
        def first_tick(pred):
            for t in seg:
                if pred(t):
                    return t['tick']
            return None
        cmd_tick = first_tick(lambda t: t['lux'] <= 105)
        t10 = first_tick(lambda t: t['bright'] >= start + 0.1 * (final - start))
        t90 = first_tick(lambda t: t['bright'] >= start + 0.9 * (final - start))
        last_outside = max((i for i,t in enumerate(seg) if abs(t['bright'] - final) > 1), default=-1)
        tset = seg[last_outside+1]['tick'] if last_outside+1 < len(seg) else None
        step = {'from_lux': 520, 'to_lux': 100, 'duty_start': start, 'duty_final': final,
                'rise_10_90_ms': (t90 - t10) if (t10 and t90) else None,
                'settling_ms': (tset - cmd_tick) if (tset and cmd_tick) else None,
                'samples': [{'t_ms': t['tick'] - (cmd_tick or k0), 'duty': t['bright']} for t in seg]}
        results['metrics']['dimming_step'] = step
        record('TC-02', '环境光前馈恒照度调光', max_dev <= 3 and 63 <= final <= 69 and step['settling_ms'] is not None and step['settling_ms'] >= 0,
               f"max|duty-expected|={max_dev}%  desk-lux model error<= {max(desk_err):.1f}%  "
               f"rise10-90={step['rise_10_90_ms']}ms settle={step['settling_ms']}ms")

        # ---------- TC-03 EXTI key -> manual mode, knob, Bluetooth colour temperature ----------
        sim.send_cmd('SIM LUX 200'); sim.send_cmd('SIM POT 3276'); rig.pump(0.6)
        k0 = rig.last_tick()
        sim.send_cmd('SIM KEY 1')
        t_man = rig.wait_for(lambda t: t['mode'] == 1, 2.0, k0)
        rig.pump(1.0)
        t_man2 = rig.trace[-1]
        rig.bt.send_cmd('COLOR WARM'); rig.bt.read_lines(0.2)
        t_warm = rig.pump(0.6)
        ok3 = t_man is not None and abs(t_man2['bright'] - 80) <= 2 and t_warm['ct'] == 1 and t_warm['b'] < t_warm['g'] < t_warm['r']
        record('TC-03', 'EXTI 按键/旋钮/串口配色', ok3,
               f"key->mode latency={(t_man['tick'] - k0) if t_man else None}ms bright={t_man2['bright']}% "
               f"warm RGB=({t_warm['r']},{t_warm['g']},{t_warm['b']})")
        results['metrics']['warm_rgb'] = [t_warm['r'], t_warm['g'], t_warm['b']]
        rig.bt.send_cmd('MODE AUTO'); rig.bt.send_cmd('COLOR FOCUS'); rig.bt.read_lines(0.2)
        sim.send_cmd('SIM POT 2048'); rig.pump(0.8)

        # ---------- TC-04 near-eye decision trials + spike rejection ----------
        lat = []
        hits = 0
        false_alarm = 0
        for trial in range(5):
            sim.send_cmd('SIM DIST 55'); rig.pump(1.6)
            k0 = rig.last_tick()
            sim.send_cmd('SIM DIST 21')
            t_alarm = rig.wait_for(lambda t: t['near'] == 1, 8.0, k0)
            if t_alarm:
                hits += 1
                lat.append(t_alarm['tick'] - k0)
            if trial == 0:
                rig.pump(0.35)  # allow Task_UI (100 ms) to render the inverted near-eye banner and emit $OLED
                rig.oled['page0_near_alarm'] = rig.oled.get('latest', bytes(1024))
        for trial in range(5):  # short lean (3 s) must NOT alarm
            sim.send_cmd('SIM DIST 55'); rig.pump(1.6)
            k0 = rig.last_tick()
            sim.send_cmd('SIM DIST 21'); rig.pump(3.0)
            sim.send_cmd('SIM DIST 55'); rig.pump(1.2)
            if any(t['near'] == 1 for t in rig.trace if t['tick'] > k0):
                false_alarm += 1
        spike_alarm = 0
        spike_dist_dev = 0
        for _ in range(10):  # single 200 ms spikes at 12 cm must be rejected by the median filter
            k0 = rig.last_tick()
            sim.send_cmd('SIM DIST 12'); time.sleep(0.12)
            sim.send_cmd('SIM DIST 55'); rig.pump(0.9)
            seg = [t for t in rig.trace if t['tick'] > k0]
            if any(t['near'] for t in seg):
                spike_alarm += 1
            spike_dist_dev = max(spike_dist_dev, max(abs(t['dist'] - 55) for t in seg))
        results['metrics']['near_eye'] = {
            'long_lean_trials': 5, 'detected': hits, 'latency_ms': lat,
            'latency_mean_ms': round(statistics.mean(lat), 0) if lat else None,
            'latency_min_ms': min(lat) if lat else None, 'latency_max_ms': max(lat) if lat else None,
            'short_lean_trials': 5, 'false_alarms': false_alarm,
            'spike_trials': 10, 'spike_alarms': spike_alarm, 'spike_max_filtered_dev_cm': spike_dist_dev}
        record('TC-04', '超声波近距判决(5s 持续窗)', hits == 5 and min(lat) >= 5000 and false_alarm == 0 and spike_alarm == 0 and spike_dist_dev == 0,
               f"detected {hits}/5, latency {min(lat) if lat else '-'}~{max(lat) if lat else '-'} ms; "
               f"short-lean false alarms {false_alarm}/5; spike alarms {spike_alarm}/10, filtered dev<= {spike_dist_dev} cm")

        # ---------- TC-05 DS18B20 hysteresis + fault detection latency ----------
        temp_trace = []
        for tc in [255, 275, 284, 286, 292, 274, 266, 264, 295]:
            sim.send_cmd(f'SIM TEMP {tc}')
            t = rig.pump(1.0)
            temp_trace.append({'temp_c': tc / 10.0, 'fan': t['fan'], 'fault': t['tfault']})
        exp_fan = [0, 0, 0, 1, 1, 1, 1, 0, 1]
        hyst_ok = [d['fan'] for d in temp_trace] == exp_fan
        k0 = rig.last_tick()
        sim.send_cmd('SIM TFAULT 2')
        t_f = rig.wait_for(lambda t: t['tfault'] == 1, 4.0, k0)
        rig.pump(0.6)
        rig.oled['page0_temp_fault'] = rig.oled.get('latest', bytes(1024))
        fan_after_fault = rig.trace[-1]['fan']
        k1 = rig.last_tick()
        sim.send_cmd('SIM TFAULT 0'); sim.send_cmd('SIM TEMP 256')
        t_r = rig.wait_for(lambda t: t['tfault'] == 0, 3.0, k1)
        k2 = rig.last_tick()
        sim.send_cmd('SIM TFAULT 1')
        t_f2 = rig.wait_for(lambda t: t['tfault'] == 1, 4.0, k2)
        sim.send_cmd('SIM TFAULT 0'); sim.send_cmd('SIM TEMP 256'); rig.pump(1.2)
        results['metrics']['temperature'] = {
            'trace': temp_trace, 'expected_fan': exp_fan,
            'crc_fault_detect_ms': (t_f['tick'] - k0) if t_f else None,
            'presence_fault_detect_ms': (t_f2['tick'] - k2) if t_f2 else None,
            'recovery_ms': (t_r['tick'] - k1) if t_r else None,
            'fan_after_fault': fan_after_fault}
        record('TC-05', 'DS18B20 回差与故障降级', hyst_ok and t_f and t_f2 and fan_after_fault == 0 and t_r,
               f"fan seq={[d['fan'] for d in temp_trace]} (expected {exp_fan}); CRC fault detect="
               f"{(t_f['tick'] - k0) if t_f else None}ms, presence fault detect={(t_f2['tick'] - k2) if t_f2 else None}ms, "
               f"recovery={(t_r['tick'] - k1) if t_r else None}ms")

        # ---------- TC-06 away standby (60x) and restore ----------
        rig.bt.send_cmd('SPEED 60'); rig.bt.read_lines(0.2)
        sim.send_cmd('SIM LUX 180'); t_b = rig.pump(1.2)
        k0 = rig.last_tick()
        sim.send_cmd('SIM DIST 155')
        t_s = rig.wait_for(lambda t: t['stby'] == 1, 8.0, k0)
        t_low = rig.wait_for(lambda t: t['bright'] <= 10, 4.0, k0)
        k1 = rig.last_tick()
        sim.send_cmd('SIM DIST 55')
        t_back = rig.wait_for(lambda t: t['bright'] >= t_b['bright'] - 1, 4.0, k1)
        rig.bt.send_cmd('SPEED 1'); rig.bt.read_lines(0.2)
        results['metrics']['standby'] = {'active_pct': t_b['bright'], 'standby_pct': t_low['bright'] if t_low else None,
                                         'away_to_standby_ms_at_60x': (t_s['tick'] - k0) if t_s else None,
                                         'restore_ms': (t_back['tick'] - k1) if t_back else None}
        record('TC-06', '离座待机与回座恢复', bool(t_s and t_low and t_back),
               f"{t_b['bright']}% -> {t_low['bright'] if t_low else None}% (away->standby {(t_s['tick'] - k0) if t_s else None} ms @60x), "
               f"restore {(t_back['tick'] - k1) if t_back else None} ms")

        # ---------- TC-07 sedentary 40 min (60x) ----------
        rig.bt.send_cmd('SPEED 60'); rig.bt.read_lines(0.2)
        k0 = rig.last_tick()
        t_sed = rig.wait_for(lambda t: t['sed'] == 1, 60.0, k0)
        rig.bt.send_cmd('SPEED 1'); rig.bt.read_lines(0.3)
        record('TC-07', '久坐 40 min 提醒', t_sed is not None and t_sed['seat_s'] >= 2400,
               f"sedentary alarm at seated={t_sed['seat_s'] if t_sed else None}s (threshold 2400 s)")
        results['metrics']['sedentary_trigger_seated_s'] = t_sed['seat_s'] if t_sed else None

        # Acknowledge sound without erasing exposure. Then distinguish a missing echo from a genuine rest.
        sim.send_cmd('SIM KEY 4')
        muted = rig.pump(0.7)
        mute_ok = bool(t_sed and muted['mute'] and muted['sed'] and muted['seat_s'] >= t_sed['seat_s'])
        rig.bt.send_cmd('SPEED 60'); rig.bt.read_lines(0.2)
        lost_start = rig.last_tick()
        sim.send_cmd('SIM DIST 0')
        lost = rig.wait_for(lambda t: t['distok']==0, 3, lost_start)
        rig.pump(4.2)
        invalid = [t for t in rig.trace if lost and t['tick'] >= lost['tick']]
        freeze = bool(invalid and invalid[-1]['tick']-invalid[0]['tick'] > 3200 and
                      all(t['distok']==0 and t['stby']==0 and t['near']==0 and t['sed']==1
                          and t['seat_s']==lost['seat_s'] for t in invalid))
        k = rig.last_tick()
        sim.send_cmd('SIM DIST 155')
        standby = rig.wait_for(lambda t:t['distok'] and not t['seat'] and t['stby'],7,k)
        cleared = rig.wait_for(lambda t:t['distok'] and not t['seat'] and t['seat_s']==0 and not t['sed'],13,k)
        sim.send_cmd('SIM DIST 55')
        rig.bt.send_cmd('SPEED 1'); rig.bt.read_lines(0.2)
        returned = rig.pump(1.6)
        if returned['mute']:
            rig.bt.send_cmd('MUTE'); rig.bt.read_lines(0.2)
        valid_away = next((t for t in rig.trace if t['tick']>k and t['distok'] and not t['seat']),None)
        rest_delay = cleared['tick']-valid_away['tick'] if cleared and valid_away else None
        results['metrics']['echo_loss'] = {
            'muted_seated_s': muted['seat_s'], 'held_seated_s': lost['seat_s'] if lost else None,
            'invalid_window_ms': invalid[-1]['tick']-invalid[0]['tick'] if invalid else None,
            'rest_reset_ms_60x':rest_delay, 'transition_tick': k, 'start_tick': lost_start, 'end_tick':returned['tick']}
        # ---------- TC-08 Pomodoro cycle + OLED pages ----------
        rig.bt.send_cmd('POMO SET 2 1'); rig.bt.send_cmd('PAGE 2'); rig.bt.send_cmd('SPEED 60'); rig.bt.read_lines(0.2)
        k0 = rig.last_tick()
        rig.bt.send_cmd('POMO START'); rig.bt.read_lines(0.2)
        rig.pump(1.0)
        rig.oled['page1_pomodoro'] = rig.oled.get('latest', bytes(1024))
        t_brk = rig.wait_for(lambda t: t['pomo'] == 'BREAK', 6.0, k0)
        t_idle = rig.wait_for(lambda t: t['pomo'] == 'IDLE', 6.0, t_brk['tick'] if t_brk else k0)
        rig.bt.send_cmd('SPEED 1'); rig.bt.send_cmd('PAGE 3'); rig.bt.read_lines(0.2)
        t_k = rig.pump(0.8)
        rig.oled['page2_kernel'] = rig.oled.get('latest', bytes(1024))
        rig.bt.send_cmd('PAGE 1'); rig.bt.read_lines(0.2); rig.pump(0.4)
        record('TC-08', '番茄钟 专注→休息→空闲', bool(t_brk and t_idle and t_brk['ct'] == 2),
               f"focus->break at {(t_brk['tick'] - k0) if t_brk else None} ms (2 min @60x), done={t_idle['done'] if t_idle else None}, break CT={t_brk['ct'] if t_brk else None}")

        # ---------- TC-09 USART1 DMA STATUS / CSV export ----------
        rig.console.send_cmd('STATUS')
        status_lines = rig.console.read_lines(0.6)
        rig.console.send_cmd('EXPORT CSV')
        raw = rig.console.read_lines(1.5, raw_lines=True)
        csv_lines = [line.decode('ascii').rstrip('\r\n') for line in raw]
        begin = csv_lines.index('CSV_BEGIN')
        end = csv_lines.index('CSV_END', begin + 1)
        body = csv_lines[begin + 1:end]
        payload = b''.join(raw[begin + 1:end])
        (DATA_DIR / 'exported_history.csv').write_bytes(payload)
        trailer = re.fullmatch(r'\[CRC\] rows=(\d+) bytes=(\d+) crc=(\d+)', csv_lines[end + 1])
        rows, size, device = map(int, trailer.groups())
        reference = stm32_crc(payload)
        changed = stm32_crc(payload[:-3] + bytes([payload[-3] ^ 1]) + payload[-2:])
        dropped = stm32_crc(b''.join(raw[begin + 1:end - 1]))
        crc_ok = (rows == len(body) - 1 and size == len(payload) and device == reference
                  and device != changed and device != dropped)
        results['metrics']['csv_crc'] = dict(rows=rows, bytes=size, device=device, reference=reference,
                                             bit_flipped=changed, last_row_removed=dropped, valid=crc_ok)
        cols_ok = bool(body and body[0]=='seq,rtc_time,ambient_lux,brightness_pct,dist_cm,temp_c,fan_on,pomo_state,alarm_flags'
                       and all(len(r.split(',')) == 9 for r in body) and all(row.endswith(b'\r\n') for row in raw[begin + 1:end]))
        record('TC-09', 'USART1 历史导出', 5 < len(body) <= 65 and cols_ok and crc_ok and any('[STATUS]' in row for row in status_lines),
               f"{len(body) - 1} rows, column check={'ok' if cols_ok else 'bad'}, crc={device}, valid={crc_ok}")

        record('TC-10', '静音保留久坐记录', mute_ok, f"mute={muted['mute']} sed={muted['sed']} seat_s={muted['seat_s']}")
        record('TC-11', '无回波不判离座', freeze, f"{len(invalid)} frames, no standby, seated_s={lost['seat_s'] if lost else None}")
        record('TC-12', '有效离座满十分钟重置', bool(standby and cleared and rest_delay and 9900<=rest_delay<=10500 and
               returned['distok'] and returned['seat'] and not returned['stby']),f"60x reset={rest_delay}ms, return dist={returned['dist']}cm")
        faults = [r.split(',') for r in body[1:] if len(r.split(','))==9 and int(r.split(',')[-1]) & 8]
        record('TC-13','历史无效读数留空',bool(faults and all(r[4]=='' for r in faults)),f"invalid rows={len(faults)}")
        # Distinguish the strict <30 cm threshold, including after a gap.
        sim.send_cmd('SIM DIST 30'); rig.pump(1.4)
        k = rig.last_tick(); rig.pump(5.7)
        edge = [t for t in rig.trace if t['tick']>k]
        edge_ok = bool(edge and edge[-1]['tick']-k>=5000 and all(t['distok'] and t['dist']==30 and not t['near'] for t in edge))
        sim.send_cmd('SIM DIST 29'); rig.pump(3.5)
        sim.send_cmd('SIM DIST 0'); gap = rig.pump(1.1)
        k = rig.last_tick(); sim.send_cmd('SIM DIST 29'); rig.pump(3.4)
        after = [t for t in rig.trace if t['tick']>k]
        reset_ok = bool(not gap['distok'] and after and after[-1]['distok'] and after[-1]['dist']==29 and not any(t['near'] for t in after))
        triggered = rig.wait_for(lambda t:t['near']==1,5,k)
        delay = triggered['tick']-k if triggered else None
        record('TC-14','距离边界与中断后重新计时',bool(edge_ok and reset_ok and delay and 5000<=delay<7000),
               f"30cm frames={len(edge)}, gap reset={reset_ok}, renewed 29cm alarm={delay}ms")
        results['metrics']['threshold']={'edge_ok':edge_ok,'gap_reset':reset_ok,'renewed_alarm_ms':delay}
        sim.send_cmd('SIM DIST 55'); t_k = rig.pump(1.3)
        results['kernel'] = {'heap_total': 24576, 'heap_free': t_k['heap'], 'heap_peak': t_k['hpeak'], 'stack_pct': t_k['stk'],
                             'rtc_source': t_k.get('rtcsrc'), 'eeprom_cfg_loaded': t_k.get('cfg')}
        results['status_sample'] = status_lines
        results['tests'].sort(key=lambda row:row['id'])
        results['telemetry_frames'] = len(rig.trace)
        (DATA_DIR / 'sil_verification_summary.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
        (DATA_DIR / 'telemetry_trace.json').write_text(json.dumps(rig.trace), encoding='utf-8')

        make_plots(results, rig.trace)
        (DATA_DIR / 'oled_frames.json').write_text(json.dumps({k: bytes(v).hex() for k,v in rig.oled.items() if k.startswith('page')},indent=2),encoding='utf8')
        render_oled_snapshots(rig.oled)
        n_pass = sum(1 for t in results['tests'] if t['pass'])
        print(f'[SUMMARY] {n_pass}/{len(results["tests"])} test cases passed; {len(rig.trace)} telemetry frames.')
        for s in (rig.sim, rig.console, rig.bt):
            s.close()
        if n_pass != len(results['tests']):
            raise SystemExit(1)
    finally:
        try:
            proc.stdin.write(b'quit\n'); proc.stdin.flush(); proc.wait(timeout=4)
        except Exception:
            proc.kill()


def make_plots(res, trace):
    m = res['metrics']
    # Figure A: static dimming curve vs model, and step response
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 4.3), dpi=220)
    c = m['dimming_curve']
    xs = [d['ambient_lux'] for d in c]
    a1.plot(xs, [d['expected_pct'] for d in c], '--', color='#94a3b8', lw=1.6, label='理论值 D=(500-E_amb)/k')
    a1.plot(xs, [d['duty_pct'] for d in c], 'o', color='#1d4ed8', ms=6, label='固件输出占空比 (仿真)')
    a1r = a1.twinx()
    a1r.plot(xs, [d['desk_lux_model'] for d in c], 's-', color='#059669', ms=4, lw=1.4, label='桌面照度模型 E_amb+kD')
    a1r.axhline(500, color='#dc2626', ls=':', lw=1.2)
    a1r.set_ylim(300, 700)
    a1.set_xlabel('环境照度 E_amb (lx)'); a1.set_ylabel('PWM 占空比 D (%)'); a1r.set_ylabel('桌面照度模型 (lx)', color='#059669')
    a1.set_title('(a) 前馈调光静态特性 (k = 6 lx/%)', fontsize=11, fontweight='bold')
    h1, l1 = a1.get_legend_handles_labels(); h2, l2 = a1r.get_legend_handles_labels()
    a1.legend(h1 + h2, l1 + l2, fontsize=8, loc='upper right'); a1.grid(alpha=0.3)

    st = m['dimming_step']
    a2.step([s['t_ms'] for s in st['samples']], [s['duty'] for s in st['samples']], where='post', color='#1d4ed8', lw=2)
    a2.axvline(0, color='#dc2626', ls='--', lw=1.1, label='环境照度阶跃 520→100 lx')
    a2.axhline(st['duty_final'], color='#94a3b8', ls=':', lw=1.1)
    ideal = int((500 - st['to_lux']) / LAMP_GAIN)
    a2.axhline(ideal, color='#f59e0b', ls='--', lw=1.0, label=f'理论稳态 {ideal}%')
    a2.set_xlim(-200, 1800)
    a2.set_xlabel('相对阶跃时刻 t (ms, MCU 节拍)'); a2.set_ylabel('PWM 占空比 (%)')
    a2.set_title(f"(b) 阶跃响应: 10-90% 上升 {st['rise_10_90_ms']} ms, 稳态 {st['duty_final']}% (死区 ±3%)", fontsize=10.5, fontweight='bold')
    a2.legend(fontsize=8.5); a2.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG_DIR / 'fig_dimming_static_step.png', dpi=220); plt.close(fig)

    # Figure B: hysteresis + near-eye latency distribution
    fig, (b1, b2) = plt.subplots(1, 2, figsize=(11.5, 4.3), dpi=220)
    tt = m['temperature']['trace']
    idx = list(range(1, len(tt) + 1))
    b1.plot(idx, [d['temp_c'] for d in tt], 'o-', color='#d97706', lw=2, label='注入温度 (℃)')
    b1.axhline(28.5, color='#dc2626', ls='--', lw=1.1, label='开启阈值 28.5℃')
    b1.axhline(26.5, color='#2563eb', ls='--', lw=1.1, label='关闭阈值 26.5℃')
    b1r = b1.twinx()
    b1r.step(idx, [d['fan'] for d in tt], where='mid', color='#0891b2', lw=2, label='风扇状态')
    b1r.set_ylim(-0.2, 1.4); b1r.set_yticks([0, 1]); b1r.set_yticklabels(['OFF', 'ON'])
    b1.set_xlabel('测试步序'); b1.set_ylabel('温度 (℃)')
    b1.set_title('(a) DS18B20 双阈值回差 (2.0℃ 回差带)', fontsize=11, fontweight='bold')
    b1.legend(fontsize=8, loc='upper left'); b1.grid(alpha=0.3)

    ne = m['near_eye']
    b2.bar(range(1, len(ne['latency_ms']) + 1), [v / 1000 for v in ne['latency_ms']], color='#10b981', width=0.55)
    b2.axhline(5.0, color='#dc2626', ls='--', lw=1.2, label='持续判据 5.0 s')
    for i, v in enumerate(ne['latency_ms']):
        b2.text(i + 1, v / 1000 + 0.08, f'{v/1000:.2f}', ha='center', fontsize=9)
    b2.set_ylim(0, 7); b2.set_xlabel('长时低头试次 (21 cm)'); b2.set_ylabel('告警触发时延 (s)')
    b2.set_title(f"(b) 近眼告警时延; 短时低头误报 {ne['false_alarms']}/5, 毛刺误报 {ne['spike_alarms']}/10",
                 fontsize=10.5, fontweight='bold')
    b2.legend(fontsize=8.5); b2.grid(axis='y', alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG_DIR / 'fig_hysteresis_and_posture.png', dpi=220); plt.close(fig)

    # Figure C: full-session timeline + stack watermarks
    fig, (c1, c2) = plt.subplots(1, 2, figsize=(11.5, 4.2), dpi=220)
    tk0 = trace[0]['tick']
    ts = [(d['tick'] - tk0) / 1000 for d in trace]
    c1.plot(ts, [d['bright'] for d in trace], color='#2563eb', lw=1.1, label='PWM 占空比 (%)')
    c1.plot(ts, [min(d['dist'], 160) if d['distok'] else float('nan') for d in trace], color='#059669', lw=1.1, label='滤波距离 (cm)')
    c1.plot(ts, [d['temp'] / 10 for d in trace], color='#d97706', lw=1.1, label='温度 (℃)')
    c1.fill_between(ts, 0, [100 if d['near'] else 0 for d in trace], color='#ef4444', alpha=0.15, step='post', label='近眼告警')
    c1.set_xlabel('MCU 运行时间 (s)'); c1.set_title('(a) 仿真遥测时间线（距离缺口为无有效回波）', fontsize=11, fontweight='bold')
    c1.legend(fontsize=7.5, loc='upper right', ncol=2); c1.grid(alpha=0.3)
    names = ['Light', 'Temp', 'Posture', 'Pomo', 'UI', 'Comm']
    sizes = ['1.5K', '1.5K', '1.5K', '1.5K', '2.0K', '2.5K']
    pcts = [int(x) for x in res['kernel']['stack_pct'].split('/')]
    bars = c2.bar([f'{n}\n({s})' for n, s in zip(names, sizes)], pcts,
                  color=['#3b82f6', '#10b981', '#06b6d4', '#8b5cf6', '#f59e0b', '#ec4899'], width=0.55)
    for b, v in zip(bars, pcts):
        c2.text(b.get_x() + b.get_width() / 2, v + 1.5, f'{v}%', ha='center', fontsize=9, fontweight='bold')
    c2.axhline(80, color='#dc2626', ls='--', lw=1.1, label='80% 设计上限')
    c2.set_ylim(0, 100); c2.set_ylabel('栈峰值占用 (%)')
    c2.set_title('(b) LiteOS-M 任务栈峰值水位 (LOS_TaskInfoGet)', fontsize=11, fontweight='bold')
    c2.legend(fontsize=8.5); c2.grid(axis='y', alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG_DIR / 'fig_sil_timeline_and_kernel.png', dpi=220); plt.close(fig)


def render_oled_snapshots(frames):
    from PIL import Image, ImageDraw, ImageFont
    f_cap = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 15)
    items = [
        ('page0_normal',     '(a) 正常首页 · 450 lx / 55 cm'),
        ('page0_near_alarm', '(b) 低头 <30 cm 满 5 s 反白告警态'),
        ('page1_pomodoro',   '(c) 番茄钟专注倒计时页'),
        ('page2_kernel',     '(d) OpenHarmony LiteOS-M 内核监控页'),
    ]
    canvas = Image.new('RGB', (610, 366), (15, 23, 42))
    draw = ImageDraw.Draw(canvas)
    coords = [(24, 18), (322, 18), (24, 194), (322, 194)]
    for (k, label), (ox, oy) in zip(items, coords):
        fb = frames.get(k, bytes(1024))
        draw.rounded_rectangle([ox - 6, oy - 6, ox + 262, oy + 134], radius=8, fill=(5, 10, 20), outline=(56, 189, 248), width=2)
        for y in range(64):
            page, bit = y >> 3, 1 << (y & 7)
            for x in range(128):
                if fb[page * 128 + x] & bit:
                    col = (250, 204, 21) if y < 11 else (56, 235, 255)
                    for dx in (0, 1):
                        for dy in (0, 1):
                            canvas.putpixel((ox + x * 2 + dx, oy + y * 2 + dy), col)
        tw = draw.textlength(label, font=f_cap)
        draw.text((ox + 128 - tw / 2, oy + 140), label, fill=(226, 232, 240), font=f_cap)
    canvas.save(FIG_DIR / 'fig_oled_four_views.png')


if __name__ == '__main__':
    main()
