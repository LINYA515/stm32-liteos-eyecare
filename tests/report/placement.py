from pathlib import Path as P
from base64 import b64encode
root=P(__file__).resolve().parents[2];out=root/'docs/工程插图'
b64=b64encode((out/'layout_top.png').read_bytes()).decode()
# Orthographic camera sees 205.714 x 132 mm. Preserve top-view projection exactly.
s=['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="2500" height="1470" viewBox="0 0 2500 1470">','<rect width="100%" height="100%" fill="white"/>',f'<image x="398" y="185" width="1704" height="1093.4" xlink:href="data:image/png;base64,{b64}"/>']
def txt(x,y,t,c,align='middle',size=39):
 s.append(f'<text x="{x}" y="{y}" font-size="{size}" font-family="Times New Roman, SimSun" fill="{c}" text-anchor="{align}">{t}</text>')
def ln(a,b,c,w=3):
 s.append(f'<path d="M{a[0]},{a[1]} L{b[0]},{b[1]}" stroke="{c}" stroke-width="{w}" fill="none"/>')
def pt(x,y):
 return 1250+(x-96)*1093.4/132,731.7+(y-60)*1093.4/132
cold='#126787';warm='#B8481D';ink='#163749'
for side,pins in enumerate([[(31,12,277,'进度灯 D1–D8',warm),(5,33,420,'串口转接 J1',cold),(31,44,555,'显示屏 OLED1',warm),(7.5,58,698,'测温 U4',cold),(23,84,836,'光敏 R1',cold),(48,78,960,'旋钮 RV1',cold),(38,102,1150,'按键 KB1–4',cold)],[(152,12,264,'全彩灯 D9',warm),(130,17,387,'数码管 DS1',warm),(124,44,540,'蜂鸣器 BZ1',warm),(158,58,685,'风扇 M1',warm),(142,82,851,'驱动 U5',warm),(170,99,1052,'扩展座 J4',cold),(111,111,1198,'测距 US1',cold)]]):
 for x,y,b,t,c in pins:
  xx,yy=pt(x,y);start=2144 if side else 356;j=2090 if side else 410
  # Stagger left bottom labels for non-intersecting leaders.
  if t=='光敏 R1': b=977
  if t=='旋钮 RV1': b=840
  path=f'M{start},{b} H{j} L{xx},{yy}'
  for col,w in [('white',7),(c,3.3)]:
   s.append(f'<path d="{path}" stroke="{col}" fill="none" stroke-width="{w}"/>')
  s.append(f'<circle cx="{xx}" cy="{yy}" r="10" stroke="white" stroke-width="4" fill="{c}"/>')
  txt(2163 if side else 337,b+13,t,c,'start' if side else 'end',39)
x0,y0=pt(0,0);x1,y1=pt(192,120)
for x in [x0,x1]:ln((x,65),(x,176),ink,2.5);ln((x-12,116),(x+12,92),ink,3.5)
ln((x0,104),(1114,104),ink,2.5);ln((1386,104),(x1,104),ink,2.5)
txt(1250,118,'192 mm',ink,'middle',45)
txt(1250,1366,'板框 192 mm × 120 mm       /       前缘朝向使用者',ink,'middle',42)
for x,label,c in [(600,'输入与通信',cold),(1890,'显示与执行',warm)]:
 ln((x-154,1350),(x-94,1350),c,7);txt(x-71,1365,label,c,'start',38)
s.append('</svg>')
(out/'03_04_placement.svg').write_text(''.join(s),encoding='utf8')