"""Build the course source archive from the working revision and check its inputs."""
from pathlib import Path
import hashlib
from image_check import matches_image
import json
import posixpath
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '交付物/程序工程_智能护眼学习桌面伴侣_LiteOSM_工程定稿版.zip'
MDK = 'firmware/MDK-ARM'
AXF = MDK + '/Objects/EyeCare_LiteOSM.axf'


def inputs():
    yield from ['README.md', 'README.en.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md', 'hardware/layout/THREE-LICENSE.txt']
    for p in sorted((ROOT / 'docs/media').glob('*')):
        if p.suffix.lower() in {'.png', '.svg', '.gif'}:
            yield p.relative_to(ROOT).as_posix()
    for p in sorted((ROOT / '交付物').rglob('*')):
        if '9分钟答辩' in p.parts:
            continue
        if p.is_file() and not p.name.startswith('~') and p.suffix in {'.md', '.srt', '.mp4', '.pdf', '.docx'}:
            yield p.relative_to(ROOT).as_posix()
    yield '启动虚拟硬件实验平台.bat'
    for folder in ['firmware', 'simulation']:
        for p in sorted((ROOT / folder).rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts:
                continue
            rel = p.relative_to(ROOT).as_posix()
            if rel.startswith(MDK + '/') or p.suffix.lower() in {'.exe', '.pyc', '.log'}:
                continue
            yield rel
    for name in ['build.log', 'EyeCare_LiteOSM.uvprojx', 'EyeCare_LiteOSM.uvoptx',
                 'startup_stm32f103xe_los.s', 'stm32f103zc_los.sct',
                 'Listings/EyeCare_LiteOSM.map', 'Objects/EyeCare_LiteOSM.axf',
                 'Objects/EyeCare_LiteOSM.hex']:
        yield MDK + '/' + name
    for name in ['verify_all.py', 'compare_echo.py', 'baseline/original.axf',
                 'check_guard.py', 'check_ntc.cjs', 'check_validation.cjs', 'check_board.cjs', 'check_scenarios.cjs', 'check_demo.cjs', 'report/plates.py', 'report/placement.py',
                 'report/placement.cjs', 'report/front_forms.xml', 'image_check.py', 'build_course_report.py',
                 'export_pdf.ps1', 'package_submission.py', 'layout/board.js',
                 'layout/geometry.js', 'layout/live-board.js',
                 'layout/board.template', 'layout/bundle.cjs', 'layout/capture.cjs', 'layout/package.json']:
        yield 'tests/' + name
    for name in ['image_provenance.json', 'sil_verification_summary.json', 'telemetry_trace.json',
                 'exported_history.csv', 'echo_before.json', 'echo_after.json',
                 'guard.json', 'ntc_web.json', 'validation.json', 'web_verification.json', 'demo_verification.json', 'web_session.csv', 'oled_frames.json']:
        yield 'tests/results/' + name
    for name in ['实板接线与标定记录.md', '答辩演讲稿与演示脚本.md', 'defect_log.md']:
        yield 'docs/' + name
    for name in ['ui_validation', 'ui_ntc', 'ui_session', 'ui_mobile', 'ui_noecho']:
        yield 'docs/figures/' + name + '.png'
    for p in sorted((ROOT / 'docs/工程插图').glob('*')):
        if p.suffix.lower() in {'.svg', '.png'}:
            yield p.relative_to(ROOT).as_posix()
    for name in ['EyeCare_ZC/EyeCare_ZC.ioc', 'CubeMX_Pinout.csv', 'STM32F103ZCT6_pins.csv',
                 'STM32F103ZCT6_pins.json', 'CubeMX验证摘要.json', '核验记录.md',
                 'layout/StudyBoard.html', 'layout/StudyBoard.glb', 'layout/placements.json']:
        yield 'hardware/' + name


def crc32_stm32(payload):
    crc = 0xffffffff
    for offset in range(0, len(payload), 4):
        crc ^= int.from_bytes(payload[offset:offset + 4].ljust(4, b'\0'), 'big')
        for _ in range(32):
            crc = ((crc << 1) ^ (0x04c11db7 if crc & 0x80000000 else 0)) & 0xffffffff
    return crc


def check_csv(payload, row):
    lines = payload.splitlines(keepends=True)
    assert lines[0] == b'seq,rtc_time,ambient_lux,brightness_pct,dist_cm,temp_c,fan_on,pomo_state,alarm_flags\r\n'
    assert 0 < row['rows'] == len(lines) - 1 and len(payload) == row['bytes']
    assert all(line.endswith(b'\r\n') and line.count(b',') == 8 for line in lines)
    assert row['device'] == row['reference'] == crc32_stm32(payload) and row['valid']
    changed = bytearray(payload)
    changed[-3] ^= 1
    assert row['bit_flipped'] == crc32_stm32(changed) != row['device']
    assert row['last_row_removed'] == crc32_stm32(b''.join(lines[:-1])) != row['device']


def check_diagnostics(read, diag):
    can, wdg = diag['can'], diag['watchdog']
    assert len(diag['checks']) == 11 and all(diag['checks'].values())
    assert diag['checks'] == {**can['checks'], **wdg['checks']}
    assert len(can['checks']) == 5 and len(wdg['checks']) == 6
    def records(file, tag):
        lines = read('simulation/diagnostics/output/' + file + '.txt').decode('ascii').splitlines()
        return [{k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', line)}
                for line in lines if line.startswith('[' + tag + '] ')]
    tx, rx = records('uart4', 'CAN'), records('events', 'RX')
    assert tx == can['transmitted'] and len(tx) == len(rx) == len(can['frames']) > 0
    for i, (sent, received, decoded) in enumerate(zip(tx, rx, can['frames']), 1):
        assert sent['ok'] == 1 and sent['seq'] == received['seq'] == i
        assert received['id'] == 0x321 and received['dlc'] == 4 and received['event'] == sent['event']
        flags, cap, bright, fan = received['event'].to_bytes(4, 'little')
        assert decoded == dict(received, flags=flags, cap=cap, bright=bright, fan=fan)
    assert [f['cap'] for f in can['frames'][:3]] == [100, 40, 10]
    assert [f['flags'] & 8 for f in can['frames'][-2:]] == [8, 0]
    assert (wdg['pr'], wdg['rlr'], wdg['csr_after_clear']) == (6, 999, 3)
    assert wdg['iwdg'] == 1 and wdg['csr'] & (1 << 29)
    assert records('uart1', 'RESET')[-1] == dict(csr=wdg['csr'], iwdg=1)
    assert records('uart4', 'WDG') == [dict(task=0, feeds=wdg['feeds'])]
    assert records('events', 'TIMEOUT') == records('events', 'REBOOT') == [dict(iwdg=1, ms=wdg['reset_ms'])]
    feeds = records('events', 'FEED')
    assert len(feeds) == wdg['feeds'] + wdg['resumed'] and wdg['resumed'] >= 3
    assert feeds[wdg['feeds'] - 1] == dict(n=wdg['feeds'], ms=wdg['last_feed_ms'])
    assert feeds[wdg['feeds']]['n'] == 1 and feeds[wdg['feeds']]['ms'] >= wdg['reset_ms']
    assert abs(wdg['elapsed_ms'] - 6400) <= 10 and wdg['elapsed_ms'] == wdg['reset_ms'] - wdg['last_feed_ms']


def check_validation(data):
    assert not data['errors']
    samples = data['crc']
    assert [s['stage'] for s in samples] == ['ok', 'bad', 'ok']
    for s in samples:
        assert 0 < s['rows'] == s['expectedRows'] and 0 < s['bytes'] == s['expectedBytes']
        assert (s['local'] == s['remote']) == s['download'] == (s['stage'] == 'ok')
        assert s['changed'] == (s['stage'] == 'bad')
    assert all(samples[0][k] == samples[1][k] for k in ('remote', 'bytes', 'rows'))
    assert re.fullmatch(r'[0-9a-f]{64}', data['csv_sha256'])
    assert [f['cap'] for f in data['frames']] == [100, 40, 100]
    for row in data['frames']:
        frame = row['frame']
        assert frame['id'] == 0x321 and frame['dlc'] == 4 and row['rx'] == row['tx'] == frame['event']
        assert row['cap'] == (row['rx'] >> 8) & 255
        assert row['bright'] == (row['rx'] >> 16) & 255 == min(70, row['cap'])
    wdg = data['wdg']
    assert wdg['csr'] & (1 << 29) and wdg['tickAfter'] < wdg['tick'] and wdg['stalled'] > 0
    tags = [key for _, key, _ in wdg['log']]
    assert tags.index('WDG') < tags.index('TIMEOUT') < tags.index('REBOOT') < tags.index('resumed')
    assert wdg['log'][tags.index('WDG')][2] == dict(task=0, feeds=wdg['stalled'])
    assert 6000 < wdg['timeoutMs'] < 6800


def check(z):
    assert z.testzip() is None
    prefix = ROOT.name + '/'
    files = {name.removeprefix(prefix) for name in z.namelist()}
    assert len(files) == len(z.namelist())
    def read(path):
        return z.read(prefix + path)
    def digest(path):
        return hashlib.sha256(read(path)).hexdigest()
    def load(name):
        return json.loads(read('tests/results/' + name + '.json'))
    for base, names in {
        'simulation': ('gateway.py', 'run_eyecare.resc', 'stm32f103zc_eyecare.repl'),
        'simulation/web': ('index.html', 'app.js', 'terms.js', 'validation.js', 'validation.css'),
        'simulation/diagnostics': ('DeskObserver.cs', 'observer.repl', 'check_diagnostics.py'),
        'simulation/diagnostics/output': ('events.txt', 'uart1.txt', 'uart4.txt', 'summary.json'),
        'simulation/peripherals': ('check_rtc.py', 'check_bus.py', 'BusCapture.cs', 'ClockCounter.cs'),
        'simulation/peripherals/output': ('bus.json', 'rtc.json', 'monitor.txt', 'bus_uart1.txt',
                                          'bus_uart3.txt', 'bus_uart4.txt', 'lse_uart4.txt',
                                          'lsi_uart4.txt', 'frozen_uart4.txt'),
        'simulation/walkthrough': ('commands.csv', 'guard.csv', 'history.csv', 'telemetry.csv', 'validation.json'),
        'tests': ('check_validation.cjs', 'results/validation.json'),
    }.items():
        for name in names:
            path = base + '/' + name
            assert path in files and read(path), path
    assert read('docs/figures/ui_validation.png').startswith(b'\x89PNG\r\n\x1a\n')
    proj = ET.fromstring(read(MDK + '/EyeCare_LiteOSM.uvprojx'))
    def resolve(s):
        return posixpath.normpath(MDK + '/' + s.replace('\\', '/'))
    deps = [resolve(n.text) for tag in ['FilePath', 'ScatterFile'] for n in proj.iter(tag) if n.text]
    for d in deps:
        assert d in files, d
    dirs = [resolve(v) for n in proj.iter('IncludePath') if n.text for v in n.text.split(';') if v]
    for d in dirs:
        assert any(f.startswith(d + '/') for f in files), d
    for f in files:
        if f.endswith('.md'):
            contents = read(f).decode('utf-8')
            urls = re.findall(r'\]\(([^)]+)\)', contents)
            urls += re.findall(r'(?:href|src)="([^"]+)"', contents)
            for url in urls:
                if '://' not in url and not url.startswith('#'):
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(f),url.split('#')[0]))
                    assert target in files, (f, target)
    result = load('sil_verification_summary')
    def matches(record, path=AXF):
        return matches_image(read(path), record['axf_sha256'], path, load('image_provenance'))
    assert matches(result) and matches(load('echo_after'))
    assert matches(load('echo_before'), 'tests/baseline/original.axf')
    assert result['telemetry_frames'] == len(load('telemetry_trace'))
    assert len(result['tests']) == 14 and all(t['pass'] for t in result['tests'])
    check_csv(read('tests/results/exported_history.csv'), result['metrics']['csv_crc'])
    diag = json.loads(read('simulation/diagnostics/output/summary.json'))
    validation = load('validation')
    assert matches(diag) and matches(validation)
    check_diagnostics(read, diag)
    check_validation(validation)
    evidence = json.loads(read('simulation/model/output/summary.json'))
    assert matches(evidence)
    assert len(evidence['checks']) == 10 and all(evidence['checks'].values())
    rtc = json.loads(read('simulation/peripherals/output/rtc.json'))
    bus = json.loads(read('simulation/peripherals/output/bus.json'))
    assert matches(rtc) and matches(bus)
    assert [c['rtcsrc'] for c in rtc['cases']] == [1, 2, 0]
    assert [c['cnt_after'] for c in rtc['cases']] == [86402, 86402, 86398]
    assert all(c['time_sequence'] == ['23:59:58', '23:59:59', '00:00:00', '00:00:01']
               for c in rtc['cases'])
    assert len(bus['checks']) == 10 and all(bus['checks'].values())
    guard = load('guard')
    assert matches(guard) and len(guard['cases']) == 10
    assert all(c['can'] and c['valid'] and c['dac'] == (4095 * c['bright'] + 50) // 100
               for c in guard['cases'])
    assert not load('ntc_web')['errors'] and len(load('ntc_web')['steps']) == 6
    assert not load('web_verification')['errors'] and len(load('web_verification')['scenes']) == 4
    demo = load('demo_verification')
    assert len(demo['phases']) == 8 and demo['finished'] and demo['history']
    assert all(demo['seen'][key] for key in ('near', 'echo', 'standby', 'fault', 'break'))
    walk = json.loads(read('simulation/walkthrough/validation.json'))
    assert matches(walk)
    events = walk['events']
    assert [v['values']['stage'] for v in events if v['event'] == 'CRC'] == ['ok', 'bad', 'ok']
    original = read('simulation/walkthrough/history.csv')
    copy = bytearray(original)
    copy[copy.index(b'\n') + 1] ^= 1
    retry = walk['reexport_csv'].encode('ascii')
    samples = [v['values'] for v in events if v['event'] == 'CRC']
    for sample, payload in zip(samples, [original, copy, retry]):
        assert sample['bytes'] == len(payload) and sample['rows'] == payload.count(b'\n') - 1
        assert sample['local'] == crc32_stm32(payload)
        assert sample['remote'] == crc32_stm32(retry if payload is retry else original)
        op = '=' if sample['stage'] == 'ok' else '≠'
        assert sample['last'].endswith(f"0x{sample['remote']:08X} {op} 0x{sample['local']:08X}")
    assert any(v['event'] == 'RX' and v['values']['id'] == 0x321 for v in events)
    assert [v['event'] for v in events if v['event'] in ('WDG', 'TIMEOUT', 'REBOOT', 'resumed')] == [
        'WDG', 'TIMEOUT', 'REBOOT', 'resumed']
    pins = json.loads(read('hardware/STM32F103ZCT6_pins.json'))
    assert sorted(p['position'] for p in pins) == list(range(1, 145))
    assert read('hardware/layout/StudyBoard.glb').startswith(b'glTF')
    assert digest('docs/工程插图/05_06_web.png') == digest('docs/figures/ui_noecho.png')
    print(f"Checked {len(files)} files, {len(deps)-1} source paths, linker script, "
          f"{len(dirs)} include paths, document links and AXF identities.")


if __name__ == '__main__':
    OUT.parent.mkdir(exist_ok=True)
    with ZipFile(OUT, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
        for f in inputs():
            archive.write(ROOT / f, ROOT.name + '/' + f)
    with ZipFile(OUT) as archive:
        check(archive)
    print(OUT.name, OUT.stat().st_size, 'bytes')
