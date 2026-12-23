const {chromium,webkit}=require('playwright');
const fs=require('fs');const path=require('path');
const ROOT=path.join(process.cwd(),'today-audit-results');fs.mkdirSync(ROOT,{recursive:true});
/* Design v3. AUDIT_ORIGIN permite conferir uma cópia local antes de publicar. */
const origin=process.env.AUDIT_ORIGIN||'https://missaldiario.com.br/';
const brDate=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{
 timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'
}).formatToParts(new Date()).map(part=>[part.type,part.value]));
const today=`${brDate.year}-${brDate.month}-${brDate.day}`;
const configs=[
 {name:'android-small',engine:'chromium',width:320,height:700,mobile:true},
 {name:'android-regular',engine:'chromium',width:360,height:800,mobile:true},
 {name:'iphone-small',engine:'webkit',width:375,height:667,mobile:true},
 {name:'iphone',engine:'webkit',width:390,height:844,mobile:true},
 {name:'iphone-large',engine:'webkit',width:430,height:932,mobile:true},
 {name:'tablet',engine:'chromium',width:768,height:1024,mobile:false},
 {name:'desktop',engine:'chromium',width:1440,height:900,mobile:false},
 {name:'landscape',engine:'webkit',width:667,height:375,mobile:true}
];
const checks=[],fails=[],warnings=[],screenData=[];
function test(scope,name,pass,detail={}){const obj={scope,name,pass:!!pass,detail};checks.push(obj);console.log((pass?'PASS ':'FAIL ')+scope+' '+name+' '+JSON.stringify(detail).slice(0,600));if(!pass)fails.push(obj)}
function warn(scope,name,detail={}){const obj={scope,name,detail};warnings.push(obj);console.log('WARN '+scope+' '+name+' '+JSON.stringify(detail).slice(0,600))}
async function capture(page,name){try{await page.screenshot({path:path.join(ROOT,name+'.png'),timeout:12000})}catch(e){warn(name,'screenshot-failed',{error:e.message.slice(0,160)})}}
async function measure(page){
return await page.evaluate(()=>{
 const ids=['#v3Hero','#v3List','#v3Quick','#v3Glass','.v3-cred'];
 const b=Object.fromEntries(ids.map(id=>{const el=document.querySelector(id);if(!el)return[id,null];const r=el.getBoundingClientRect(),css=getComputedStyle(el);return[id,{x:r.x,y:r.y,w:r.width,h:r.height,bottom:r.bottom,display:css.display,opacity:css.opacity}]}));
 const buttons=[...document.querySelectorAll('#v3 button')].filter(el=>{const s=getComputedStyle(el);return s.display!=='none'&&s.visibility!=='hidden'&&el.getClientRects().length}).map(el=>{const r=el.getBoundingClientRect();return{id:el.id,label:(el.getAttribute('aria-label')||el.textContent||'').trim().slice(0,35),width:r.width,height:r.height}});
 return {w:innerWidth,h:innerHeight,scrollWidth:document.documentElement.scrollWidth,selected:window.currentDateKey,status:window.MISSAL_STATUS?.availableThrough,
  entries:Object.keys(window.MISSAL_DATA||{}).length,quick:[...document.querySelectorAll('#v3Quick b')].map(x=>x.textContent.trim()),
  source:document.getElementById('sourceStatusText')?.textContent.trim(),tapes:document.querySelectorAll('#v3List .v3-r').length,
  celebration:document.querySelector('#v3Title')?.textContent.trim(),buttons,boxes:b};
});
}
async function run(c){
const row={name:c.name,errors:[],snapshots:{}};screenData.push(row);
const browser=await(c.engine==='webkit'&&process.env.AUDIT_CHROMIUM_ONLY!=='1'?webkit:chromium).launch({headless:true});
const ctx=await browser.newContext({viewport:{width:c.width,height:c.height},isMobile:c.mobile,hasTouch:c.mobile,deviceScaleFactor:1,
 timezoneId:'America/Sao_Paulo',locale:'pt-BR',serviceWorkers:'block',acceptDownloads:true,
 ...(c.engine==='webkit'?{userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1'}:{})});
const page=await ctx.newPage();page.setDefaultTimeout(8500);
page.on('pageerror',e=>{if(!/cloudflareinsights\.com|cdn-cgi\/rum/i.test(e.message))row.errors.push(e.message)});
try{
 const r=await page.goto(origin,{waitUntil:'domcontentloaded',timeout:30000});
 test(c.name,'public-http-200',r?.status()===200,{code:r?.status()});
 await page.waitForTimeout(600);
 row.snapshots.start=await measure(page);
 await capture(page,c.name+'-home');
 const s=row.snapshots.start;
 const expectedSelection=await page.evaluate(()=>{
   const available=getVisibleDates();
   const current=brasiliaTodayKey();
   return available.includes(current)?current:(available.filter(k=>k<=current).at(-1)||available[0]||current);
 });
 test(c.name,'live-date-matches-brasilia-release',s.selected===expectedSelection,{selected:s.selected,expected:expectedSelection,today,status:s.status});
 // O site troca de dia à meia-noite: o dia de hoje precisa estar liberado e aberto.
 test(c.name,'today-released-after-midnight',String(s.status||'')>=today&&s.selected===today,{status:s.status,selected:s.selected,today});
 test(c.name,'five-tapes-and-quick-pages',s.tapes===5&&s.quick.length===5,{tapes:s.tapes,quick:s.quick});
 // Um botão de página por fita (Prefácio e Oração Eucarística podem cair na mesma página).
 const expectedPages=await page.evaluate(()=>(getDisplayEntry(window.currentDateKey)?.tapes||[]).map(t=>String(t.page)));
 const digits=v=>String(v).replace(/[^0-9?]/g,'');
 test(c.name,'quick-pages-match-current-entry',s.quick.length===expectedPages.length&&s.quick.every((q,i)=>digits(q)===digits(expectedPages[i])),{quick:s.quick,expectedPages});
 test(c.name,'no-horizontal-overflow',s.scrollWidth<=c.width+1,{scrollWidth:s.scrollWidth,width:c.width});
 const hero=s.boxes['#v3Hero'];
 test(c.name,'hero-visible',!!hero&&Number(hero.opacity)>0.95&&hero.w>0&&hero.h>100,hero);
 test(c.name,'no-unhandled-js-errors',row.errors.length===0,{errors:row.errors});
 const nav=s.boxes['#v3Glass'];
 if(c.width<900)test(c.name,'mobile-nav-inside-screen',nav?.display!=='none'&&nav?.bottom<=c.height+2&&nav?.y>=0,nav);
 const tiny=s.buttons.filter(b=>b.height<36 || b.width<25);
 if(tiny.length)warn(c.name,'small-touch-targets',{tiny:tiny.slice(0,8),count:tiny.length});
 await page.locator('#v3MonthBtn').click();
 await page.waitForTimeout(650);
 const cm=await page.locator('#v3CalSheet').evaluate(el=>{const r=el.getBoundingClientRect();return{hidden:!el.classList.contains('open'),inside:el.contains(document.activeElement),x:r.x,y:r.y,right:r.right,bottom:r.bottom,overflow:el.scrollWidth-el.clientWidth,active:document.activeElement?.id,modal:el.getAttribute('aria-modal')}});
 test(c.name,'calendar-within-viewport',!cm.hidden&&cm.x>=-2&&cm.y>=-2&&cm.right<=c.width+2&&cm.bottom<=c.height+2&&cm.overflow<=3,cm);
 await capture(page,c.name+'-calendar');
 test(c.name,'calendar-focus-in-dialog',cm.inside&&cm.modal==='true',cm);
 await page.keyboard.press('Escape');
 test(c.name,'calendar-escape-returns-focus',await page.evaluate(()=>!document.getElementById('v3CalSheet').classList.contains('open')&&document.activeElement?.id==='v3MonthBtn'));
 // Share image from current date and rich-text date.
 if(['iphone','android-regular','desktop'].includes(c.name)){
   for(const d of [s.selected,'2026-10-11','2026-12-25']){
    const b=await page.evaluate(async k=>{render(k);const blob=await buildShareImageBlob();if(!blob)throw Error('image empty');return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(String(r.result).split(',')[1]);r.onerror=reject;r.readAsDataURL(blob)})},d);
    const f=path.join(ROOT,c.name+'-share-'+d+'.png');fs.writeFileSync(f,Buffer.from(b,'base64'));
    test(c.name,'share-png-'+d,fs.statSync(f).size>15000,{size:fs.statSync(f).size});
   }
   await page.evaluate(()=>render(brasiliaTodayKey()));
 }
 const wide=c.width>=900;
 await page.locator(wide?'[data-v3-act="more"]:visible':'.v3-gt[data-v3-tab="more"]').first().click();
 await page.waitForTimeout(650);
 test(c.name,'more-menu-opens',await page.locator('#v3MoreSheet').evaluate(e=>e.classList.contains('open')));
 await capture(page,c.name+'-more');
 await page.keyboard.press('Escape');
 await page.locator(wide?'#v3DeskCel':'.v3-gt[data-v3-tab="cel"]').click();
 await page.waitForTimeout(350);
 test(c.name,'celebration-mode',await page.evaluate(()=>document.body.classList.contains('v3-cel')&&document.querySelectorAll('#v3Cards .v3-f').length===5&&!document.getElementById('v3Cel').hidden));
 await capture(page,c.name+'-celebration');
 await page.locator(wide?'#v3DeskCel':'.v3-gt[data-v3-tab="home"]').click();
 test(c.name,'celebration-mode-exits',await page.evaluate(()=>!document.body.classList.contains('v3-cel')));
 const leaflet=await page.evaluate(()=>getDominicalLeafletUrl());
 test(c.name,'leaflet-direct-pdf',/^https:\/\/.+\.pdf(?:\?|#|$)/.test(leaflet),{url:leaflet});
 if(c.name==='desktop'&&leaflet&&!process.env.AUDIT_SKIP_PDF){
  // No computador o folheto abre o PDF oficial da Arquidiocese em outra aba.
  // A aba nova pode baixar o PDF em vez de mostrá-lo (navegador sem
  // visualizador); por isso confere o endereço pedido, não o da aba.
  let pdfReq='';
  const onReq=r=>{if(!pdfReq&&/\.pdf(?:[?#]|$)/i.test(r.url()))pdfReq=r.url()};
  page.context().on('request',onReq);
  const [pop]=await Promise.all([
   page.context().waitForEvent('page',{timeout:15000}).catch(()=>null),
   page.locator('[data-v3-act="leaflet"]:visible').first().click()
  ]);
  for(let i=0;i<30&&!pdfReq;i++)await page.waitForTimeout(500);
  page.context().off('request',onReq);
  const readerHidden=await page.evaluate(()=>document.getElementById('leafletReader').hidden);
  test(c.name,'leaflet-opens-official-tab',!!pop&&pdfReq===leaflet&&readerHidden,{pdfReq,leaflet,readerHidden,newTab:!!pop});
  if(pop)await pop.close().catch(()=>{});
 }
 }catch(e){test(c.name,'test-complete',false,{error:String(e.stack||e).slice(0,650)})}
 finally{await ctx.close();await browser.close()}
}
(async()=>{
 for(const c of configs)await run(c);
 const browser=await chromium.launch();
 const ctx=await browser.newContext({serviceWorkers:'block'});
 for(const name of ['index.html','data.js','status.js','sw.js','manifest.webmanifest','Missal-Diario-Standalone.html']){
  try{const res=await ctx.request.get(origin+name,{timeout:22000,failOnStatusCode:false});test('public-assets',name+'-http-200',res.status()===200,{code:res.status(),bytes:(await res.body()).length})}
  catch(e){test('public-assets',name+'-http-200',false,{error:String(e).slice(0,250)})}
 }
 // Endereço errado: a página do site em português, com o botão que leva ao dia de hoje (a do GitHub é em inglês e sem saída).
 // Só no site público; espera alguns minutos porque esta auditoria pode começar junto com a publicação.
 if(!/localhost|127\.0\.0\.1/.test(origin)){
  let got={};
  for(let i=0;i<10;i++){try{const res=await ctx.request.get(origin+'endereco-que-nao-existe/teste',{timeout:22000,failOnStatusCode:false}),h=await res.text();
    got={code:res.status(),nossa:h.includes('Página não encontrada')&&h.includes('<a href="/">')}}catch(e){got={error:String(e).slice(0,250)}}
   if(got.nossa)break;await new Promise(r=>setTimeout(r,20000));}
  test('public-assets','wrong-address-shows-our-page',got.code===404&&got.nossa,got);
 }
 await ctx.close();await browser.close();
 const report={time:new Date().toISOString(),checks,fails,warnings,screenData};
 fs.writeFileSync(path.join(ROOT,'relatorio-site-15-10-2026.json'),JSON.stringify(report,null,2));
 console.log('TODAY_AUDIT_END '+JSON.stringify({checks:checks.length,failures:fails.length,warnings:warnings.length,failed:fails.map(x=>x.scope+' '+x.name)}));
 process.exitCode=fails.length?1:0;
})();