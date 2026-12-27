const fs=require('fs'),path=require('path'),esbuild=require('esbuild');
const live=process.argv.includes('--live');
const license=fs.readFileSync(path.resolve(path.dirname(require.resolve('three')),'../LICENSE'),'utf8');
const a=esbuild.buildSync({
  entryPoints:[live?'live-board.js':'board.js'],bundle:true,minify:true,write:false,
  format:'iife',legalComments:'none',nodePaths:(process.env.NODE_PATH||'').split(path.delimiter).filter(Boolean)
}).outputFiles[0].text;
if(live){
  fs.writeFileSync('../../simulation/web/board.min.js','/*! Three.js\n'+license+'*/\n'+a.replace(/[ \t]+(?=\r?\n)/g,''));
}else{
  const src=fs.readFileSync('board.template','utf8').replace('%LICENSE%',()=>license).replace('%APP%',()=>a.replace(/<\/script/gi,'<\\/script'));
  fs.mkdirSync('../../hardware/layout',{recursive:true});fs.writeFileSync('../../hardware/layout/StudyBoard.html',src);
}
