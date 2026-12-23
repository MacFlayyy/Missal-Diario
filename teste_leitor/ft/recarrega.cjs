// Recarregar a página derruba o motor do Safari? argv: ORIGIN motor nome
const pw=require('playwright'),cp=require('child_process');const [,,O,eng='webkit',NOME='']=process.argv;
const ps=()=>{try{return cp.execSync('ps -eo pid=,comm=,rss=,pcpu=',{encoding:'utf8'}).split('\n').filter(l=>/Web|WPE|Network|chrome/.test(l)).map(l=>{const [p,c,r,u]=l.trim().split(/\s+/);return `${c.slice(0,14)}:${Math.round(r/1024)}MB/${u}%`;}).join(' ');}catch(e){return'';}};
const CENAS={
 simples:async()=>{},
 dia:async p=>{await p.locator('#v3Week button:not([disabled])').first().click();},
 janelaAberta:async p=>{await p.locator('#v3MonthBtn').click();await p.waitForTimeout(500);},
 janelaFechada:async p=>{await p.locator('#v3MonthBtn').click();await p.waitForTimeout(500);await p.locator('#v3CalSheet [data-v3-close]').click();await p.waitForTimeout(500);},
 janelaVoltar:async p=>{await p.locator('#v3MonthBtn').click();await p.waitForTimeout(500);await p.goBack({timeout:4000,waitUntil:'commit'}).catch(()=>{});await p.waitForTimeout(500);},
 saiuVoltou:async p=>{await p.goBack({timeout:4000,waitUntil:'commit'}).catch(()=>{});await p.waitForTimeout(300);await p.goForward({timeout:9000,waitUntil:'load'}).catch(()=>{});await p.waitForTimeout(500);},
 avancar:async p=>{await p.goForward({timeout:2000,waitUntil:'commit'}).catch(()=>{});await p.waitForTimeout(300);},
 celebracao:async p=>{await p.evaluate(()=>v3SetView('cel'));await p.waitForTimeout(400);},
 rolar:async p=>{await p.evaluate(()=>scrollTo(0,900));await p.waitForTimeout(300);},
 tamanho:async p=>{await p.setViewportSize({width:800,height:600});await p.waitForTimeout(300);},
};
(async()=>{const b=await pw[eng].launch();const tabela={};
for(const mob of [false,true])for(const [cena,faz] of Object.entries(CENAS)){let caiu=0,lento=0,n=0;
 for(let r=0;r<+(process.env.VOLTAS||3);r++){const ctx=await b.newContext({viewport:mob?{width:390,height:844}:{width:1280,height:800},...(eng==='firefox'?{}:{isMobile:mob,hasTouch:mob}),timezoneId:'America/Sao_Paulo',serviceWorkers:'block'});await ctx.route(/cloudflare|fonts\.g|arqbrasilia|instagram/,q=>q.abort());
  await ctx.addInitScript(()=>{const t0=performance.now();const d=s=>console.log('LINHA '+s+' '+Math.round(performance.now()));d('script');document.addEventListener('DOMContentLoaded',()=>d('DCL'));addEventListener('load',()=>d('load'));addEventListener('pageshow',e=>d('pageshow '+e.persisted));addEventListener('pagehide',e=>d('pagehide '+e.persisted));addEventListener('beforeunload',()=>d('beforeunload'));let k=0;const f=()=>{if(k++<3)d('quadro');if(k<4)requestAnimationFrame(f);};requestAnimationFrame(f);});
  const p=await ctx.newPage();p.setDefaultTimeout(3000);let morreu=false,linhas=[],t0=Date.now();p.on('crash',()=>{morreu=true;linhas.push('+'+(Date.now()-t0)+' CAIU');});p.on('console',m=>{if(/^LINHA/.test(m.text()))linhas.push('+'+(Date.now()-t0)+' '+m.text().slice(6));});p.on('request',q=>linhas.push('+'+(Date.now()-t0)+' pede '+q.url().replace(O,'/').slice(0,40)));
  await p.goto('about:blank');await p.goto(O+'index.html',{waitUntil:'load'});await p.waitForTimeout(700);
  for(let k=0;k<4&&!morreu;k++){try{await faz(p);}catch(e){}if(morreu)break;linhas=[];t0=Date.now();const am=[];const rel=setInterval(()=>am.push('+'+(Date.now()-t0)+' '+ps()),2500);await p.reload({waitUntil:'load',timeout:60000}).catch(e=>linhas.push('+'+(Date.now()-t0)+' reload: '+e.message.split('\n')[0]));clearInterval(rel);const ms=Date.now()-t0;n++;if(morreu)caiu++;else if(ms>4000)lento++;
   if((morreu||ms>4000)&&(caiu+lento)<=2)console.log(`${eng} ${mob?'celular':'computador'} ${cena} volta ${r} recarga ${k}: ${morreu?'CAIU':'lenta'} em ${ms} ms\n     ${linhas.slice(0,40).join('\n     ')}\n     processos: ${am.slice(0,8).join('\n                ')}`);
   if(!morreu)await p.waitForTimeout(500);}
  await ctx.close().catch(()=>{});}
 tabela[(mob?'celular ':'computador ')+cena]=`${n} recargas, ${caiu} quedas, ${lento} lentas`;}
console.log(`RECARGA_FIM ${NOME} ${eng}`);for(const k in tabela)console.log('   '+k+': '+tabela[k]);await b.close();process.exit(0);})().catch(e=>{console.error(e);process.exit(1);});
