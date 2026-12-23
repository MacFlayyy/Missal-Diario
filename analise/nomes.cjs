// Toda celebração possível (de "Natal do Senhor" ao nome mais comprido) em toda largura: nada cortado, espremido ou fora da tela.
// Uso: python nomes_dados.py /tmp/nomes.json && node nomes.cjs /tmp/nomes.json [larguras]
const {pw:{chromium},ORIGEM}=require('./comum.cjs');const fs=require('fs');
(async()=>{const [arq,larguras='320,390,768,1280',modo]=process.argv.slice(2),origin=ORIGEM;const dias=JSON.parse(fs.readFileSync(arq));const b=await chromium.launch();let falhas=0,feitos=0;const vistos=new Set();
 for(const w of larguras.split(',').map(Number)){
  const ctx=await b.newContext({viewport:{width:w,height:844},isMobile:w<700,hasTouch:w<700,timezoneId:'America/Sao_Paulo',serviceWorkers:'block'});await ctx.route(/cloudflareinsights/,r=>r.abort());
  const p=await ctx.newPage();p.on('pageerror',e=>{falhas++;console.log('PROBLEMA: erro na página',w,e.message)});await p.goto(origin,{waitUntil:'load'});await p.waitForTimeout(4200);
  await p.addStyleTag({content:'*,*::before,*::after{animation:none!important;transition:none!important}'});
  const r=await p.evaluate(({dias,modo})=>{
   const KEY=window.currentDateKey, orig=data[KEY], out=[]; let n=0;
   const caixa=(sel)=>[...document.querySelectorAll(sel)].filter(e=>e.offsetParent&&e.getClientRects().length);
   for(const vista of (modo==='cel'?['cel']:['home','cel'])){
    v3SetView(vista);
    for(const {k,e} of dias){
     data[KEY]=e; render(KEY); n++;
     const W=document.documentElement.clientWidth;
     if(document.documentElement.scrollWidth>W+1) out.push([vista,k,e.celebration.slice(0,60),'página mais larga que a tela',document.documentElement.scrollWidth]);
     for(const el of caixa('#v3 *')){
       if(el.closest('[aria-hidden="true"]')||el.classList.contains('v3-sr')) continue;
       const cs=getComputedStyle(el); const rect=el.getBoundingClientRect();
       const temTexto=[...el.childNodes].some(x=>x.nodeType===3&&x.data.trim());
       if(!temTexto) continue;
       if((cs.overflowX!=='visible'||cs.textOverflow==='ellipsis')&&el.scrollWidth>el.clientWidth+1) out.push([vista,k,e.celebration.slice(0,60),'texto cortado',(el.id||el.className||el.tagName)+': '+el.textContent.trim().slice(0,70)]);
       if(cs.webkitLineClamp!=='none'&&el.scrollHeight>el.clientHeight+2) out.push([vista,k,e.celebration.slice(0,60),'linhas cortadas',(el.id||el.className)+': '+el.textContent.trim().slice(0,70)]);
       if((rect.right>W+1||rect.left<-1)&&!el.closest('.v3-week,.v3-glass')) out.push([vista,k,e.celebration.slice(0,60),'passa da borda',(el.id||el.className||el.tagName)+' '+Math.round(rect.right)]);
     }
     const t=document.getElementById(vista==='cel'?'v3CelTitle':'v3Title')||document.getElementById('v3Title');
     if(t&&vista==='home'&&t.textContent.trim().indexOf(e.celebration.split('—')[0].trim().slice(0,30))<0) out.push([vista,k,e.celebration,'título diferente',t.textContent.trim()]);
    }}
   data[KEY]=orig; render(KEY); return {out,n};
  },{dias,modo});
  feitos+=r.n; for(const o of r.out){const ch=o[0]+o[3]+String(o[4]).slice(0,40);falhas++; if(!vistos.has(ch)&&vistos.size<40){vistos.add(ch);console.log('PROBLEMA: '+w+' px',JSON.stringify(o));}}
  console.log('largura',w,'renderizações',r.n,'achados',r.out.length);await ctx.close();}
 console.log(`FIM nomes nas telas: ${falhas} problema(s) — ${feitos} telas`);await b.close();})().catch(e=>{console.log('A ANÁLISE PAROU: '+(e&&e.stack||e));process.exit(0)});
