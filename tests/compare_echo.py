"""Execute the same missing-echo stimulus against two specified AXF images."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, subprocess, sys, time, socket
from verify_all import ROOT, RENODE_EXE, RESC_PATH, DATA_DIR, LineSocket, Rig

def scenario(image):
    for port in (3451,3452,3453):
        with socket.socket() as s:
            s.settimeout(.25)
            if s.connect_ex(('127.0.0.1',port)) == 0:
                raise RuntimeError(f"Port {port} is already in use.")
    with TemporaryDirectory(dir=ROOT) as tmp:
        tmp=Path(tmp)
        # Load identical 48 KiB platform descriptions in both runs.
        (tmp/'stm32f103zc_eyecare.repl').write_bytes((RESC_PATH.parent/'stm32f103zc_eyecare.repl').read_bytes())
        data=image.read_bytes()
        (tmp/'test.axf').write_bytes(data)
        script=tmp/'run.resc'
        base = RESC_PATH.read_text(encoding='utf-8').replace('$ORIGIN/diagnostics/', '$ORIGIN/../simulation/diagnostics/')
        target = '$ORIGIN/../firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf'
        assert base.count(target) == 1
        script.write_text(base.replace(target, '$ORIGIN/test.axf'), encoding='utf-8')
        proc=subprocess.Popen([str(RENODE_EXE),'--disable-gui','--console','--port','0',str(script)],cwd=ROOT,
                              stdin=subprocess.PIPE,stdout=None,stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                try:
                    sim=LineSocket(3452)
                    break
                except OSError:
                    if proc.poll() is not None: raise
                    time.sleep(.1)
            else: raise TimeoutError('Renode startup')
            rig=Rig(sim,LineSocket(3451),LineSocket(3453))
            if not rig.wait_for(lambda t: 'tick' in t, 10, -1): raise TimeoutError('missing telemetry')
            for command in ('SIM LUX 180','SIM POT 2048','SIM TEMP 254','SIM DIST 55'):
                sim.send_cmd(command)
                time.sleep(.08)
            rig.bt.send_cmd('SPEED 60')
            before=rig.pump(2.3)
            if before['spd']!=60 or before['dist']!=55 or before['bright']<40: raise RuntimeError(before)
            sim.send_cmd('SIM DIST 0')
            while rig.trace[-1]['tick']-before['tick']<5300:
                if not rig.wait_for(lambda t:True, 3, rig.trace[-1]['tick']): raise TimeoutError('stalled firmware')
            last=rig.trace[-1]
            sim.send_cmd('SIM DIST 55')
            after=rig.pump(2.2)
            for channel in (sim, rig.console, rig.bt): channel.close()
            keys=['tick','dist','distok','seat','stby','seat_s','near','bright','spd']
            return {'axf_sha256':hashlib.sha256(data).hexdigest(),'fault_tick':before['tick'],'restore_tick':last['tick'],
                    'trace':[{k:r.get(k) for k in keys} for r in rig.trace]}
        finally:
            if proc.poll() is None:
                try:
                    proc.stdin.write(b'quit\n')
                    proc.stdin.flush()
                    proc.wait(timeout=4)
                except (OSError,subprocess.TimeoutExpired):
                    proc.kill()
                    proc.wait()

if __name__=='__main__':
    label=sys.argv[1]
    if label not in ('before','after'): raise ValueError(label)
    result=scenario(Path(sys.argv[2]))
    end=next(r for r in result['trace'] if r['tick']==result['restore_tick'])
    print(label,end,result['trace'][-1])
    (DATA_DIR/f'echo_{label}.json').write_text(json.dumps(result,indent=2),encoding='utf-8')

