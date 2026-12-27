"""Run the lamp protection sequence against the packaged ARM image, via UART4 and USART1."""
import json, re, socket, time, subprocess, hashlib
from verify_all import ROOT, DATA_DIR, RESC_PATH, RENODE_EXE, LineSocket, Rig

def main():
    for port in (3451,3452,3453):
        with socket.socket() as probe:
            if probe.connect_ex(('127.0.0.1', port))==0:
                raise RuntimeError('Close the interactive gateway before this test.')
    results = []
    image = ROOT/'firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf'
    with (DATA_DIR/'guard_run.log').open('wb') as log:
        proc=subprocess.Popen([str(RENODE_EXE),'--disable-gui','--console','--port','0',str(RESC_PATH)],
                              cwd=ROOT,stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT)
        ports=[]
        try:
            for _ in range(70):
                try:
                    sim=LineSocket(3452)
                    break
                except OSError:
                    time.sleep(.12)
            else:
                raise TimeoutError('Renode startup')
            ports=[sim,LineSocket(3451),LineSocket(3453)]
            rig=Rig(*ports)
            assert rig.wait_for(lambda t: 'cap' in t,10,-1)
            for cmd in ('SIM LUX 80','SIM DIST 55','SIM TEMP 254'):
                sim.send_cmd(cmd)
                time.sleep(.12)
            rig.pump(1.1)
            def guard():
                rig.console.send_cmd('GUARD')
                lines=rig.console.read_lines(.34)
                s=next(line for line in lines if line.startswith('[GUARD]'))
                return {k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',s)}
            samples=[(2048,100),(1200,40),(1350,40),(1500,100),(1350,100),(1100,40),
                     (4095,10),(1350,40),(0,10),(2048,100)]
            for raw,limit in samples:
                tick=rig.last_tick()
                sim.send_cmd(f'SIM NTC {raw}')
                want=min(limit,70)
                assert rig.wait_for(lambda x:x['ntc']==raw and x['cap']==limit and x['bright']==want,3,tick)
                t=rig.pump(.16)
                g=guard()
                print(raw, t['bright'],g,flush=True)
                assert t['ntc']==raw and t['cap']==limit and t['bright']==want
                assert max(t['r'],t['g'],t['b'])<=limit
                assert g['dac']==(4095*want+50)//100
                assert g['can']==1
                assert g['event']>>8 & 255==limit and g['event']>>16 & 255==want
                results.append({**{k:t[k] for k in ('tick','lux','ntc','cap','bright','r','g','b')},**g})
            assert results[-1]['feeds']>results[0]['feeds']
            assert all(g['boots']==1 and g['valid']==1 and g['low']==0 for g in results)
            data = dict(axf_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),cases=results)
            (DATA_DIR/'guard.json').write_text(json.dumps(data,indent=2),encoding='utf8')
        finally:
            for s in ports:s.close()
            if proc.poll() is None:
                proc.stdin.write(b'quit\n');proc.stdin.flush()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=5)
if __name__=='__main__':main()
