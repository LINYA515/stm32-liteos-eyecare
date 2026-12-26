const fs=require('fs'),path=require('path'),esbuild=require('esbuild');
const a=esbuild.buildSync({entryPoints:['board.js'],bundle:true,minify:true,write:false,format:'iife',legalComments:'none'}).outputFiles[0].text;
const src=fs.readFileSync('board.template','utf8').replace('%LICENSE%',()=>fs.readFileSync('node_modules/three/LICENSE','utf8')).replace('%APP%',()=>a.replace(/<\/script/gi,'<\\/script'));
fs.mkdirSync('../../hardware/layout',{recursive:true});fs.writeFileSync('../../hardware/layout/StudyBoard.html',src);
