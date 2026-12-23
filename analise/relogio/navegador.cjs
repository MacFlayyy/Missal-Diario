// Relógio falso: com FAKE_ISO=2027-03-28T09:00:00-03:00, o Node e as páginas do Playwright acham que é aquele instante. Só para teste.
const iso=process.env.FAKE_ISO;
if(iso){
  const R=Date, off=new R(iso).getTime()-R.now();
  class D extends R{constructor(...a){if(a.length===0)super(R.now()+off);else super(...a);}static now(){return R.now()+off;}}
  global.Date=D;
  const code=`(()=>{const off=${off};const R=Date;class D extends R{constructor(...a){if(a.length===0)super(R.now()+off);else super(...a);}static now(){return R.now()+off;}}window.Date=D;})()`;
  const M=require('module'), load=M._load;
  M._load=function(name,...rest){
    const m=load.call(this,name,...rest);
    if(name==='playwright'&&!m.__fake){
      m.__fake=true;
      for(const t of ['chromium','webkit','firefox']){
        const launch=m[t].launch.bind(m[t]);
        m[t].launch=async(...a)=>{const b=await launch(...a);const nc=b.newContext.bind(b);
          b.newContext=async(...x)=>{const c=await nc(...x);await c.addInitScript(code);return c;};
          b.newPage=async(...x)=>{const c=await b.newContext(...x);const p=await c.newPage();return p;};
          return b;};
      }
    }
    return m;
  };
}
