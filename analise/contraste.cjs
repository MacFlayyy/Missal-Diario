// Contraste de cada texto visível contra o fundo realmente pintado (lê os pontos da tela), nas duas cores de tema e em todas as janelas.
const {pw:{chromium},ORIGEM:ORIGIN}=require('./comum.cjs');
const lum=([r,g,b])=>{const f=v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)};return .2126*f(r)+.7152*f(g)+.0722*f(b)};
const ratio=(a,b)=>{const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
(async()=>{
 const b=await chromium.launch(); const dec=await (await b.newContext()).newPage(); await dec.setContent('<canvas id=c></canvas>');
 const seen=new Map(); let medidos=0;
 for(const theme of ['claro','escuro']) for(const vp of [{width:390,height:844},{width:1280,height:900}]){
  const ctx=await b.newContext({viewport:vp,timezoneId:'America/Sao_Paulo',serviceWorkers:'block',reducedMotion:'reduce',isMobile:vp.width<700,hasTouch:vp.width<700});
  await ctx.route('**/cloudflareinsights.com/**',r=>r.abort());
  const p=await ctx.newPage(); await p.goto(ORIGIN+'index.html',{waitUntil:'load'}); await p.evaluate(t=>window.setMissalTheme&&setMissalTheme(t),theme); await p.waitForTimeout(500);
  const measure=async(label)=>{
    const total=await p.evaluate(()=>{const s=document.querySelector('.v3-sheet.open');return s?s.scrollHeight:document.documentElement.scrollHeight});
    const step=vp.height-160;
    for(let y=0;y<Math.min(total,12000);y+=step){
      await p.evaluate(y=>{const s=document.querySelector('.v3-sheet.open');if(s)s.scrollTop=y;else scrollTo(0,y)},y); await p.waitForTimeout(60);
      const els=await p.evaluate(()=>{const out=[];const w=document.createTreeWalker(document.getElementById('v3')||document.body,NodeFilter.SHOW_TEXT);
       while(w.nextNode()){const n=w.currentNode;if(!n.nodeValue.trim())continue;const e=n.parentElement,cs=getComputedStyle(e);if(cs.visibility==='hidden'||cs.display==='none')continue;
        const r=document.createRange();r.selectNodeContents(n);
        for(const q of r.getClientRects()){if(q.width<4||q.height<6||q.top<0||q.bottom>innerHeight||q.left<0||q.right>innerWidth)continue;
         // (Só o que está inteiro à vista: o centro e as quatro pontas. E o texto que fica por baixo da pastilha branca do dia escolhido ninguém vê: o de cima é outro.)
         const livre=(x,y)=>{const h=document.elementFromPoint(x,y);return h&&(h===e||e.contains(h)||h.contains(e))&&!h.closest('.v3-glass,.v3-shh,.v3-rib')===!e.closest('.v3-glass,.v3-shh,.v3-rib')};
         if(e.closest('#v3Week button[aria-pressed="true"]')||![[.5,.5],[.02,.1],[.98,.1],[.02,.9],[.98,.9]].every(([a,b])=>livre(q.left+q.width*a,q.top+q.height*b)))continue;
         let op=1;for(let a=e;a;a=a.parentElement)op*=Number(getComputedStyle(a).opacity);if(op<.05)break;
         out.push({t:n.nodeValue.trim().slice(0,38),x:q.left,y:q.top,w:q.width,h:q.height,color:(e instanceof SVGElement?cs.fill:cs.color),size:parseFloat(cs.fontSize)*(e instanceof SVGElement?e.getScreenCTM().a:1),weight:+cs.fontWeight,op,cls:(e.id?'#'+e.id:'')+' '+(typeof e.className==='string'?e.className:'')+' <'+e.tagName.toLowerCase()+'> em '+((e.parentElement||{}).className||''),dis:!!e.closest('[disabled],span.v3-cd')||(e.closest('.v3-qrcard')&&e.textContent==='Missal Diário')   /* assinatura do cartão do Pix */});break;}}
       return out;});
      const st=await p.addStyleTag({content:'#v3 *,#v3 *::before,#v3 *::after{color:transparent!important;-webkit-text-fill-color:transparent!important;-webkit-text-stroke-color:transparent!important;text-shadow:none!important}#v3 svg text{fill:transparent!important}'});
      const png=(await p.screenshot()).toString('base64'); await st.evaluate(e=>e.remove());
      const px=await dec.evaluate(async({png,els})=>{const i=new Image();i.src='data:image/png;base64,'+png;await i.decode();const c=document.getElementById('c');c.width=i.width;c.height=i.height;const g=c.getContext('2d',{willReadFrequently:true});g.drawImage(i,0,0);
        return els.map(e=>{const d=g.getImageData(Math.max(0,Math.floor(e.x)),Math.max(0,Math.floor(e.y)),Math.max(1,Math.floor(e.w)),Math.max(1,Math.floor(e.h))).data;const out=[];const k=Math.max(1,Math.floor(d.length/4/120));for(let j=0;j<d.length/4;j+=k)out.push([d[j*4],d[j*4+1],d[j*4+2]]);return out;});},{png,els});
      els.forEach((e,i)=>{const m=e.color.match(/[\d.]+/g).map(Number),al=(m[3]===undefined?1:m[3])*e.op;
        const rs=px[i].map(bg=>ratio(bg.map((v,k)=>m[k]*al+v*(1-al)),bg)).sort((a,b)=>a-b); medidos++;
        const med=rs[Math.floor(rs.length/2)],low=rs[Math.floor(rs.length*.1)],min=(e.size>=24||(e.size>=18.66&&e.weight>=700))?3:4.5;
        if(low<min&&!e.dis){const key=theme+'|'+(vp.width<700?'cel':'pc')+'|'+e.cls+'|'+e.color;const o=seen.get(key);if(!o||low<o.low)seen.set(key,{low:+low.toFixed(2),med:+med.toFixed(2),min,size:e.size,weight:e.weight,t:e.t,label});}});
      if(y+vp.height>=total)break;
    }
    await p.evaluate(()=>scrollTo(0,0));
  };
  await measure('início');
  await p.evaluate(()=>{const k=Object.keys(MISSAL_DATA).find(k=>k.endsWith('-12-24'));if(k)render(k)}); await p.waitForTimeout(150); await measure('24/12');
  await p.evaluate(()=>v3SetView('cel')); await p.waitForTimeout(200); await measure('celebração');
  await p.evaluate(()=>{v3SetView('home');render(getVisibleDates().slice(-1)[0]);const b=document.getElementById('v3TodayPending');b.hidden=false;b.querySelector('p').textContent='A atualização de hoje ainda não chegou.';const n=document.getElementById('v3SundayNote');n.hidden=false;}); await p.waitForTimeout(150); await measure('avisos');
  await p.evaluate(()=>document.getElementById('v3MonthBtn').click()); await p.waitForTimeout(500); await measure('calendário'); await p.keyboard.press('Escape'); await p.waitForTimeout(400);
  await p.evaluate(()=>[...document.querySelectorAll('[data-v3-act="more"],.v3-gt[data-v3-tab="more"]')].find(e=>e.offsetParent!==null).click()); await p.waitForTimeout(500); await measure('mais');
  await p.evaluate(()=>document.querySelector('#v3MoreSheet [data-v3-act="votive"]').click()); await p.waitForTimeout(600);
  await p.evaluate(()=>{const d=document.querySelectorAll('#v3VotList details');[0,1,30,40,80].forEach(i=>d[i]&&(d[i].open=true));}); await measure('votivas');
  await ctx.close();
 }
 
 [...seen.entries()].sort((a,b)=>a[1].low-b[1].low).forEach(([k,v])=>console.log('PROBLEMA: contraste',v.low,'/',v.min,'(mediana',v.med+')',k,'|',v.size.toFixed(1)+'px',v.weight,'|',v.label,'|',v.t));
 console.log(`FIM contraste: ${seen.size} problema(s) — ${medidos} textos medidos`); await b.close();
})();
