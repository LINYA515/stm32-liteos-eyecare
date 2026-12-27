"""Offline CANHub receive and independent watchdog reset test of the Keil image."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from gateway import RENODE_EXE, parse_tel

AXF = HERE.parents[1] / 'firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf'
OUT = HERE / 'output'


def run(folder):
    # Keep the same CPU, observer, hub and AXF. Use file backends instead of TCP.
    setup = (HERE.parent / 'run_eyecare.resc').read_text('utf-8').replace('$ORIGIN/', '$ORIGIN/../../')
    commands = [ln for ln in setup.splitlines() if ln and not ln.startswith(
        ('emulation CreateServerSocketTerminal', 'connector Connect sysbus.usart', 'machine SetAdvance', 'start'))]
    commands += ['machine SetAdvanceImmediately true', 'usart1 CreateFileBackend $ORIGIN/uart1.txt',
                 'usart4 CreateFileBackend $ORIGIN/uart4.txt', 'emulation RunFor "1.5"']
    inputs = []

    def send(text, wait, port=4):
        inputs.append(dict(uart=port, command=text, wait_s=wait))
        for ch in (text + '\r').encode('ascii'):
            commands.extend([f'usart{port} WriteChar {ch}', 'emulation RunFor "0.001"'])
        commands.append(f'emulation RunFor "{wait}"')

    send('SIM DIST 55', 0.4)
    send('SIM TEMP 254', 0.5)
    send('SIM LUX 80', 1.5)
    send('GUARD', 0.2, 1)
    send('SIM CAN 1', 0.4)
    send('SIM NTC 1100', 0.4)
    send('SIM NTC 0', 0.4)
    send('SIM TEMP 320', 1.0)
    send('SIM DIST 0', 1.0)
    send('SIM DIST 55', 1.0)
    send('SIM CAN 0', 0.3)
    send('GUARD', 0.2, 1)
    commands += ['echo "IWDG_PR_RLR"', 'sysbus ReadDoubleWord 0x40003004',
                 'sysbus ReadDoubleWord 0x40003008']
    send('SIM WDG ONCE', 0.7)
    send('GUARD', 3.0, 1)
    send('GUARD', 5.2, 1)
    # No reset command or second LoadELF. Test the running application after reboot.
    send('SIM DIST 55', 0.8)
    send('GUARD', 0.2, 1)
    commands += ['echo "CSR_AFTER_CLEAR"', 'sysbus ReadDoubleWord 0x40021024', 'echo "END"', 'quit']
    path = folder / 'run.resc'
    path.write_text('\n'.join(commands) + '\n', 'utf-8')
    proc = subprocess.run([str(RENODE_EXE), '--disable-gui', '--console', str(path)],
                          cwd=folder, env={**os.environ, 'EYECARE_EVENTS': str(folder / 'events.txt')},
                          input=b'quit\n', stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=120, check=True)
    monitor = proc.stdout.decode('utf-8', 'replace').replace('\r', '')
    if 'END\n' not in monitor:
        raise RuntimeError(monitor[-1600:])
    pr, rlr = [int(line, 0) for line in monitor.split('IWDG_PR_RLR\n')[1].splitlines()[:2]]
    cleared = int(monitor.split('CSR_AFTER_CLEAR\n')[1].splitlines()[0], 0)
    logs = {name: (folder / f'{name}.txt').read_text('ascii') for name in ('events', 'uart1', 'uart4')}
    return inputs, pr, rlr, cleared, logs


def rows(text, tag):
    return [{k: int(v) for k, v in (item.split('=') for item in ln.split()[1:])}
            for ln in text.splitlines() if ln.startswith(f'[{tag}] ')]


def analyze(logs, pr, rlr, cleared):
    events, console, sim = (logs[k] for k in ('events', 'uart1', 'uart4'))
    tx, rx = rows(sim, 'CAN'), rows(events, 'RX')
    tel = [parse_tel(ln) for ln in sim.splitlines() if ln.startswith('$TEL,')]
    guards, boots = rows(console, 'GUARD'), rows(console, 'RESET')
    for frame in rx:
        flags, cap, bright, fan = frame['event'].to_bytes(4, 'little')
        frame.update(flags=flags, cap=cap, bright=bright, fan=fan)
    samples = {(q['near'] | q['sed'] << 1 | q['tfault'] << 2 | (1 - q['distok']) << 3,
                q['cap'], q['bright'], q['fan']) for q in tel}
    states = [(q['flags'], q['cap'], q['bright'], q['fan']) for q in rx]
    can_checks = {
        'tx_rx_match': len(tx) == len(rx) > 0 and all(
            a['ok'] == 1 and a['event'] == b['event'] and a['seq'] == b['seq'] == i
            for i, (a, b) in enumerate(zip(tx, rx), 1)),
        'standard_frames': all(q['id'] == 0x321 and q['dlc'] == 4 for q in rx),
        'matches_telemetry': all(state in samples for state in states),
        'thermal_fan_echo': states == [(0, 100, 70, 0), (0, 40, 40, 0), (0, 10, 10, 0),
                                       (0, 10, 10, 1), (8, 10, 10, 1), (0, 10, 10, 1)],
        'silent_loopback': len(guards) == 5 and all(q['can'] == 1 for q in guards) and len(rx) == len(tx),
    }
    [fault] = rows(sim, 'WDG')
    [timeout] = rows(events, 'TIMEOUT')
    [reset] = rows(events, 'REBOOT')
    before, after = events.split('[REBOOT]')
    feeds, resumed = rows(before, 'FEED'), rows(after, 'FEED')
    elapsed = reset['ms'] - feeds[-1]['ms']
    checks = {
        'iwdg_setup': (pr, rlr) == (6, 999),
        'heartbeat_omitted': fault['task'] == 0 and fault['feeds'] == feeds[-1]['n']
                             == guards[2]['feeds'] == guards[3]['feeds'],
        'counter_expired': timeout == reset and reset['iwdg'] == 1 and abs(elapsed - 6400) <= 10,
        'reset_flag': boots == [dict(csr=3, iwdg=0), dict(csr=0x20000003, iwdg=1)] and cleared == 3,
        'kernel_restarted': console.count('[BOOT]') == 2 and
                            sum(b['tick'] < a['tick'] for a, b in zip(tel, tel[1:])) == 1,
        'feeding_resumed': len(resumed) >= 3 and resumed[0]['n'] == 1 and
                           resumed[-1]['n'] == len(resumed) and tel[-1]['distok'] == 1 and tel[-1]['dist'] == 55,
    }
    can = dict(transmitted=tx, frames=rx, checks=can_checks)
    watchdog = dict(pr=pr, rlr=rlr, feeds=len(feeds), last_feed_ms=feeds[-1]['ms'],
                    reset_ms=reset['ms'], elapsed_ms=elapsed, csr=boots[-1]['csr'], iwdg=boots[-1]['iwdg'],
                    csr_after_clear=cleared, resumed=len(resumed), checks=checks)
    return can, watchdog


def main():
    digest = sha256(AXF.read_bytes()).hexdigest()
    with TemporaryDirectory(dir=HERE) as tmp:
        inputs, pr, rlr, cleared, logs = run(Path(tmp))
    if digest != sha256(AXF.read_bytes()).hexdigest():
        raise RuntimeError('Firmware changed during the run.')
    can, watchdog = analyze(logs, pr, rlr, cleared)
    checks = {**can['checks'], **watchdog['checks']}
    result = dict(axf_sha256=digest, inputs=inputs, can=can, watchdog=watchdog, checks=checks)
    OUT.mkdir(exist_ok=True)
    for key, body in logs.items():
        (OUT / f'{key}.txt').write_text(body, 'ascii')
    (OUT / 'summary.json').write_text(json.dumps(result, indent=2) + '\n', 'utf-8')
    print(digest, can['frames'], watchdog, sep='\n')
    if not all(checks.values()):
        raise SystemExit('Failed: ' + ', '.join(k for k, passed in checks.items() if not passed))
    print('PASS', len(checks))


if __name__ == '__main__':
    main()
