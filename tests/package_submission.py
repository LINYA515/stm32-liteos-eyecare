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
                 'check_guard.py', 'check_ntc.cjs', 'check_board.cjs', 'check_scenarios.cjs', 'check_demo.cjs', 'report/plates.py', 'report/placement.py',
                 'report/placement.cjs', 'report/front_forms.xml', 'image_check.py', 'build_course_report.py',
                 'export_pdf.ps1', 'package_submission.py', 'layout/board.js',
                 'layout/geometry.js', 'layout/live-board.js',
                 'layout/board.template', 'layout/bundle.cjs', 'layout/capture.cjs', 'layout/package.json']:
        yield 'tests/' + name
    for name in ['image_provenance.json', 'sil_verification_summary.json', 'telemetry_trace.json',
                 'exported_history.csv', 'echo_before.json', 'echo_after.json',
                 'guard.json', 'ntc_web.json', 'web_verification.json', 'demo_verification.json', 'web_session.csv', 'oled_frames.json']:
        yield 'tests/results/' + name
    for name in ['实板接线与标定记录.md', '答辩演讲稿与演示脚本.md', 'defect_log.md']:
        yield 'docs/' + name
    for name in ['ui_ntc', 'ui_session', 'ui_mobile', 'ui_noecho']:
        yield 'docs/figures/' + name + '.png'
    for p in sorted((ROOT / 'docs/工程插图').glob('*')):
        if p.suffix.lower() in {'.svg', '.png'}:
            yield p.relative_to(ROOT).as_posix()
    for name in ['EyeCare_ZC/EyeCare_ZC.ioc', 'CubeMX_Pinout.csv', 'STM32F103ZCT6_pins.csv',
                 'STM32F103ZCT6_pins.json', 'CubeMX验证摘要.json', '核验记录.md',
                 'layout/StudyBoard.html', 'layout/StudyBoard.glb', 'layout/placements.json']:
        yield 'hardware/' + name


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
