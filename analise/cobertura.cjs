/* Pré-carregado com NODE_OPTIONS=--require e COBERTURA=PASTA: guarda que partes do JavaScript da página cada auditoria executou (Chromium). */
const fs=require('fs'),crypto=require('crypto');const OUT=process.env.COBERTURA;
if(OUT){
  const M=require('module'),load=M._load;
  const vivos=new Set();
  async function guarda(p){ if(!vivos.has(p)) return; vivos.delete(p);
    try{const r=await p.coverage.stopJSCoverage();
      for(const e of r){ if(!/index\.html|\/$|Standalone|\?/.test(e.url)&&!/127\.0\.0\.1/.test(e.url)) continue; if(!e.source||e.source.length<2000) continue; if(/data\.js|status\.js|devocoes\.js|sw\.js/.test(e.url)) continue;
        const h=crypto.createHash('md5').update(e.source).digest('hex').slice(0,12); const f=`${OUT}/src-${h}.js`; if(!fs.existsSync(f)) fs.writeFileSync(f,e.source);
        const n=e.source.length; const cov=new Int8Array(n).fill(-1);
        const fns=e.functions.map(x=>x.ranges).sort((a,b)=>(b[0].endOffset-b[0].startOffset)-(a[0].endOffset-a[0].startOffset));
        for(const rs of fns) for(const g of rs) cov.fill(g.count>0?1:0,g.startOffset,g.endOffset);
        const seg=[];let i=0;while(i<n){if(cov[i]===1){let j=i;while(j<n&&cov[j]===1)j++;seg.push([i,j]);i=j;}else i++;}
        fs.appendFileSync(`${OUT}/cov-${h}.jsonl`,JSON.stringify(seg)+'\n');
      }}catch(err){}}
  M._load=function(name,...rest){const m=load.call(this,name,...rest);
    if(name==='playwright'&&!m.__cov){m.__cov=true;
      const launch=m.chromium.launch.bind(m.chromium);
      m.chromium.launch=async(...a)=>{const b=await launch(...a);const ctxs=new Set();
        const prep=c=>{ctxs.add(c);const np=c.newPage.bind(c);const meus=new Set();
          c.newPage=async(...x)=>{const p=await np(...x);try{await p.coverage.startJSCoverage({resetOnNavigation:false,reportAnonymousScripts:false});vivos.add(p);meus.add(p);}catch(e){}
            const cl=p.close.bind(p);p.close=async(...y)=>{await guarda(p);return cl(...y);};return p;};
          const cc=c.close.bind(c);c.close=async(...y)=>{for(const p of meus) await guarda(p);return cc(...y);};return c;};
        const nc=b.newContext.bind(b);b.newContext=async(...x)=>prep(await nc(...x));
        b.newPage=async(...x)=>{const c=await b.newContext(...x);return c.newPage();};
        const bc=b.close.bind(b);b.close=async(...y)=>{for(const p of [...vivos]) await guarda(p);return bc(...y);};
        return b;};
      const lp=m.chromium.launchPersistentContext&&m.chromium.launchPersistentContext.bind(m.chromium);
    }
    return m;};
}
