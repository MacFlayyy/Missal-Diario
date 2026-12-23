const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const [origin,arq]=process.argv.slice(2);const dias=JSON.parse(fs.readFileSync(arq));const b=await chromium.launch();
 const ctx=await b.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,timezoneId:'America/Sao_Paulo',serviceWorkers:'block'});await ctx.route(/cloudflareinsights/,r=>r.abort());
 const p=await ctx.newPage();p.on('pageerror',e=>console.log('ERRO JS',e.message));await p.goto(origin,{waitUntil:'load'});await p.waitForTimeout(1500);
 const r=await p.evaluate(async dias=>{
  const KEY=window.currentDateKey, orig=data[KEY], out=[]; const P=CanvasRenderingContext2D.prototype, ft=P.fillText, tb=HTMLCanvasElement.prototype.toBlob; let reg=[];
  P.fillText=function(t,x,y,mw){const w=this.measureText(t).width, real=mw?Math.min(w,mw):w, a=this.textAlign, l=a==='center'?x-real/2:a==='right'?x-real:x; const px=parseFloat((this.font.match(/([\d.]+)px/)||[])[1]);
    reg.push({t:String(t),l,r:l+real,y0:y-px*.72,y1:y+px*.2,aperto:mw?mw/w:9,W:this.canvas.width,H:this.canvas.height});return ft.apply(this,arguments);};
  HTMLCanvasElement.prototype.toBlob=function(cb){cb(new Blob(['x']));};
  let n=0;
  for(const {k,e} of dias){data[KEY]=e; window.currentDateKey=KEY; reg=[]; await buildShareImageBlob(); n++;
   for(const a of reg){ if(a.t.includes('…')) out.push([k,'cortado com …',a.t]); if(a.r>a.W-6||a.l<6||a.y1>a.H||a.y0<0) out.push([k,'sai da imagem',a.t,Math.round(a.r)]); if(a.aperto<.8) out.push([k,'espremido',a.t,a.aperto.toFixed(2)]); }
   for(let i=0;i<reg.length;i++) for(let j=i+1;j<reg.length;j++){const a=reg[i],c=reg[j]; if(a.t===c.t&&a.l===c.l) continue; if(Math.min(a.r,c.r)-Math.max(a.l,c.l)>3&&Math.min(a.y1,c.y1)-Math.max(a.y0,c.y0)>3) out.push([k,'um texto sobre o outro',a.t+' × '+c.t]);}
   const tit=reg.map(a=>a.t).join(' '); for(const w of e.celebration.split(/\s+/)) if(!tit.includes(w)) {out.push([k,'falta palavra do nome',w,e.celebration]);break;}
  }
  data[KEY]=orig; return {out,n};
 },dias);
 const vis=new Map();for(const o of r.out){const c=o[1]+'|'+o[2];vis.set(c,(vis.get(c)||[0,o]));vis.get(c)[0]++;}
 console.log('imagens',r.n,'achados',r.out.length,'diferentes',vis.size);[...vis.values()].slice(0,60).forEach(([n,o])=>console.log(n,JSON.stringify(o)));await b.close();})().catch(e=>{console.error(e);process.exit(1)});
