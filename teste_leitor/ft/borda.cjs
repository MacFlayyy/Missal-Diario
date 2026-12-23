// Quem passa da borda no motor do Safari? argv: ORIGIN motor
const pw=require('playwright');const [,,O,eng='webkit']=process.argv;
const sobra=()=>document.documentElement.scrollWidth-innerWidth;
const acha=()=>{const H=document.documentElement,over=()=>H.scrollWidth-innerWidth;if(over()<=0)return[];const out=[];const desce=(e,p)=>{let achou=false;for(const f of e.children){const old=f.getAttribute('style');f.style.setProperty('display','none','important');const o=over();if(old===null)f.removeAttribute('style');else f.setAttribute('style',old);if(o<=0){achou=true;desce(f,p+' > '+(f.id?'#'+f.id:f.tagName.toLowerCase()+'.'+String(f.className.baseVal??f.className).split(' ').join('.')));}}if(!achou){const r=e.getBoundingClientRect(),c=getComputedStyle(e);out.push(p+' ['+[r.left,r.right].map(x=>Math.round(x*10)/10)+'] sw '+e.scrollWidth+'/'+e.clientWidth+' «'+e.textContent.trim().slice(0,60)+'» pos '+c.position+' ov '+c.overflow);}};desce(document.body,'body');return out.slice(0,4);};
(async()=>{const b=await pw[eng].launch();let casos=0,ruins=0;
for(const [w,h] of [[320,568],[360,640],[390,844]]){const ctx=await b.newContext({viewport:{width:w,height:h},...(eng==='firefox'?{}:{isMobile:true}),hasTouch:true,timezoneId:'America/Sao_Paulo',serviceWorkers:'block',reducedMotion:'reduce'});await ctx.route(/cloudflare|fonts\.g/,r=>r.abort());const p=await ctx.newPage();await p.goto(O+'index.html');await p.waitForTimeout(700);
 const dias=await p.evaluate(()=>getVisibleDates().slice(-14));const mede=async nome=>{casos++;const s=await p.evaluate(sobra);if(s>0){ruins++;if(ruins<=25)console.log(`${eng} ${w}px ${nome}: passa ${s}\n     `+(await p.evaluate(acha)).join('\n     '));}};
 for(const d of dias){await p.evaluate(d=>render(d),d);await p.waitForTimeout(60);await mede(d+' início');
  for(const [n,q] of [['Mais','.v3-gt[data-v3-tab="more"]'],['calendário','.v3-gt[data-v3-tab="cal"]']]){await p.locator(q).click();await p.waitForTimeout(250);await mede(d+' '+n+' aberto');await p.keyboard.press('Escape');await p.waitForTimeout(250);await mede(d+' '+n+' fechado com Esc');}
  if(d==='2026-12-27'||d===dias[0]){for(let k=0;k<34;k++){await p.keyboard.press('Tab');await p.waitForTimeout(30);const f=await p.evaluate(()=>{const e=document.activeElement;return (e.id||e.className||e.tagName)+' '+e.textContent.trim().slice(0,20);});await mede(d+' foco em '+f);}await p.evaluate(()=>{document.activeElement.blur();scrollTo(0,0);});}
  await p.evaluate(()=>v3SetView('cel'));await p.waitForTimeout(60);await mede(d+' celebração');await p.evaluate(()=>v3SetView('home'));}
 // mudar de tamanho com a página aberta
 for(const [a,c] of [[844,390],[768,1024],[w,h],[390,844],[w,h]]){await p.setViewportSize({width:a,height:c});await p.waitForTimeout(400);await mede(`depois de virar para ${a}x${c}`);}
 await ctx.close();}
console.log(`BORDA_FIM ${eng} casos ${casos} com sobra ${ruins}`);await b.close();process.exit(0);})().catch(e=>{console.error(e);process.exit(1);});
