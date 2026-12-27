import asyncio
import base64
import os
import shutil
import json
import mimetypes
import pathlib
import tempfile
import subprocess
import sys
import time
import webbrowser

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / 'simulation/web'
RENODE_EXE = ROOT / 'tools/renode/renode_1.17.1-portable/renode.exe'
if os.environ.get('RENODE_EXE'):
    RENODE_EXE = pathlib.Path(os.environ['RENODE_EXE'])
elif not RENODE_EXE.is_file() and shutil.which('renode'):
    RENODE_EXE = pathlib.Path(shutil.which('renode'))
RESC_PATH = ROOT / 'simulation/run_eyecare.resc'


def decode_oled_rle(rle: str) -> bytes:
    out = bytearray()
    i = 0
    n = len(rle)
    while i < n:
        if len(out) >= 1024:
            raise ValueError('trailing OLED data')
        c = rle[i]
        if c == 'Z':
            cnt = int(rle[i + 1:i + 3], 16)
            if not cnt or i+3 > n: raise ValueError('invalid OLED zero run')
            out.extend(b'\x00' * cnt)
            i += 3
        elif c == 'R':
            cnt = int(rle[i + 1:i + 3], 16)
            val = int(rle[i + 3:i + 5], 16)
            if not cnt or i+5 > n: raise ValueError('invalid OLED repeat')
            out.extend(bytes([val]) * cnt)
            i += 5
        else:
            if i+2 > n: raise ValueError('incomplete OLED byte')
            val = int(rle[i:i + 2], 16)
            out.append(val)
            i += 2
    if len(out) != 1024:
        raise ValueError('invalid OLED frame length')
    return bytes(out)


def parse_tel(line: str) -> dict:
    d = {}
    for item in line[5:].strip().split(','):
        if '=' in item:
            k, v = item.split('=', 1)
            if k in ('pomo', 'rtc', 'seg', 'stk'):
                d[k] = v
            else:
                try:
                    d[k] = int(v)
                except ValueError:
                    d[k] = v
    return d


class TwinGateway:
    def __init__(self):
        self.renode_proc = None
        self.writers: dict[str, asyncio.StreamWriter] = {}
        self.sse_queues: set[asyncio.Queue] = set()
        self.latest_tel: dict = {}
        self.latest_oled_b64: str = base64.b64encode(bytes(1024)).decode('ascii')
        self.console_log: list[str] = []
        self.bt_log: list[str] = []
        self.demo_task: asyncio.Task | None = None
        self.demo_banner = {'active': False, 'chapter': '', 'subtitle': ''}
        self._baseline_sent = False
        self._sensors = {}
        self._events = None
        self._monitor = None
        self._last_event = {}

    async def start_renode_if_needed(self):
        try:
            r, w = await asyncio.open_connection('127.0.0.1', 3452)
            w.close()
            await w.wait_closed()
        except OSError:
            pass
        else:
            raise RuntimeError('仿真端口 3452 已占用。请先关闭另一场仿真或测试，避免串入旧固件。')
        if not RENODE_EXE.is_file():
            raise FileNotFoundError('请安装 Renode，或设置 RENODE_EXE 为 renode.exe 的完整路径。')

        print('[Gateway] Starting Renode 1.17.1 with EyeCare_LiteOSM.axf...')
        self._events = tempfile.TemporaryDirectory(prefix='EyeCare-')
        self._event_path = pathlib.Path(self._events.name) / 'board.txt'
        self._event_path.touch()
        self.renode_proc = subprocess.Popen(
            [str(RENODE_EXE), '--disable-gui', '--console', '--port', '0', str(RESC_PATH)],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=str(ROOT),
            env={**os.environ, 'EYECARE_EVENTS': str(self._event_path)},
        )
        for _ in range(50):
            try:
                r, w = await asyncio.open_connection('127.0.0.1', 3452)
                w.close()
                await w.wait_closed()
                break
            except Exception:
                await asyncio.sleep(0.2)

    async def _watch_events(self):
        with self._event_path.open('rb') as stream:
            self._event_reader = stream
            pending = b''
            while True:
                pending += stream.read()
                while b'\n' in pending:
                    raw, pending = pending.split(b'\n', 1)
                    line = raw.decode('ascii', errors='replace').strip()
                    self._last_event[line.split(' ', 1)[0]] = line
                    await self.broadcast({'type': 'board', 'line': line})
                await asyncio.sleep(0.04)

    async def connect_ports(self):
        self._monitor = asyncio.create_task(self._watch_events())
        for name, port in [('console', 3451), ('sim', 3452), ('bt', 3453)]:
            reader, writer = await asyncio.open_connection('127.0.0.1', port)
            self.writers[name] = writer
            asyncio.create_task(self._read_loop(name, reader))
        print('[Gateway] Connected to STM32 USART1(3451), UART4(3452), USART3(3453).')

    async def _send_baseline(self):
        defaults = ('SIM LUX 450', 'SIM POT 2048', 'SIM NTC 2048', 'SIM DIST 55', 'SIM TEMP 254')
        for cmd in tuple(self._sensors.values()) or defaults:
            await self.send_uart('sim', cmd)
            await asyncio.sleep(0.04)
        await asyncio.sleep(0.4)
        await self.send_uart('console', 'STATUS')

    async def _read_loop(self, name: str, reader: asyncio.StreamReader):
        while True:
            raw = await reader.readline()
            if not raw:
                break
            line = raw.decode('ascii', errors='ignore').strip()
            if not line:
                continue
            if name == 'sim':
                if line.startswith('$TEL,'):
                    sample = parse_tel(line)
                    if self.latest_tel and sample['tick'] < self.latest_tel['tick']:
                        self._baseline_sent = False
                    if not self._baseline_sent:
                        self._baseline_sent = True
                        asyncio.create_task(self._send_baseline())
                    self.latest_tel = sample
                    await self.broadcast({'type': 'tel', 'data': self.latest_tel})
                elif line.startswith('$OLED,'):
                    try:
                        fb = decode_oled_rle(line[6:])
                    except ValueError:
                        print('[Gateway] Skipped a damaged OLED frame.')
                        continue
                    self.latest_oled_b64 = base64.b64encode(fb).decode('ascii')
                    await self.broadcast({'type': 'oled', 'b64': self.latest_oled_b64})
                elif line.startswith(('[WDG]', '[CAN]', '[RESET]')):
                    await self.broadcast({'type': 'board', 'line': line})
            elif name == 'console':
                self.console_log.append(line)
                if len(self.console_log) > 150:
                    self.console_log = self.console_log[-150:]
                await self.broadcast({'type': 'console', 'line': line, 'raw': raw.decode('ascii', errors='replace')})
            elif name == 'bt':
                self.bt_log.append(f'MCU> {line}')
                if len(self.bt_log) > 80:
                    self.bt_log = self.bt_log[-80:]
                await self.broadcast({'type': 'bt', 'line': f'MCU> {line}'})

    async def send_uart(self, port_name: str, cmd: str):
        w = self.writers.get(port_name)
        if w is not None:
            words = cmd.split()
            if port_name == 'sim' and len(words) == 3 and words[1] in ('LUX', 'NTC', 'POT', 'DIST', 'TEMP', 'TFAULT'):
                self._sensors[words[1]] = cmd
            if port_name == 'bt':
                self.bt_log.append(f'APP> {cmd}')
                await self.broadcast({'type': 'bt', 'line': f'APP> {cmd}'})
            w.write((cmd.strip() + '\n').encode('ascii'))
            await w.drain()

    async def broadcast(self, payload: dict):
        msg = f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode('utf-8')
        dead = []
        for q in self.sse_queues:
            try:
                if q.qsize() > 200:
                    _ = q.get_nowait()
                q.put_nowait(msg)
            except Exception:
                dead.append(q)
        for q in dead:
            self.sse_queues.discard(q)

    async def set_banner(self, active: bool, chapter: str = '', subtitle: str = ''):
        self.demo_banner = {'active': active, 'chapter': chapter, 'subtitle': subtitle}
        await self.broadcast({'type': 'banner', 'data': self.demo_banner})

    async def run_defense_demo(self):
        try:
            await self.send_uart('bt', 'SPEED 1')
            await self.send_uart('bt', 'POMO RESET')
            await self.send_uart('bt', 'LUX 500')
            await self.send_uart('bt', 'MODE AUTO')
            await self.send_uart('bt', 'COLOR FOCUS')
            await self.send_uart('bt', 'PAGE 1')
            await self.send_uart('sim', 'SIM TFAULT 0')
            await self.send_uart('sim', 'SIM TEMP 254')
            await self.send_uart('sim', 'SIM DIST 55')
            await self.send_uart('sim', 'SIM NTC 2048')
            await self.send_uart('sim', 'SIM LUX 460')

            await self.set_banner(True, '01   内核与任务',
                                  'STM32F103ZCT6 (72MHz) 加载 Keil 编译固件，运行 6 个 CMSIS-RTOS v2 业务任务（24KB 内核堆）')
            await asyncio.sleep(2.5)
            await self.send_uart('bt', 'PAGE 3')
            await self.send_uart('console', 'STATUS')
            await asyncio.sleep(3.5)

            await self.send_uart('bt', 'PAGE 1')
            await self.set_banner(True, '02   阴天自习 · 前馈调光',
                                  '注入环境光从 460 lx 降到 90 lx，观察 PWM 亮度指令分步上升。')
            for lx in [340, 200, 90]:
                await self.send_uart('sim', f'SIM LUX {lx}')
                await asyncio.sleep(1.3)
            await self.set_banner(True, '02   阅读与休息 · RGB 配比',
                                  '通过虚拟 USART3 依次切换暖光、休息和专注，观察三个颜色通道的变化。')
            await self.send_uart('bt', 'COLOR WARM')
            await asyncio.sleep(1.8)
            await self.send_uart('bt', 'COLOR REST')
            await asyncio.sleep(1.8)
            await self.send_uart('bt', 'COLOR FOCUS')
            await asyncio.sleep(1.2)

            await self.set_banner(True, '03   靠近书桌 · 持续近距',
                                  '注入对应 21 cm 的回波宽度，滤波距离连续低于 30 cm 满 5 秒后告警。')
            await self.send_uart('sim', 'SIM DIST 21')
            await asyncio.sleep(6.2)
            await self.set_banner(True, '03   探头遮挡 · 无回波', '距离失效时观察计时暂停。恢复有效测距后重新判定。')
            await self.send_uart('sim', 'SIM DIST 0')
            await asyncio.sleep(3.0)
            await self.set_banner(True, '03   离开座位 · 60 倍速',
                                  '先恢复到 56 cm，再注入 155 cm。连续离座 3 分钟，亮度上限降到 10%。')
            await self.send_uart('sim', 'SIM DIST 56')
            await asyncio.sleep(1.8)
            await self.send_uart('bt', 'SPEED 60')
            await self.send_uart('sim', 'SIM DIST 155')
            await asyncio.sleep(5.2)
            await self.send_uart('sim', 'SIM DIST 55')
            await self.send_uart('bt', 'SPEED 1')
            await asyncio.sleep(1.8)

            await self.set_banner(True, '04   桌面升温 · 温度故障',
                                  '注入 29.4 ℃，观察风扇开启。连续 3 次校验错误，控制器关闭风扇并报告故障。')
            await self.send_uart('sim', 'SIM TEMP 294')
            await asyncio.sleep(2.2)
            await self.send_uart('sim', 'SIM TFAULT 2')
            await asyncio.sleep(2.5)
            await self.send_uart('sim', 'SIM TFAULT 0')
            await self.send_uart('sim', 'SIM TEMP 256')
            await asyncio.sleep(1.8)

            await self.set_banner(True, '05   专注与休息 · 历史导出',
                                  '用 60 倍速演示 3 分钟专注和 1 分钟休息，随后通过虚拟 USART1 读取历史。')
            await self.send_uart('bt', 'PAGE 2')
            await self.send_uart('bt', 'SPEED 60')
            await self.send_uart('bt', 'POMO SET 3 1')
            await self.send_uart('bt', 'POMO START')
            await asyncio.sleep(4.5)
            await self.send_uart('bt', 'SPEED 1')
            await self.send_uart('console', 'EXPORT CSV')
            await asyncio.sleep(2.5)
            await self.send_uart('bt', 'PAGE 1')
        finally:
            for port, command in [('bt','SPEED 1'), ('bt','POMO RESET'), ('bt','POMO SET 25 5'),
                                  ('sim','SIM TFAULT 0'), ('sim','SIM TEMP 254'), ('sim','SIM DIST 55'),
                                  ('sim','SIM NTC 2048'), ('sim','SIM LUX 450'), ('bt','PAGE 1')]:
                await self.send_uart(port, command)
            await self.set_banner(False, '', '')

    async def handle_http(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            req_line = await asyncio.wait_for(reader.readline(), timeout=5.0)
            if not req_line:
                writer.close()
                return
            parts = req_line.decode('utf-8', errors='ignore').strip().split(' ')
            if len(parts) < 2:
                writer.close()
                return
            method, path = parts[0], parts[1].split('?', 1)[0]

            content_len = 0
            while True:
                hline = await reader.readline()
                if not hline or hline in (b'\r\n', b'\n'):
                    break
                hs = hline.decode('utf-8', errors='ignore')
                if hs.lower().startswith('content-length:'):
                    content_len = int(hs.split(':', 1)[1].strip())

            body = b''
            if content_len > 0:
                body = await reader.readexactly(content_len)

            if method == 'GET' and path == '/api/events':
                headers = (
                    'HTTP/1.1 200 OK\r\n'
                    'Content-Type: text/event-stream; charset=utf-8\r\n'
                    'Cache-Control: no-cache\r\n'
                    'Connection: keep-alive\r\n'
                    'Access-Control-Allow-Origin: *\r\n\r\n'
                )
                writer.write(headers.encode('utf-8'))
                await writer.drain()
                q: asyncio.Queue = asyncio.Queue()
                self.sse_queues.add(q)
                init_pkt = {
                    'type': 'init',
                    'board': list(self._last_event.values()),
                    'tel': self.latest_tel,
                    'oled_b64': self.latest_oled_b64,
                    'console': self.console_log[-40:],
                    'bt': self.bt_log[-30:],
                    'banner': self.demo_banner,
                }
                writer.write(f"data: {json.dumps(init_pkt, ensure_ascii=False)}\n\n".encode('utf-8'))
                await writer.drain()
                try:
                    while True:
                        chunk = await q.get()
                        writer.write(chunk)
                        await writer.drain()
                except Exception:
                    pass
                finally:
                    self.sse_queues.discard(q)
                    writer.close()
                return

            if method == 'GET' and path == '/api/state':
                resp = json.dumps({
                    'tel': self.latest_tel,
                    'oled_b64': self.latest_oled_b64,
                    'console': self.console_log[-60:],
                    'bt': self.bt_log[-40:],
                    'banner': self.demo_banner,
                }, ensure_ascii=False).encode('utf-8')
                await self._send_resp(writer, 200, 'application/json; charset=utf-8', resp)
                return

            if method == 'POST' and path in ('/api/sim', '/api/bt', '/api/console'):
                payload = json.loads(body.decode('utf-8') or '{}')
                cmd = str(payload.get('cmd', '')).strip()
                port_map = {'/api/sim': 'sim', '/api/bt': 'bt', '/api/console': 'console'}
                if cmd:
                    await self.send_uart(port_map[path], cmd)
                await self._send_resp(writer, 200, 'application/json', b'{"ok":true}')
                return

            if method == 'POST' and path == '/api/demo':
                payload = json.loads(body.decode('utf-8') or '{}')
                action = payload.get('action', 'start')
                if self.demo_task and not self.demo_task.done():
                    self.demo_task.cancel()
                    await asyncio.gather(self.demo_task, return_exceptions=True)
                if action == 'start':
                    self.demo_task = asyncio.create_task(self.run_defense_demo())
                else:
                    await self.set_banner(False, '', '')
                await self._send_resp(writer, 200, 'application/json', b'{"ok":true}')
                return

            # Serve static files from simulation/web/
            rel = 'index.html' if path == '/' else path.lstrip('/')
            fpath = (WEB_DIR / rel).resolve()
            if not fpath.is_relative_to(WEB_DIR.resolve()) or not fpath.is_file():
                await self._send_resp(writer, 404, 'text/plain', b'Not Found')
                return
            ctype, _ = mimetypes.guess_type(str(fpath))
            await self._send_resp(writer, 200, ctype or 'application/octet-stream', fpath.read_bytes())
        except Exception:
            try:
                writer.close()
            except Exception:
                pass

    async def _send_resp(self, writer: asyncio.StreamWriter, code: int, ctype: str, data: bytes):
        status = '200 OK' if code == 200 else '404 Not Found'
        hdr = (
            f'HTTP/1.1 {status}\r\n'
            f'Content-Type: {ctype}\r\n'
            f'Content-Length: {len(data)}\r\n'
            f'Cache-Control: no-cache\r\n'
            f'Connection: close\r\n\r\n'
        ).encode('utf-8')
        writer.write(hdr + data)
        await writer.drain()
        writer.close()

    def cleanup(self):
        if self.renode_proc and self.renode_proc.poll() is None:
            try:
                if self.renode_proc.stdin:
                    self.renode_proc.stdin.write(b'quit\n')
                    self.renode_proc.stdin.flush()
                self.renode_proc.wait(timeout=2)
            except Exception:
                self.renode_proc.kill()
                self.renode_proc.wait()
        if self._monitor:
            self._monitor.cancel()
            if hasattr(self, '_event_reader'):
                self._event_reader.close()
        if self._events:
            self._events.cleanup()


async def async_main(open_browser: bool = True, port: int = 8765):
    gw = TwinGateway()
    try:
        await gw.start_renode_if_needed()
        await gw.connect_ports()
        server = await asyncio.start_server(gw.handle_http, '127.0.0.1', port)
        url = f'http://127.0.0.1:{port}'
        print(f'[Gateway] Digital Twin Hardware Panel live at: {url}')
        if open_browser:
            webbrowser.open(url)
        async with server:
            await server.serve_forever()
    finally:
        gw.cleanup()


if __name__ == '__main__':
    no_browser = '--no-browser' in sys.argv
    try:
        asyncio.run(async_main(open_browser=not no_browser))
    except KeyboardInterrupt:
        print('\n[Gateway] Stopped.')
