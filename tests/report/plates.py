"""Build all report diagrams from CubeMX, Keil and test outputs."""
import pathlib,json,csv,sys,math
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as p, font_manager as fm
from matplotlib.patches import Rectangle,Circle,FancyBboxPatch
from matplotlib.ticker import MaxNLocator
from matplotlib.colors import ListedColormap
import numpy as np
from pathlib import Path as P
root=P(__file__).resolve().parents[2]; hw=root/'hardware'; res=root/'tests/results'
raw=root/'simulation/model/output'; out=root/'docs/工程插图';out.mkdir(exist_ok=True)
js=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
csvs=lambda f:list(csv.DictReader(f.read_text(encoding='utf-8-sig').splitlines()))
s=js(res/'sil_verification_summary.json'); m=s['metrics']; tr=js(res/'telemetry_trace.json')
obs=js(raw/'summary.json')
sys.path.insert(0, str(root/'tests'))
from image_check import matches_image
firmware='firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf'
for record in (s, obs):
 assert matches_image((root/firmware).read_bytes(), record['axf_sha256'], firmware)
assert all(obs['checks'].values()) and all(x['pass'] for x in s['tests'])
for file in ['simsun.ttc','times.ttf','timesbd.ttf']:fm.fontManager.addfont('C:/Windows/Fonts/'+file)
navy='#183645';mut='#526975';cool='#126787';sea='#087B78';warm='#C55224';gold='#C68B2B';line='#CCD6D8';teal='#E3F0F1';peach='#FAE9D9';grey='#F0F4F5'
mpl.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':9.5,'axes.unicode_minus':False,'axes.labelcolor':navy,'axes.labelsize':9.5,'axes.edgecolor':mut,'axes.linewidth':.6,'axes.spines.top':False,'axes.spines.right':False,'xtick.color':mut,'ytick.color':mut,'xtick.labelsize':8.7,'ytick.labelsize':8.7,'xtick.major.size':3,'ytick.major.size':3,'lines.linewidth':1.6,'legend.fontsize':8.8,'legend.frameon':False,'text.color':navy,'axes.titlelocation':'left','axes.titleweight':'normal','axes.titlesize':10.5,'axes.titlepad':9,'pdf.fonttype':42,'svg.fonttype':'path','axes.axisbelow':True})
def save(f,name,vector=True):
    f.savefig(out/(name+'.png'),dpi=440,pad_inches=.025,bbox_inches='tight',facecolor='white')
    if vector:f.savefig(out/(name+'.svg'),bbox_inches='tight',pad_inches=.025)
    p.close(f)
def base(w,h,width=7.5):
    f=p.figure(figsize=(width,width*h/w))
    a=f.add_axes([0,0,1,1],xlim=(0,w),ylim=(h,0),aspect='equal')
    a.axis('off')
    return f,a
def text(x,y,t,size=9,c=navy,**kw):a.text(x,y,t,va='center',ha=kw.pop('ha','center'),color=c,fontsize=size,**kw)
def rec(x,y,w,h,fc='white',ec='none',lw=.85):
    a.add_patch(Rectangle((x,y),w,h,fc=fc,ec=ec,lw=lw))
def ln(x1,y1,x2,y2,c=navy,w=1.0,**kw):
    a.plot([x1,x2],[y1,y2],color=c,lw=w,solid_capstyle='round',**kw)
def arrow(x1,y1,x2,y2,c=navy):
    a.annotate('',(x2,y2),(x1,y1),arrowprops=dict(arrowstyle='-|>',lw=1.1,color=c,shrinkA=0,shrinkB=0,mutation_scale=10))
def circ(x,y,r,co):a.add_patch(Circle((x,y),r,fc=co,ec='none'))
# Top view, with physical pad positions from the STM32CubeMX database.
pins=js(hw/'STM32F103ZCT6_pins.json')
assert [i['position'] for i in pins]==list(range(1,145))
colors={k:c for c,g in [(sea,['i2c','uart']),(cool,['key','light','range','temp','adc']),(warm,['status','display','lamp','sound','fan','dac']),(gold,['power']),(navy,['clock','debug','system'])] for k in g}
f,a=base(1130,1130,9.8)
rec(190,190,750,750,'#F5F8F9',navy,1.5)
rec(208,208,714,714,'white',line,.6)
circ(238,238,11,warm);text(260,238,'1',10,warm,ha='left')
for pin in pins:
 n=pin['position'];k=(n-1)//36;j=(n-1)%36
 pos=565+(j-17.5)*18.75
 c=colors.get(pin['group'],'#809199')
 label=pin['pin'].split('-')[0] if '-OSC' in pin['pin'] or pin['pin'].startswith(('PC13-','PA0-')) else pin['pin']
 if k in [0,2]:
    y=pos if k==0 else 1130-pos
    rec(158 if k==0 else 940,y-4.7,32,9.4,c)
    text(134 if k==0 else 996,y,n,8.1,mut)
    text(106 if k==0 else 1024,y,label,8.6,c,ha='right' if k==0 else 'left',fontweight='bold' if pin['group']!='unused' else 'normal')
 else:
    x=pos if k==1 else 1130-pos
    rec(x-4.7,940 if k==1 else 158,9.4,32,c)
    text(x,998 if k==1 else 132,n,8,mut,rotation=90)
    text(x,1066 if k==1 else 64,label,8.5,c,rotation=90,fontweight='bold' if pin['group']!='unused' else 'normal')
text(565,350,'STM32F103ZCT6',27,navy,fontweight='bold')
text(565,408,'LQFP144    /    顶视图',15,cool)
text(565,468,'20 mm × 20 mm     ·     引脚间距 0.50 mm',12,mut)
ln(287,520,843,520,line)
for k,(c,lab) in enumerate([(cool,'采集与按键'),(warm,'显示与执行'),(sea,'串行总线'),(gold,'电源与参考'),(navy,'时钟、调试与启动'),('#809199','未分配或 NC')]):
 x=284+k%2*320;y=588+(k//2)*70
 rec(x,y-9,24,18,c);text(x+39,y,lab,11.8,navy,ha='left')
text(565,840,'1 脚定位点　·　逆时针编号',11.4,mut)
save(f,'03_02_pinout')
f,a=base(720,304)
def block(x,y,w,h,title,sub,c,bg):
 rec(x,y,w,h,bg);rec(x,y,3,h,c);text(x+w/2,y+h*.32,title,10.6,c);text(x+w/2,y+h*.71,sub,8.8)
block(6,12,190,67,'引脚激励','PC0 / PC6、PE0 / PE1 等',cool,teal)
block(6,117,190,67,'串口激励','UART4 注入试验参数',warm,peach)
block(6,222,190,67,'实板输入（待测）','ADC、单总线与回波',navy,grey)
for y in [45,150,255]:arrow(199,y,251,y,mut)
rec(257,12,215,277,'white',cool,1.3)
text(364,43,'STM32F103ZCT6',13,cool,fontweight='bold')
text(364,78,'Keil 编译的 ARM 固件',9.7)
ln(278,105,451,105,line)
text(364,136,'OpenHarmony LiteOS-M',10.7,sea)
text(364,178,'调光　测温　测距',10.5)
text(364,213,'计时　显示　通信',10.5)
text(364,263,'256 KiB Flash  /  48 KiB SRAM',9.2,mut)
for y in [45,150,255]:arrow(476,y,523,y,mut)
block(529,12,185,67,'时序与中断','TIM8 捕获、EXTI 入口',cool,teal)
block(529,117,185,67,'控制指令','PWM、DAC 与风扇状态',warm,peach)
block(529,222,185,67,'记录与显示','显存、串口、CSV',navy,grey)
save(f,'03_01_path')
# Interface schematic. Circuit values are design choices, not measurements.
f,a=base(760,327,7.75)
def ground(x,y):
 for j in range(3):ln(x-11+3*j,y+j*5,x+11-3*j,y+j*5,navy,.95)
def resV(x,lo,hi,lab):
 mid=(lo+hi)/2;ln(x,lo,x,mid-20);rec(x-7,mid-20,14,40,'white',navy,1.15);ln(x,mid+20,x,hi);text(x+18,mid,lab,9.1,navy,ha='left')
def resH(x1,x2,y):
 mid=(x1+x2)/2;ln(x1,y,mid-21,y);rec(mid-21,y-7,42,14,'white',navy,1.12);ln(mid+21,y,x2,y)
text(9,21,'(a)  回波输入分压',11,cool,ha='left')
text(406,21,'(b)  单总线外接电源方式',11,cool,ha='left')
ln(386,10,386,302,line,.65)
rec(10,81,113,109,teal,cool);text(66,113,'HC-SR04',10.3,cool);text(66,145,'Echo',10)
resH(123,247,145);text(184,114,'RE1  2.2 kΩ',9.3)
resV(247,145,260,'RE2  3.3 kΩ');ground(247,260);circ(247,145,4,warm);arrow(247,145,368,145,warm)
text(314,119,'PC6',10.2,warm);text(247,68,'标称 5.0 V → 3.0 V',10.1,warm)
text(13,297,'PC0 输出触发脉冲，模块与主控共地。',9,mut,ha='left')
rec(602,87,147,133,teal,cool);text(676,116,'DS18B20',10.3,cool);text(614,159,'DQ',10,navy,ha='left');text(704,187,'GND',8.6)
text(675,64,'3.3 V',9.8,warm);ln(673,77,673,87,warm);ln(673,77,505,77,warm);resV(505,77,159,'4.7 kΩ')
ln(436,159,602,159,sea);circ(505,159,4,sea);text(436,139,'PG11',9.6,sea);ln(703,220,703,255);ground(703,255)
text(408,297,'DQ 用开漏方式拉低，释放后由上拉电阻拉高。',9,mut,ha='left')
save(f,'03_05_circuits')

oled=js(res/'oled_frames.json')
f,axes=p.subplots(2,2,figsize=(6.95,3.97))
for j,(ax,k,t) in enumerate(zip(axes.flat,['page0_normal','page0_near_alarm','page1_pomodoro','page2_kernel'],['正常首页','近距提示','专注计时','内核状态'])):
 frame=np.frombuffer(bytes.fromhex(oled[k]),dtype='uint8').reshape(8,128)
 data=np.vstack([[(r>>b)&1 for b in range(8)] for r in frame])
 ax.imshow(data,interpolation='nearest',cmap=ListedColormap([navy,'#FFCC84' if j==1 else '#B6ECF1']))
 ax.set_title('('+chr(97+j)+')  '+t,fontsize=10,pad=4)
 ax.axis('off')
f.subplots_adjust(left=.01,right=.99,top=.93,bottom=.01,wspace=.06,hspace=.23)
save(f,'04_01_oled',False)
def mesh(ax):
 ax.grid(axis='y',color=line,linewidth=.45);ax.spines[['bottom','left']].set_linewidth(.55)
def dual(w=7.4,h=2.65):
 f,axs=p.subplots(1,2,figsize=(w,h));f.subplots_adjust(wspace=.32)
 for u in axs:mesh(u)
 return f,*axs
def dots(ax,x,y,co=sea):ax.plot(x,y,color=co,marker='o',ms=4.6,mec='white',mew=.65,clip_on=False)
def tag(ax,x,y,txt,color,dy=7):ax.annotate(txt,(x,y),xytext=(0,dy),textcoords='offset points',ha='center',color=color,fontsize=8.8)
def seq(data,key):return np.array([float(r[key]) for r in data])
f,ax,bx=dual(h=2.63)
t=seq(tr,'tick')/1000
ax.step(t,seq(tr,'bright'),color=cool,where='post',lw=1.15);ax.set(xlim=(0,max(t)),ylim=(0,105),xlabel='固件时间 / s',ylabel='占空比 / %',title='(a)  亮度指令')
ax.xaxis.set_major_locator(MaxNLocator(5))
v=list(map(int,s['kernel']['stack_pct'].split('/')))
bx.bar(range(6),v,color=[cool]*5+[warm],width=.56);bx.set_xticks(range(6),['调光','温控','距离','计时','显示','通信']);bx.set(ylabel='峰值 / %',ylim=(0,65),title='(b)  各任务栈使用峰值')
for i,h in enumerate(v):tag(bx,i,h,str(h),navy,4)
save(f,'05_01_kernel')
f,ax,bx=dual(h=2.38)
for flag,lab,co,pat in [('before','原版',warm,'-'),('after','定稿版',sea,'--')]:
 data=js(res/('echo_'+flag+'.json'));t=(seq(data['trace'],'tick')-data['fault_tick'])/1000
 for u,key in [(ax,'bright'),(bx,'stby')]:
  u.step(t,seq(data['trace'],key),where='post',c=co,ls=pat,label=lab)
  u.set(xlim=(-1.4,6.7),xlabel='相对故障指令的时间 / s')
for u in (ax,bx):
 u.axvspan(0,5.33,facecolor='#ecefee',zorder=-3)
 u.set_xticks([-1,0,1,2,3,4,5,6])
ax.set(title='(a)  亮度指令',ylabel='占空比 / %',ylim=(0,68));ax.legend(loc='lower left',bbox_to_anchor=(-.035,.035),borderpad=0)
bx.set(title='(b)  待机标志',ylim=(-.19,1.27),yticks=[0,1],yticklabels=['运行','待机'])
bx.text(1.29,1.06,'无回波',ha='center',color=mut,fontsize=8.8)
save(f,'05_02_compare')
loss=m['echo_loss'];z=[r for r in tr if loss['start_tick']-1300<=r['tick']<=loss['end_tick']+250]
t=(seq(z,'tick')-loss['start_tick'])/1000
f,axes=p.subplots(2,1,figsize=(7.3,3.2),sharex=True);f.subplots_adjust(hspace=.24)
ok=seq(z,'distok')>0; sb=seq(z,'stby')>0
for ax,field,col,ytitle in zip(axes,['seat_s','bright'],[sea,cool],['在位累计 / s','亮度指令 / %']):
 mesh(ax);ax.axvspan(t[~ok][0],t[~ok][-1],color=peach,lw=0);ax.axvspan(t[sb][0],t[sb][-1],color=teal,lw=0)
 ax.step(t,seq(z,field),where='post',color=col);ax.set(ylabel=ytitle,xlim=(t[0],t[-1]))
axes[0].set(ylim=(-100,3290),yticks=[0,1200,2400]);axes[1].set(ylim=(0,66),yticks=[0,10,30,50],xlabel='相对测距失效的固件时间 / s')
axes[0].text(t[~ok].mean(),2730,'测距无效',ha='center',color=warm);axes[0].text(t[sb].mean(),2730,'待机',ha='center',color=sea)
save(f,'05_03_rest')
f,ax,bx=dual(h=2.3)
a1=m['dimming_curve'];a2=m['dimming_step']['samples']
dots(ax,seq(a1,'ambient_lux'),seq(a1,'duty_pct'),cool)
ax.set(xlabel='环境光模型值 / lx',ylabel='占空比 / %',title='(a)  八档环境光',xlim=(0,580),ylim=(-2,89))
bx.step(seq(a2,'t_ms'),seq(a2,'duty'),color=warm,where='post')
bx.set(xlabel='相对输入切换的时间 / ms',ylabel='占空比 / %',title='(b)  阶跃响应',xlim=(-102,1520),ylim=(0,90))
bx.text(800,71,'10%～90%    '+str(m['dimming_step']['rise_10_90_ms'])+' ms',color=warm,ha='center',fontsize=8.9)
save(f,'05_04_light')
f,ax,bx=dual(h=2.28)
te=m['temperature']['trace'];yy=seq(te,'temp_c');xx=np.arange(1,len(te)+1)
ax.axhspan(26.5,28.5,facecolor=teal,ec='none');ax.plot(xx,yy,color=mut,lw=1.05)
for on,lab,c,col in [(1,'开','o',warm),(0,'关','s',cool)]:
 mask=seq(te,'fan')==on
 ax.scatter(xx[mask],yy[mask],marker=c,c=col,label=lab,s=25,zorder=4,edgecolor='white',lw=.45)
ax.set(xticks=xx,yticks=[25.5,26.5,27.5,28.5,29.5],xlabel='输入次序',ylabel='温度 / °C',ylim=(25.1,30),title='(a)  风扇状态与温度回差')
ax.legend(loc='upper left',ncol=2,columnspacing=.5,handletextpad=.09,borderpad=.05)
lat=np.array(m['near_eye']['latency_ms']);xx=np.arange(1,6)
bx.scatter(xx,lat,c=cool,s=23,zorder=3)
bx.axhline(lat.mean(),ls='--',color=warm,lw=1.25)
for x,y in zip(xx,lat):tag(bx,x,y,str(y),navy,6 if abs(y-lat.mean())>25 else -13)
bx.set(xticks=xx,xlim=(.55,5.45),ylim=(5400,5765),yticks=[5400,5500,5600,5700],xlabel='持续靠近试次',ylabel='告警延时 / ms',title='(b)  五次触发延时')
save(f,'05_05_temp')
f,axs=p.subplots(2,1,figsize=(7.4,3.52));f.subplots_adjust(hspace=.64)
a1,a2=axs
for u in axs:mesh(u)
e=csvs(raw/'echo.csv');x=seq(e,'rise_us')/1e6;v=seq(e,'width_us')
for dist,c in [(55,cool),(21,sea),(155,warm)]:
 ok=seq(e,'command_cm')==dist
 a1.scatter(x[ok],v[ok],s=11,color=c,marker={21:'s',55:'o',155:'^'}[dist],label=f'{dist} cm')
a1.axvspan(9.7,10.9,color=peach,zorder=-4);a1.text(10.3,5230,'失效',ha='center',color=warm,fontsize=9)
a1.set(xlim=(0,13.6),xticks=[0,2,4,6,8,10,12],ylabel='脉宽 / μs',yticks=[1218,3190,6000,8990],ylim=(0,10450),title='(a)  TIM8 捕获事件与虚拟时间（s）')
a1.legend(loc='upper left',ncol=3,handletextpad=.1,columnspacing=1.1)
u=csvs(raw/'telemetry.csv');xx=seq(u,'tick')/1000; y=seq(u,'dist');good=seq(u,'distok')==1
y[~good]=np.nan
a2.step(xx,y,where='post',lw=1.2,marker='o',ms=3.6,color=cool);a2.set(xlim=(0,13.6),ylim=(-8,186),yticks=[0,21,55,100,155],xticks=[0,2,4,6,8,10,12],ylabel='距离 / cm',title='(b)  只读串口的有效距离与固件时刻（s）')
a2.axvspan(xx[~good][0],xx[~good][-1],color=peach,lw=0,zorder=-4)
a2.text(xx[~good].mean(),111,'三帧无效',color=warm,ha='center',fontsize=8.6)
save(f,'05_07_capture')
# Analog board connections and measured responses from the GUARD sequence.
f,a=base(760,197,7.8)
text(72,14,'3.3 V',10.2,warm)
ln(58,29,86,29,warm,1.4)
resV(72,29,101,'10 kΩ')
resV(72,101,173,'NTC')
ln(55,155,89,119,warm,1.1);ln(51,155,55,155,warm,1.1)
ground(72,173);circ(72,101,3.7,cool)
arrow(72,101,242,101,cool)
text(174,82,'PC1   /   27 脚',10,cool)
rec(245,20,264,162,'#F6F9FA',navy)
text(377,43,'STM32F103ZCT6',10.8,navy,fontweight='bold')
rec(261,73,101,55,teal,cool);text(311,90,'ADC1',10,cool);text(311,111,'IN11',9,cool)
rec(398,73,94,55,peach,warm);text(445,90,'DAC',10,warm);text(445,111,'OUT1',9,warm)
arrow(364,101,395,101,navy)
text(377,156,'按灯板状态限制补光指令',9.4,navy)
ln(509,101,679,101,warm,1.15);circ(598,101,3.7,warm);text(598,82,'PA4   /   40 脚',10,warm)
a.add_patch(p.Circle((704,101),25,fc='white',ec=navy,lw=1.2));text(704,101,'V',12,navy)
ln(704,126,704,161);ground(704,161);text(598,130,'高阻测量',9.4,mut)
save(f,'04_02_ntc')
gg=js(res/'guard.json')
assert matches_image((root/firmware).read_bytes(), gg['axf_sha256'], firmware)
t=gg['cases'];x=np.arange(1,len(t)+1)
f,(ax,bx)=p.subplots(2,1,figsize=(7.65,3.85),sharex=True)
f.subplots_adjust(hspace=.30)
for u in (ax,bx):
 mesh(u);u.set_xlim(.55,10.45)
 for ix in (3,5):u.axvspan(ix-.25,ix+.25,color=teal,alpha=.90,lw=0,zorder=-2)
ax.axhspan(1200,1500,color=peach,lw=0,zorder=-1)
ax.set(ylim=(-450,5200),yticks=[0,1200,2400,3600],ylabel='NTC 原码')
ax.text(.012,.96,'回差区间   1,200 至 1,500',ha='left',va='top',transform=ax.transAxes,color=warm)
ax.step(x,seq(t,'ntc'),where='mid',color=warm,marker='o',ms=5,mec='white',mew=.8)
for i,r in enumerate(t):tag(ax,i+1,r['ntc'],f"{r['ntc']:,}",navy,-14 if i==7 else 7)
bx.step(x,seq(t,'cap'),where='mid',color=mut,ls='--',lw=1.2,label='亮度上限')
bx.step(x,seq(t,'bright'),where='mid',color=sea,marker='o',ms=5,mec='white',mew=.7,label='补光指令')
bx.set(ylim=(0,128),yticks=[0,40,70,100],ylabel='占空比 / %',xticks=x,xlabel='试验序号')
bx.legend(ncol=2,loc='upper left',bbox_to_anchor=(.20,1.11),facecolor='white')
for i,r in enumerate(t):tag(bx,i+1,r['bright'],str(r['bright'])+'%',sea,6)
save(f,'05_08_guard')
