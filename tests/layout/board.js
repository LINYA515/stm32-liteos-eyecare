import * as T from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
import {GLTFExporter} from 'three/examples/jsm/exporters/GLTFExporter.js';
const scene=new T.Scene(),camera=new T.OrthographicCamera(-110,110,71,-71,1,1200),mount=document.querySelector('#model');
const renderer=new T.WebGLRenderer({antialias:true,alpha:false,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(2,devicePixelRatio));renderer.setClearColor(0xf8fafb);
renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;mount.append(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);controls.minZoom=.65;controls.maxZoom=8;controls.maxPolarAngle=Math.PI/2*.994;
const key=new T.DirectionalLight(0xfff2df,2.12);key.position.set(-80,175,80);
key.castShadow=true;Object.assign(key.shadow.camera,{left:-152,right:152,top:140,bottom:-140,near:1,far:480});key.shadow.mapSize.set(4096,4096);key.shadow.bias=-.00016;key.shadow.normalBias=.05;
scene.add(key,new T.HemisphereLight(0xe8f5ff,0xf5ebd2,1.8));
const rim=new T.DirectionalLight(0xd3efff,1.55);rim.position.set(120,90,-130);scene.add(rim);
const board=new T.Group();board.position.set(-96,0,-60);scene.add(board);
const pad='#d7ae5a',tin='#a9b5be',white='#edf7f3',metal='#95a5b1',black='#192530',coal='#30383f',teal='#0c5a5c',blue='#17518a',amber='#ef892d',beige='#ccaf80',dark='#092d34';
const mats=new Map();
function material(c){if(typeof c!='string')return c;if(!mats.has(c))mats.set(c,new T.MeshStandardMaterial({color:c,roughness:.72,metalness:[tin,metal,pad].includes(c)?.29:.025}));return mats.get(c)}
let root=board,defs=[];
function part(id,n,x,z,w,h,pins){root=new T.Group();root.name=id+' '+n;board.add(root);defs.push({id,n,x,z,w,h,pins});}
function item(geo,x,z,y,c){let o=new T.Mesh(geo,material(c));o.position.set(x,y,z);root.add(o);o.receiveShadow=o.castShadow=true;return o}
function box(x,z,y,w,d,h,c){return item(new T.BoxGeometry(w,h,d),x,z,y+h/2,c)}
function cyl(x,z,y,r,h,c,r2=r){return item(new T.CylinderGeometry(r2,r,h,48),x,z,y+h/2,c)}
function tube(x,z,y,r,h,c){let m=item(new T.CylinderGeometry(r,r,h,72),x,z+h/2,y,c);m.rotation.x=Math.PI/2;return m}
function txt(x,z,y,text,size=1.7,color=white,ang=0){
 const ca=document.createElement('canvas');let ctx=ca.getContext('2d');ctx.font='bold 68px Arial';let w=Math.ceil(ctx.measureText(text).width)+12;
 ca.width=w;ca.height=90;ctx=ca.getContext('2d');ctx.font='bold 68px Arial';ctx.textBaseline='middle';ctx.textAlign='center';ctx.fillStyle=color;ctx.fillText(text,w/2,48);
 let t=new T.CanvasTexture(ca);t.colorSpace=T.SRGBColorSpace;t.anisotropy=4;
 let o=item(new T.PlaneGeometry(size*w/68,size*90/68),x,z,y+.027,new T.MeshBasicMaterial({map:t,transparent:true,depthWrite:false}));o.rotation.order='YXZ';o.rotation.x=-Math.PI/2;o.rotation.y=ang;o.castShadow=false;o.receiveShadow=false;return o}
function rail(x,z,n,axis='x',high=3){const dx=axis==='x';box(x,z,0,dx?n*2.54:2.54,dx?2.54:n*2.54,high,black);
for(let a=0;a<n;a++){let v=(a-(n-1)/2)*2.54;box(x+(dx?v:0),z+(dx?0:v),high,.68,.68,2.1,pad)}}
function chip(x,z,y,w,h,n,label){box(x,z,y+.14,w,h,1.45,black);dot(x-w*.37,z-h*.29,y+1.59,.34,metal);
for(let a=0;a<n/2;a++)for(let t of [-1,1])box(x+1.27*(a-(n/2-1)/2),z+t*(h/2+.4),y, .52,1.28,.6,tin);
txt(x,z,y+1.6,label,Math.min(1.43,w/label.length*1.4),'#d9e3e6')}
function dot(x,z,y,r,c){cyl(x,z,y,r,.035,c)}
function smd(x,z,c=beige,rot=false){box(x,z,0,rot?1.24:2.1,rot?2.1:1.24,.65,tin);box(x,z,0,rot?1.3:1.2,rot?1.2:1.3,.73,c)}
function via(x,z){dot(x,z,0,.83,pad);dot(x,z,.04,.46,dark)}
function frame(x,z,w,h){for(let a of [-1,1]){box(x,z+a*h/2,.01,w,.21,.014,white);box(x+a*w/2,z,.01,.21,h,.014,white)}}
function riser(x,z,h){cyl(x,z,0,1.9,h,pad);cyl(x,z,h,1.5,.7,tin);box(x,z,h+.7,2.1,.3,.12,coal)}
let shape=new T.Shape();shape.moveTo(3,0);shape.lineTo(189,0);shape.quadraticCurveTo(192,0,192,3);shape.lineTo(192,117);shape.quadraticCurveTo(192,120,189,120);shape.lineTo(3,120);shape.quadraticCurveTo(0,120,0,117);shape.lineTo(0,3);shape.quadraticCurveTo(0,0,3,0);
for(let x of [5,187])for(let z of [5,115]){let p=new T.Path();p.absarc(x,z,1.6,0,2*Math.PI,true);shape.holes.push(p);
let ring=item(new T.RingGeometry(1.6,3.05,48),x,z,.04,pad);ring.rotation.x=-Math.PI/2;
cyl(x,z,-5,2.7,3.4,coal)}
let pcb=item(new T.ExtrudeGeometry(shape,{depth:1.6,bevelEnabled:false,curveSegments:24}),0,0,0,teal);
pcb.rotation.x=Math.PI/2;pcb.name='PCB 192 x 120 x 1.6 mm';
txt(145,114,0,'STUDY   /   ZC    REV.A',2.4);txt(23,115,0,'LAYOUT STUDY',1.9);
part('U1','STM32F103ZCT6',92,57,22,22,'LQFP144');
frame(92,57,23.5,23.5);box(92,57,.13,20,20,1.39,black);
for(let n=0;n<144;n++){
 let a=Math.floor(n/36),v=((n%36)-17.5)*.5;
 let x=[-10.52,v,10.52,-v][a],z=[v,10.52,-v,-10.52][a];
 box(92+x,57+z,.015,a%2?.22:1.14,a%2?1.14:.22,.24,tin);
 box(92+x*(a%2?1:.965),57+z*(a%2?.965:1),.25,a%2?.22:.39,a%2?.39:.22,.52,tin);
}
dot(83.65,48.68,1.52,.56,metal);dot(79.2,47.7,0,.53,white);txt(92,55,1.52,'STM32',3);txt(92,59.4,1.52,'F103ZCT6',2.28);txt(92,63.6,1.52,'LQFP144',1.28,metal);
txt(78,44,0,'U1',1.85);
for(let s of [-1,1])for(let v of [-9,-5,1,6,10]){smd(92+s*13.1,57+v);smd(92+v,57+s*13.1,beige,true)}
smd(92,70.1,beige,true);box(107.8,66,0,2.6,4.5,2.5,amber);smd(107.7,62);
for(let [x,z] of [[74,57],[89,39]]){box(x,z,0,3.2,5,1.1,tin);box(x,z,.93,2.7,4.4,.38,metal)}
for(let [x,z] of [[74,52.4],[74,61.6],[84,38.6],[94,38.6]])smd(x,z);
part('DS1','八位数码管',94,14,78,15,'PA5 / PA7 / PA8 · PF8–PF15');
box(94,14,0,78,15,7,black);
for(let i=0;i<8;i++){let x=94+(i-3.5)*9.68;
let segments=[[0,-5,5,.94],[2.77,-2.5,.95,4.35],[2.77,2.5,.95,4.35],[0,5,5,.94],[-2.77,2.5,.95,4.35],[-2.77,-2.5,.95,4.35],[0,0,5,.94]];
let marks=['0456','6','01643','05623','6','012345','012345',''][i];
segments.forEach(([u,v,w,h],j)=>box(x+u,14+v,7,w,h,.03,marks.includes(j)?'#fc6043':'#4b4143'));
dot(x+4,19,7,.53,'#4b4143')}
chip(93,28,0,10.3,4.3,16,'595');for(let i=0;i<8;i++)smd(61+3.2*i,26,black,true);
for(let i=0;i<8;i++){let x=103+i*4;box(x,28,0,2.6,3,.96,black);for(let k of [-1,1])box(x+k*.9,29.8,0,.46,1,.5,tin)}
txt(69,32,0,'DS1   /   SPI1',1.8);
part('D1–D8','进度灯',30,12,39,5,'PF0–PF7');
for(let i=0;i<8;i++){let x=12.5+i*5;box(x,12,0,3,3.6,1.1,white);box(x,12,1.1,2.1,2.5,.5,i<4?amber:'#d2cda2');smd(x,16.6,black)}
txt(30,6.3,0,'D1    .    .    .    .    .    .    D8',1.8);
part('OLED1','SSD1306 显示模块',33,42,28,28,'PB6 / PB7 · I²C1');
box(33,42,4,28,28,1.5,blue);
for(let x of [21,45])for(let z of [30,54])riser(x,z,5.5);
box(33,42,5.5,26.5,18.5,1.6,black);box(33,42,7.12,23.7,13.7,.19,'#03171e');
txt(33,39,7.35,'FOCUS',2.3,'#98efee');txt(33,44.2,7.35,'25:00',4.75,'#9cffee');
for(let j=0;j<4;j++)via(29+j*2.54,25);txt(32,60,0,'OLED1    0x3C',1.85);
part('U3','24LC02B',58,43,5,6,'PB6 / PB7 · 0x50');
chip(58,43,0,5.2,4,8,'02B');smd(64,41,black);smd(64,44,black);txt(58,49,0,'U3   0x50',1.7);
part('J1','USB 串口',4,33,9,12,'PA9 / PA10');
box(4,33,0,9,12,4.2,metal);box(-.54,33,.5,.45,10,3,black);box(-.9,33,1.6,.4,8,.75,tin);chip(13,33,0,5,4,8,'UART');
txt(9,43,0,'USB',1.8);rail(22,68,5);txt(22,72,0,'SWD',1.85);
part('U4','DS18B20',7.5,58,6,6,'PG11 · 1-Wire');
for(let x of [6.2,7.5,8.8])box(x,58,0,.42,.42,5,tin);
cyl(7.5,58,5,2.6,4.6,black);smd(13,58,black,true);txt(8,65,0,'U4',1.8);
part('R1','光敏电阻',23,84,6,6,'PA2 · ADC1_IN2');
cyl(23,84,0,2.58,4,beige);dot(23,84,4,2.1,'#ffbb79');for(let k=-1;k<=1;k++)box(23+k,84,4.05,.3,3,.08,'#974826');
smd(28,84,black,true);txt(23,90,0,'LDR',1.8);
part('RV1','调光旋钮',48,78,13,13,'PA3 · ADC1_IN3');
box(48,78,0,12,12,5,metal);cyl(48,78,5,6.4,10,black);
for(let i=0;i<20;i++){let a=i*Math.PI/10;cyl(48+6.19*Math.cos(a),78+6.19*Math.sin(a),6,.32,8,coal)}
cyl(48,78,15,5.3,.23,metal);box(48,74.5,15.29,.77,4,.17,white);txt(48,89,0,'RV1',1.85);
part('KB1–4','独立按键',39.5,102,50,8,'PE0 / PE1 / PD6 / PD7');
for(let i=0;i<4;i++){let x=18.5+i*14;box(x,102,0,7,7,3,black);box(x,102,3,6.6,6.6,.44,tin);
cyl(x,102,3.45,2.38,2.25,i===3?amber:black);txt(x,108.75,0,'KB'+(i+1),1.92);
for(let m of [-1,1])for(let v of [-1,1])box(x+m*4,102+v*2.5,0,1.4,.75,.5,tin)}
part('BZ1','蜂鸣器',124,44,13,13,'PB8 · TIM4_CH3');
cyl(124,44,0,6.35,8,black);dot(124,44,8,1.58,'#060a0c');txt(124,54,0,'BZ1',1.9);
part('D9','共阳 RGB',152,12,9,9,'PB13–PB15');
box(152,12,0,6.2,6.2,1.45,white);cyl(152,12,1.45,2.7,1.35,'#ffaf58');
for(let k=0;k<3;k++)smd(158+k*2.7,12,black,true);txt(152,19.4,0,'RGB',1.9);
part('M1','直流风扇',158,49,40,40,'PD12 / PD13 · L9110S');
box(158,49,.08,40,40,8,coal);cyl(158,49,8.1,18.9,.35,'#0b171c');
for(let n=0;n<7;n++){let a=Math.PI*2*n/7;let blade=cyl(158+11.7*Math.sin(a),49+11.7*Math.cos(a),8.44,4.8,1.54,'#465560');blade.scale.z=1.4;blade.scale.x=.74;blade.rotation.y=a+.54}
cyl(158,49,8.4,6.5,2.7,black);dot(158,49,11.12,4.75,metal);
for(let x of [141.9,174.1])for(let z of [32.9,65.1])riser(x,z,8.16);
txt(158,73,0,'M1   /   DC FAN',2);
part('U5','电机驱动',142,82,6,6,'L9110S');
chip(142,82,0,5.4,4,8,'9110');txt(142,88,0,'U5',1.6);
cyl(152,83,0,3.4,9,black);dot(152,83,9,3.1,tin);rail(164,83,2);
part('J4','无线扩展座',170,99,4,16,'PB10 / PB11 · USART3');
rail(170,99,6,'z');txt(177,99,0,'USART3',1.75,white,Math.PI/2);
rail(147,99,4);txt(147,105,0,'UART4',2.1);
part('US1','超声波测距',100,103,45,16,'PC0 / PC6 · TIM8_CH1');
box(100,102.6,1.25,45,1.6,20.5,blue);
for(let x of [86.75,113.25]){
 tube(x,103.4,11.65,8.1,12,metal);tube(x,115.4,11.65,7.5,.35,tin);tube(x,115.75,11.65,6.72,.15,black);
 for(let a=-6;a<=6;a++){let w=Math.sqrt(42-a*a)*2;box(x,115.93,11.65+a,w,.08,.09,metal);box(x+a,115.93,11.65-w/2,.09,.08,w,metal)}
}
rail(100,100,4);txt(100,95,0,'US1    /    HC-SR04',2.1);
for(let x of [66,118])for(let k=0;k<6;k++){via(x,57+k*3);via(x+2.6,57+k*3)}
for(let j=0;j<17;j++){via(70+j*2.54,79);via(70+j*2.54,81.54)}
txt(90,86,0,'I/O EXPANSION',2.1);
for(let k=0;k<5;k++){smd(60+k*3,90,black,true);smd(105+k*3,35,beige,true)}
const plane=new T.Mesh(new T.PlaneGeometry(1100,1100),new T.ShadowMaterial({color:0x203744,opacity:.19}));plane.rotation.x=-Math.PI/2;plane.position.y=-5.08;plane.receiveShadow=true;scene.add(plane);
const render=()=>renderer.render(scene,camera);
let mode='view';
function pose(name){
 mode=name;let top=name==='top',chip=name==='chip';
 let w=mount.clientWidth,h=mount.clientHeight;
 renderer.setSize(w,h);
 let z=Math.max(chip?38:top?204:233,w/h*(chip?30:top?132:154));
 camera.left=-z/2;camera.right=z/2;camera.top=z*h/w/2;camera.bottom=-camera.top;camera.zoom=1;
 controls.target.set(chip?-4:0,chip?1:4,chip?-3:0);
 camera.position.copy(controls.target).add(new T.Vector3(...(top?[0,400,.001]:chip?[58,170,89]:[74,221,197])));
 camera.updateProjectionMatrix();controls.update();render()
}
controls.addEventListener('change',render);window.addEventListener('resize',()=>pose(mode));
window.pose=pose;window.defs=defs;document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>pose(b.dataset.view));
document.querySelector('#save').onclick=()=>{let obj=board.clone();obj.position.multiplyScalar(.001);obj.scale.setScalar(.001);new GLTFExporter().parse(obj,buf=>{
 let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([buf],{type:'model/gltf-binary'}));a.download='StudyBoard.glb';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
},console.error,{binary:true});};
document.querySelector('#parts').innerHTML=defs.map(s=>'<tr><td>'+s.id+'</td><td>'+s.n+'</td><td>'+s.pins+'</td></tr>').join('');
pose('view');window.ready=true;