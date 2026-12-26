const {chromium}=require("playwright"),fs=require('fs'),path=require('path'),{pathToFileURL}=require('url');
(async()=>{const dest=path.resolve('hardware/layout'),fig=path.resolve('docs/工程插图');
const browser=await chromium.launch({headless:true,channel:'msedge',args:['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});
try{
 const p=await browser.newPage({viewport:{width:2400,height:1560},deviceScaleFactor:1,acceptDownloads:true});
 p.on('pageerror',e=>console.log("ERROR",e.message.slice(0,150)));
 await p.goto(pathToFileURL(path.join(dest,'StudyBoard.html')).href+'#fig');
 await p.waitForFunction(()=>window.ready,undefined,{timeout:20000});
 const defs=await p.evaluate(()=>window.defs);console.log('parts',defs.length);fs.writeFileSync(path.join(dest,'placements.json'),JSON.stringify(defs,null,2));
 for(let [view,width,height] of [['view',2400,1570],['top',2400,1540],['chip',1600,1250]]){
   await p.setViewportSize({width,height});await p.evaluate(mode=>window.pose(mode),view);
   await p.waitForTimeout(650);await p.screenshot({path:path.join(fig,'layout_'+view+'.png')})
 }
 await p.evaluate(()=>{document.body.className='';window.pose('view')})
 const [dl]=await Promise.all([p.waitForEvent('download',{timeout:30000}),p.locator('#save').click()]);await dl.saveAs(path.join(dest,'StudyBoard.glb'));
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1})