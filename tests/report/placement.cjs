const {chromium}=require("playwright"),path=require('path'),{pathToFileURL}=require('url');
(async()=>{const br=await chromium.launch({channel:'msedge',headless:true,args:['--disable-gpu']});try{
 const p=await br.newPage({viewport:{width:2500,height:1470}});let dir=path.resolve('docs/工程插图');
 await p.goto(pathToFileURL(path.join(dir,'03_04_placement.svg')).href);await p.evaluate(()=>document.fonts.ready);
 await p.screenshot({path:path.join(dir,'03_04_placement.png')});}finally{await br.close()}})()