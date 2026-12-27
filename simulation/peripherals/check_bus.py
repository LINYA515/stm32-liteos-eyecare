"""Observe an unmodified AXF driving serial display, settings and conversion fixtures."""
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
OUT = HERE / 'output'
READS = {
    'dma_usart1_bytes': 'dma1 UsartBytes',
    'dma_scans': 'dma1 Scans',
    'adc_sqr3': 'adc Sequence',
    'adc_dr_reads': 'adc DataReads',
    'spi_bytes': 'spi1.capture Count',
    'spi_ring': 'spi1.capture Stream',
    'oled_commands': 'i2c1.screen Commands',
    'oled_pages': 'i2c1.screen Pages',
    'oled_other': 'i2c1.screen Other',
    'eeprom_layout': 'i2c1.config Layout',
    'eeprom_writes': 'i2c1.config Pages',
    'eeprom_first_ten': 'i2c1.config Memory',
    'eeprom_read_bytes': 'i2c1.config BytesRead',
    'dma_ccr1': 'sysbus ReadDoubleWord 0x40020008',
    'dma_cndtr1': 'sysbus ReadDoubleWord 0x4002000C',
    'dma_cpar1': 'sysbus ReadDoubleWord 0x40020010',
    'dma_cmar1': 'sysbus ReadDoubleWord 0x40020014'
}
SOURCE = HERE.parent / 'stm32f103zc_eyecare.repl'


def make_board(tmp):
    source = SOURCE.read_text('utf-8')
    # Replace the ADC tag and DMA1, leaving the stock SPI/I2C controllers intact.
    first = source.index('dma1: DMA.STM32G0DMA')
    last = source.index('dma2: DMA.STM32G0DMA', first)
    source = source[:first] + 'dma1: Sensors.BusDma @ sysbus 0x40020000\n\n' + source[last:]
    source = '\n'.join(line for line in source.splitlines() if 'ADC1_REGS' not in line)
    source += """
adc: Sensors.ScanAdc @ sysbus 0x40012400
    Request -> dma1@1
capture: Sensors.SegCapture @ spi1
screen: Sensors.DisplayCapture @ i2c1 0x3C
config: Sensors.ConfigMemory @ i2c1 0x50
"""
    (tmp / 'board.repl').write_text(source, 'utf-8')


def run(tmp):
    make_board(tmp)
    cmds = ['using sysbus', 'include $ORIGIN/../BusCapture.cs', 'logLevel 3',
            'mach create "BusBench"', 'machine LoadPlatformDescription $ORIGIN/board.repl',
            'sysbus LoadELF $ORIGIN/../../../firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf',
            'cpu VectorTableOffset 0x08000000', 'cpu PerformanceInMips 72',
            'machine SetAdvanceImmediately true']
    for port in [1,3,4]:
        cmds.append(f'usart{port} CreateFileBackend $ORIGIN/uart{port}.log')

    def snap(name):
        cmds.extend([f'echo "SNAP {name}"', *READS.values()])

    cmds += ['emulation RunFor "0.8"']
    snap('initial')
    cmds += ['adc Convert 3822 3276 1100', 'emulation RunFor "0.6"']
    for ch in b'LUX 560\r':
        cmds += [f'usart3 WriteChar {ch}', 'emulation RunFor "0.001"']
    cmds += ['emulation RunFor "0.6"']
    snap('hot')
    cmds += ['adc Convert 3822 819 1500', 'emulation RunFor "0.65"']
    snap('cool')
    cmds += ['machine Reset', 'cpu VectorTableOffset 0x08000000', 'emulation RunFor "0.9"']
    snap('reboot')
    cmds += ['echo "DONE"', 'quit']
    script = tmp / 'bus.resc'
    script.write_text('\n'.join(cmds) + '\n', 'utf-8')
    proc = subprocess.run([str(RENODE_EXE), '--disable-gui', '--console', str(script)],
                          cwd=tmp, input=b'quit\n', stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=300, check=True)
    monitor = proc.stdout.decode('utf-8', 'replace').replace('\r', '')
    if 'DONE\n' not in monitor or '[ERROR]' in monitor:
        raise RuntimeError(monitor[-1800:])
    raw = monitor.split('DONE\n',1)[0]
    snaps = {}
    for part in raw.split('SNAP ')[1:]:
        key, *vals = part.splitlines()
        assert len(vals) == len(READS), (key, vals)
        snaps[key] = {field: int(s,0) if s.startswith('0x') else s
                      for field,s in zip(READS, vals)}
    (OUT / 'monitor.txt').write_text(raw[raw.index('SNAP initial'):], 'ascii')
    logs = {}
    for port in [1,3,4]:
        data = (tmp / f'uart{port}.log').read_bytes()
        (OUT / f'bus_uart{port}.txt').write_text(data.decode('ascii').replace('\r',''), 'ascii')
        logs[port] = data
    return snaps, logs


def main():
    if not __debug__:
        raise SystemExit('Run without -O to keep assertions enabled.')
    if not RENODE_EXE.is_file():
        raise SystemExit('Set RENODE_EXE to Renode 1.17.1 (renode.exe).')
    OUT.mkdir(exist_ok=True)
    start = hashlib.sha256(AXF.read_bytes()).hexdigest()
    with TemporaryDirectory(dir=HERE) as folder:
        states, logs = run(Path(folder))
    assert hashlib.sha256(AXF.read_bytes()).hexdigest() == start
    tel = [parse_tel(line) for line in logs[4].decode('ascii').splitlines() if line.startswith('$TEL,')]
    first, hot, cool, boot = (states[k] for k in ['initial','hot','cool','reboot'])
    order = [(first['adc_sqr3'] >> i) & 31 for i in (0,5,10)]
    fields = ('tick','lux','pot','ntc','cap','bright','tlux','cfg','tfault','seg')
    rows = [{k:q[k] for k in fields} for q in tel]
    print(*rows, sep='\n')
    memory = bytes.fromhex(hot['eeprom_first_ten'])
    checks = {
        'adc_rank_order': order == [2,3,11] and first['dma_cpar1'] == 0x4001244C,
        'dma_circular': [q['dma_scans'] for q in (first,hot,cool)] == [0,1,2]
                        and [q['adc_dr_reads'] for q in (first,hot,cool)] == [0,3,6]
                        and all(q['dma_cndtr1'] == 3 for q in states.values()),
        'hot_input': any((q['lux'],q['pot'],q['ntc'],q['cap'],q['bright']) == (80,80,1100,40,40) for q in rows),
        'release_input': any((q['lux'],q['pot'],q['ntc'],q['cap']) == (80,20,1500,100) for q in rows),
        'usart1_descriptor_bytes': cool['dma_usart1_bytes'] + boot['dma_usart1_bytes'] == len(logs[1])
                                   and logs[1].count(b'[BOOT]') == 2,
        'spi_scan': first['spi_bytes'] < hot['spi_bytes'] < cool['spi_bytes']
                    and rows[0]['seg'] in first['spi_ring'],
        'spi_fault_text': '7950504078000000' in cool['spi_ring']
                          and any(q['tfault'] and q['seg']=='7950504078000000' for q in rows),
        'oled_page_transactions': cool['oled_pages'] >= 8 and cool['oled_commands'] >= 28
                                  and cool['oled_other'] == 0 and hot['oled_pages'] > first['oled_pages'],
        'config_page_write': logs[3].strip() == b'OK TARGET_LUX' and hot['eeprom_writes'] == 2
                           and hot['eeprom_layout'] == '0+8,8+2,' and memory[0] == 0xA5
                           and int.from_bytes(memory[3:5], 'little') == 560 and sum(memory) % 256 == 0,
        'config_reset_readback': first['eeprom_read_bytes'] == boot['eeprom_read_bytes'] == 10
                            and hot['eeprom_first_ten'] == boot['eeprom_first_ten']
                            and (rows[0]['cfg'], rows[0]['tlux']) == (0,500)
                            and (rows[-1]['cfg'], rows[-1]['tlux']) == (1,560)
    }
    summary = dict(axf_sha256=start, platform='Renode transaction fixtures, no physical measurements',
                   adc_inputs=[[3822,3276,1100],[3822,819,1500]], adc_rank_order=order,
                   usart3_command='LUX 560', checks=checks, snapshots=states, telemetry=rows)
    (OUT / 'bus.json').write_text(json.dumps(summary,indent=2)+'\n', 'utf-8')
    print(checks)
    assert all(checks.values())


if __name__ == '__main__':
    main()
