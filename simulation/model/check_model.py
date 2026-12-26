"""Run a deterministic Renode GPIO experiment without transmitting UART commands."""
from pathlib import Path
import csv
import hashlib
import json
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from gateway import RENODE_EXE, parse_tel

AXF = HERE.parents[1] / 'firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf'
OUTPUT = HERE / 'output'
# All event times below are nominal Renode virtual milliseconds.
DISTANCES = {0: 55, 3300: 21, 9700: 0, 10900: 155, 12100: 55}
KEYS = {900: 'E.kb1 Press', 904: 'E.kb1 Release',
        913: 'E.kb1 Press', 917: 'E.kb1 Release',
        1500: 'E.kb2 Press', 1570: 'E.kb2 Release',
        2100: 'D.kb3 Press', 2170: 'D.kb3 Release',
        2700: 'D.kb4 Press', 2770: 'D.kb4 Release'}
REGISTERS = {'gpioe_idr': 0x40011808, 'gpiod_idr': 0x40011408, 'gpiof_odr': 0x40011C0C,
             'tim1_ccr1': 0x40012C34, 'tim1_ccr2': 0x40012C38, 'tim1_ccr3': 0x40012C3C}


def run_board(tmp):
    commands = ['include $ORIGIN/../pinbench.resc', 'usart4 CreateFileBackend $ORIGIN/uart4.log']
    for irq in ('EXTI0', 'EXTI1', 'EXTI9_5', 'TIM8_CC'):
        # Observe GPIO input level at interrupt entry. Do not read CCR1 or
        # modify pending bits: the firmware itself must consume the capture.
        port = '0x40011008' if irq == 'TIM8_CC' else '0x40011408' if irq == 'EXTI9_5' else '0x40011808'
        label,code = ('CAP', '6') if irq == 'TIM8_CC' else ('IRQ', 'machine.SystemBus.ReadDoubleWord(0x40010414)')
        commands.append(f'cpu AddHook `sysbus GetSymbolAddress "{irq}_IRQHandler"` '
                        f'"print(\'{label} %d %d %d\' % (machine.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds, '
                        f'{code}, machine.SystemBus.ReadDoubleWord({port})))"')
    last = 0
    for ms in sorted(set(range(0, 13601, 100)) | set(KEYS) | {902,906,915,919,1510,2110,2710}):
        if ms > last:
            commands.append(f'emulation RunFor "{(ms-last)/1000:.3f}"')
        if ms in DISTANCES:
            commands.append(f'gpioPortC.rangefinder DistanceCm {DISTANCES[ms]}')
        if ms in KEYS:
            commands.append('gpioPort' + KEYS[ms])
        commands.append(f'echo "SNAP {ms}"')
        commands.extend(f'sysbus ReadDoubleWord 0x{x:08X}' for x in REGISTERS.values())
        commands.append('gpioPortF.led0 State')
        commands.append('gpioPortF.led1 State')
        last = ms
    commands += ['echo "TOTAL"', 'gpioPortC.rangefinder Triggers', 'gpioPortC.rangefinder ShortTriggers',
                 'gpioPortC.rangefinder MinTriggerUs', 'gpioPortC.rangefinder MaxTriggerUs', 'quit']
    script = tmp / 'measure.resc'
    script.write_text('\n'.join(commands)+'\n', encoding='utf-8')
    p = subprocess.run([str(RENODE_EXE), '--disable-gui', '--console', str(script)], cwd=tmp,
                       input=b'quit\n', stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120, check=True)
    raw = p.stdout.decode('utf-8', 'replace').replace('\r','')
    if 'TOTAL\n' not in raw:
        raise RuntimeError(raw[-1600:])
    trace = raw[raw.index('SNAP 0\n'):].split('TOTAL\n',1)
    stats = trace[1].splitlines()[:4]
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / 'monitor.txt').write_text(trace[0]+'TOTAL\n'+'\n'.join(stats)+'\n', encoding='utf-8')
    uart = (tmp / 'uart4.log').read_text(encoding='ascii')
    (OUTPUT / 'uart4.txt').write_text(uart,encoding='ascii')
    return trace[0], tuple(int(s, 0) for s in stats), [parse_tel(l) for l in uart.splitlines() if l.startswith('$TEL,')]


def save_csv(name, rows, fields=None):
    with (OUTPUT / (name+'.csv')).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields or list(rows[0]), extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def parse_trace(trace):
    irqs, edges, registers = [], [], []
    for t, bitmask, val in re.findall(r'IRQ (\d+) (\d+) (\d+)',trace):
        pin = int(bitmask).bit_length()-1
        irqs.append(dict(time_us=int(t),exti_line=pin,port='E' if pin<2 else 'D',pin=pin,idr_bit=(int(val)>>pin)&1))
    rise = None
    for t, val in re.findall(r'CAP (\d+) 6 (\d+)',trace):
        t = int(t)
        if int(val)&64:
            assert rise is None, 'duplicate capture rise'
            rise=t
        else:
            assert rise is not None, 'capture without rise'
            cm = DISTANCES[max(k for k in DISTANCES if k*1000 <= rise)]
            edges.append(dict(rise_us=rise,fall_us=t,width_us=t-rise,command_cm=cm))
            rise=None
    assert rise is None
    for block in trace.split('SNAP ')[1:]:
        values = block.splitlines()
        snap = {'time_ms':int(values[0])}
        snap.update({name:int(val,16) for name,val in zip(REGISTERS, values[1:7])})
        snap['gpiof_low']=snap.pop('gpiof_odr') & 0xFF
        for k in [0,1]:
            assert values[7+k] in ('True','False')
            snap[f'led{k}']=int(values[7+k]=='True')
        registers.append(snap)
    return irqs,edges,registers


def main():
    if not __debug__:
        raise SystemExit('Run Python without -O so the consistency checks are active.')
    if not RENODE_EXE.is_file():
        raise SystemExit('Set RENODE_EXE to Renode 1.17.1 (renode.exe).')
    axf_hash=hashlib.sha256(AXF.read_bytes()).hexdigest()
    with TemporaryDirectory(dir=HERE) as folder:
        trace, (total, short, min_us, max_us), tel = run_board(Path(folder))
    assert axf_hash == hashlib.sha256(AXF.read_bytes()).hexdigest(), 'firmware changed during test'
    irq,echo,reg=parse_trace(trace)
    save_csv('irq',irq)
    save_csv('echo',echo)
    save_csv('registers',reg)
    save_csv('telemetry',tel,'tick dist distok mode bright r g b pomo page mute leds tfault near seat seat_s'.split())
    snaps={d['time_ms']:d for d in reg}
    checks={
        'irq_order_and_low_level': [a['exti_line'] for a in irq]==[0,0,1,6,7] and all(a['idr_bit']==0 for a in irq),
        'kb1_bounce': 12900 <= irq[1]['time_us']-irq[0]['time_us'] <= 13100 and
                      [snaps[t]['gpioe_idr'] & 1 for t in (902,906,915,919)]==[0,1,0,1],
        'mode_once': tel[0]['mode']==0 and all(t['mode']==1 for t in tel if t['tick']>1100),
        'timer_compare_change': [snaps[t]['tim1_ccr1'] for t in (800,1800)]==[8,50],
        'focus_page_mute': any(t['pomo']=='FOCUS' and t['page']==1 and t['mute']==1 for t in tel),
        'gpio_leds': all(t['gpiof_low']&3==t['led0']+2*t['led1'] for t in reg)
                     and {0xAA,0x01}.issubset({t['gpiof_low'] for t in reg}),
        'capture_edges': short == 0 and min_us >= 10 and {t['command_cm'] for t in echo}=={21,55,155} and
                         all(abs(t['width_us']-58*t['command_cm'])<=25 for t in echo),
        'distance_route': all(any(t['distok'] and t['dist']==v for t in tel) for v in (21,55,155)),
        'near_and_loss': any(t['near'] and t['dist']==21 for t in tel) and
                         any(9800<t['tick']<10800 and not t['distok'] and not t['near'] for t in tel),
        'return': tel[-1]['distok']==1 and tel[-1]['dist']==55 and not tel[-1]['near']
    }
    summary={'platform':'Renode 1.17.1 GPIO/EXTI and timer capture digital model',
             'axf_sha256':axf_hash,'virtual_ms':13600,'stimulus_cm_at_ms':DISTANCES,
             'trig_min_us':min_us,'trig_max_us':max_us,'trig_rejected':short,
             'triggers':total,'pulse_pairs':len(echo),'interrupts':len(irq),'telemetry_rows':len(tel),
             'register_snapshots':len(reg),'checks':checks}
    (OUTPUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))
    if not all(checks.values()):
        raise SystemExit(1)

if __name__=='__main__':
    main()
