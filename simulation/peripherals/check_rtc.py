"""Run the Keil AXF with a clocked, alternate-clock and frozen F1 RTC in Renode."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from gateway import RENODE_EXE, parse_tel

AXF = HERE.parents[1] / 'firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf'
BOARD = HERE.parent / 'stm32f103zc_eyecare.repl'
OUT = HERE / 'output'
SET_TIME = 'TIME 23:59:58'


def run_case(folder, name, hz, source):
    # Keep the existing web and pin benches untouched. Only this bench has an RTC.
    lines = BOARD.read_text('utf-8').splitlines()
    platform = ['rtc: Timers.ClockCounter @ sysbus 0x40002800']
    for line in lines:
        if '"RTC_CRL"' in line:
            continue
        if name == 'lsi' and '"RCC_BDCR"' in line:
            # LSERDY=0 forces the real firmware to wait, then choose LSI.
            line = line.replace('0x00008103', '0x00000000')
        platform.append(line)
    (folder / 'board.repl').write_text('\n'.join(platform) + '\n', 'utf-8')

    wait = 6.2 if name == 'lsi' else 3.7
    cmds = ['using sysbus', 'include $ORIGIN/../ClockCounter.cs', 'logLevel 3',
            'mach create "ClockBench"', 'machine LoadPlatformDescription $ORIGIN/board.repl',
            'sysbus LoadELF $ORIGIN/../../../firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf',
            'cpu VectorTableOffset 0x08000000', 'cpu PerformanceInMips 72',
            'machine SetAdvanceImmediately true', 'usart4 CreateFileBackend $ORIGIN/uart4.log',
            'usart3 CreateFileBackend $ORIGIN/uart3.log', f'rtc Frequency {hz}',
            f'emulation RunFor "{wait}"', 'echo "BEFORE"', 'rtc Divider', 'rtc Counter', 'rtc Writes']
    for ch in (SET_TIME + '\r').encode('ascii'):
        cmds += [f'usart3 WriteChar {ch}', 'emulation RunFor "0.001"']
    cmds += ['emulation RunFor "4.2"', 'echo "AFTER"', 'rtc Counter', 'rtc Writes', 'quit']
    path = folder / 'test.resc'
    path.write_text('\n'.join(cmds) + '\n', 'utf-8')
    proc = subprocess.run([str(RENODE_EXE), '--disable-gui', '--console', str(path)],
                          cwd=folder, input=b'quit\n', stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=120, check=True)
    out = proc.stdout.decode('utf-8', 'replace').replace('\r', '')
    if 'AFTER\n' not in out:
        raise RuntimeError(out[-1600:])
    before, after = out.split('BEFORE\n')[1].split('AFTER\n')
    divider, initial, n0 = [int(x, 0) for x in before.splitlines()]
    counter, n1 = [int(x, 0) for x in after.splitlines()[:2]]
    reply = (folder / 'uart3.log').read_text('ascii').strip()
    uart = (folder / 'uart4.log').read_text('ascii')
    (OUT / f'{name}_uart4.txt').write_text(uart, 'ascii')
    samples = [parse_tel(line) for line in uart.splitlines() if line.startswith('$TEL,')]
    rows = [{k: q[k] for k in ('tick','rtcsrc','rtc')} for q in samples]
    post = next(i for i,q in enumerate(rows) if q['rtc'] == '23:59:58')
    times = list(dict.fromkeys(q['rtc'] for q in rows[post:]))
    assert post > 2 and rows[post-1]['rtcsrc'] == source and all(q['rtcsrc'] == source for q in rows[post:])
    assert divider == (40000 if source == 2 else 32768)
    assert (n0, n1) == (1, 2) and reply == 'OK RTC_SET'
    assert initial == 32400 if hz == 0 else initial >= 32403
    assert counter == (86398 if hz == 0 else 86402)
    assert times[:4] == ['23:59:58', '23:59:59', '00:00:00', '00:00:01']
    elapsed = [q['tick'] for i,q in enumerate(rows[post:], post) if q['rtc'] != rows[i-1]['rtc']]
    assert all(900 <= y-x <= 1100 for x,y in zip(elapsed[1:],elapsed[2:]))
    print(name, 'PRL', divider-1, 'counter', initial, '->', counter,
          'rtcsrc', rows[-1]['rtcsrc'], reply, times, 'PASS', flush=True)
    return dict(mode=name, input_hz=hz, prescaler=divider-1, cnt_before=initial,
                cnt_after=counter, cnt_writes=n1, rtcsrc=rows[-1]['rtcsrc'],
                response=reply, time_sequence=times, telemetry=rows)


def main():
    if not __debug__:
        raise SystemExit('Run without -O to keep assertions enabled.')
    if not RENODE_EXE.is_file():
        raise SystemExit('Set RENODE_EXE to Renode 1.17.1 (renode.exe).')
    OUT.mkdir(exist_ok=True)
    start = hashlib.sha256(AXF.read_bytes()).hexdigest()
    tests = []
    for mode, hz, src in [('lse',32768,1), ('lsi',40000,2), ('frozen',0,0)]:
        with TemporaryDirectory(dir=HERE) as tmp:
            tests.append(run_case(Path(tmp), mode, hz, src))
    assert hashlib.sha256(AXF.read_bytes()).hexdigest() == start
    summary = dict(axf_sha256=start, platform='Renode F1 RTC virtual counter, not oscillator measurements',
                   usart3_command=SET_TIME, virtual_seconds_after_command=4.2, cases=tests)
    (OUT / 'rtc.json').write_text(json.dumps(summary, indent=2)+'\n', 'utf-8')


if __name__ == '__main__':
    main()
