import {createBoard} from './geometry.js';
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
const {board,defs}=createBoard(scene);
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
