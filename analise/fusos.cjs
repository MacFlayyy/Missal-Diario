// O mesmo instante em aparelhos de outros fusos e idiomas: todos os textos têm de ser iguais aos de Brasília.
const {pw:{chromium},ORIGEM:ORIGIN}=require('./comum.cjs');
(async()=>{const b=await chromium.launch();let ref=null,ruins=0;
 for(const tz of ['America/Sao_Paulo','UTC','Europe/Lisbon','Asia/Tokyo','America/Los_Angeles','Pacific/Kiritimati','Pacific/Pago_Pago','America/Noronha','America/Rio_Branco','Asia/Kathmandu'])for(const loc of tz==='UTC'?['pt-BR','en-US','ar-EG']:['pt-BR']){
  const ctx=await b.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,timezoneId:tz,locale:loc,serviceWorkers:'block',reducedMotion:'reduce'});await ctx.route(/cloudflareinsights|fonts\.g/,r=>r.abort());
  const p=await ctx.newPage();const e=[];p.on('pageerror',x=>e.push(x.message));await p.goto(ORIGIN+'index.html',{waitUntil:'load'});await p.waitForTimeout(300);
  const out=await p.evaluate(async()=>{const o={inicial:window.currentDateKey+' '+getVisibleDates().slice(-3).join()};const t=()=>document.getElementById('v3').innerText.replace(/\s+/g,' ');
   for(const k of Object.keys(MISSAL_DATA).sort()){render(k);o[k+' tela']=t();v3SetView('cel');o[k+' cel']=t();v3SetView('home');o[k+' copia']=buildDetailedCopyText();o[k+' semana']=[...document.querySelectorAll('#v3Week button')].map(x=>x.dataset.date+x.disabled+x.getAttribute('aria-pressed')).join()+[...document.querySelectorAll('#v3Week .v3-sr')].map(x=>x.textContent).join();}
   document.getElementById('v3MonthBtn').click();await new Promise(r=>setTimeout(r,300));for(let i=0;i<5;i++){o['calendario '+i]=document.getElementById('v3CalSheet').innerText.replace(/\s+/g,' ')+[...document.querySelectorAll('#v3CalGrid button')].map(x=>x.getAttribute('aria-label')).join();document.getElementById('v3CalPrev').click();}
   return o;});
  if(!ref)ref=out;const d=Object.keys(ref).filter(k=>ref[k]!==out[k]);if(d.length||e.length){ruins++;const k=d[0];let i=0;if(k)while(ref[k][i]===out[k][i])i++;console.log('PROBLEMA: difere',tz,loc,d.length,e.slice(0,2),k,k?'\n   Brasília: '+ref[k].slice(Math.max(0,i-40),i+80)+'\n   aqui:     '+out[k].slice(Math.max(0,i-40),i+80):'');}else console.log('igual ',tz,loc,Object.keys(ref).length,'textos |',out.inicial);
  await ctx.close();}
 console.log(`FIM fusos: ${ruins} problema(s)`);await b.close();})();
