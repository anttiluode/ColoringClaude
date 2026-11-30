// Pull Sol's own rng + graph() out of round2.cjs (text, unmodified) and dump the 90 test graphs.
const fs=require('fs');
const src=fs.readFileSync(process.argv[2],'utf8');
const grab=(name)=>{const i=src.indexOf('function '+name+'(');let d=0,j=src.indexOf('{',i);for(;j<src.length;j++){if(src[j]==='{')d++;else if(src[j]==='}'){d--;if(!d)break;}}return src.slice(i,j+1);};
const code=grab('rng')+'\nconst draw=(r,n)=>Math.floor(r()*n);\n'+grab('graph')+'\nreturn graph;';
const graph=new Function(code)();
const out=[];
for(const [fi,fam] of ['random','block','shift'].entries())for(let i=0;i<30;i++){const seed=50000+fi*1000+i;const g=graph(seed,fam);out.push({family:fam,seed,n:g.n,edges:g.edges});}
for(let i=0;i<4;i++){const g=graph(60000+i,'random',true);out.push({family:'K4control',seed:60000+i,n:g.n,edges:g.edges});}
console.log(JSON.stringify(out));
