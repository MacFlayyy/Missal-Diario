// Chrome, Firefox e Safari (WebKit): o site mostra o mesmo, sem erro, sem passar da borda, com calendário, imagem e impressão certos?
// Uso: navegadores.cjs [motores, ex.: chromium,webkit]
const {pw, ORIGEM} = require('./comum.cjs');
(async () => {
  const origin = ORIGEM, engines = (process.argv[2] || 'chromium,firefox,webkit').split(','); const all = {}; let bad = 0;
  const ok = (n, c, d) => { if (!c) bad++; console.log((c ? 'OK    ' : 'PROBLEMA: ') + n + (c ? '' : ' :: ' + String(d).slice(0, 900))); };
  for (const eng of engines) {
    const b = await pw[eng].launch();
    for (const [w, h] of [[360, 740], [390, 844], [768, 1024], [1366, 768]]) {
      const phone = w < 700, opt = {viewport: {width: w, height: h}, timezoneId: 'America/Sao_Paulo', locale: 'pt-BR', serviceWorkers: 'block'};
      if (phone && eng !== 'firefox') Object.assign(opt, {isMobile: true, hasTouch: true}); if (phone && eng === 'firefox') opt.hasTouch = true;
      const ctx = await b.newContext(opt); await ctx.route(/cloudflareinsights/, r => r.abort());
      const p = await ctx.newPage(), errs = []; p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/cloudflare|Failed to load resource|NetworkError|beacon/i.test(m.text())) errs.push('console: ' + m.text()); });
      await p.goto(origin, {waitUntil: 'load'}); await p.waitForTimeout(4300);
      const r = await p.evaluate(async () => {
        const wait = ms => new Promise(r => setTimeout(r, ms)), out = {txt: {}, over: [], small: []}, W = () => document.documentElement.clientWidth;
        const keys = Object.keys(MISSAL_DATA).sort().filter((k, i) => i % 9 === 0 || /-(12-2[4-6]|11-0[12]|10-12|12-08|01-01)$/.test(k));
        for (const v of ['home', 'cel']) { v3SetView(v); for (const k of keys) { render(k); await new Promise(r => requestAnimationFrame(r));
          out.txt[v + k] = document.getElementById(v === 'cel' ? 'v3Cel' : 'v3Home').innerText.replace(/\s+/g, ' ').trim() + '|' + document.getElementById('v3Hero').innerText.replace(/\s+/g, ' ').trim();
          if (document.documentElement.scrollWidth > innerWidth + 1) out.over.push(v + k + ' ' + document.documentElement.scrollWidth); } }
        v3SetView('home'); render(keys[keys.length - 5]); await wait(350);
        const box = s => { const e = document.querySelector(s); if (!e) return null; const q = e.getBoundingClientRect(); return [Math.round(q.left), Math.round(q.width), Math.round(q.height)]; };
        out.boxes = {hero: box('#v3Hero'), list: box('#v3List'), quick: box('#v3Quick'), week: box('#v3Week')};
        out.fonts = document.fonts ? [...document.fonts].filter(f => f.status === 'loaded').length : -1;
        // folhas: calendário, mais e Missas votivas
        const sheet = async (open, id) => { open(); await wait(600); const e = document.getElementById(id), q = e.getBoundingClientRect(); const res = {open: e.classList.contains('open'), inside: q.left >= -1 && q.right <= W() + 1 && q.top >= -1 && q.bottom <= innerHeight + 1, items: e.querySelectorAll('button').length, over: e.scrollWidth > e.clientWidth + 1};
          document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); await wait(450); res.closed = !e.classList.contains('open'); return res; };
        out.cal = await sheet(() => document.getElementById('v3MonthBtn').click(), 'v3CalSheet');
        const act = n => document.querySelector('[data-v3-act="' + n + '"],[data-act="' + n + '"]');
        out.acts = [...document.querySelectorAll('#v3 [data-v3-act],#v3 [data-act]')].map(e => e.dataset.v3Act || e.dataset.act).slice(0, 20);
        try { const bl = await buildShareImageBlob(); const im = await createImageBitmap(bl); out.img = [im.width, im.height, bl.size > 60000]; } catch (e) { out.img = 'erro ' + e.message; }
        out.copy = buildDetailedCopyText().length;
        window.scrollTo({top: 600, behavior: 'instant'}); await wait(80); out.scroll = scrollY > 100; return out;
      });
      await p.emulateMedia({media: 'print'}); await p.waitForTimeout(150);
      const pr = await p.evaluate(() => ({w: document.documentElement.scrollWidth <= innerWidth + 1, t: document.body.innerText.length})); await p.emulateMedia({media: 'screen'});
      all[eng + w] = r; const tag = eng + ' ' + w + ': ';
      ok(tag + 'sem erro de JavaScript', errs.length === 0, errs.join(' | ')); ok(tag + 'nada passa da borda', r.over.length === 0, r.over.slice(0, 5));
      ok(tag + 'calendário abre inteiro na tela e fecha', r.cal.open && r.cal.inside && r.cal.closed && r.cal.items > 20 && !r.cal.over, JSON.stringify(r.cal));
      ok(tag + 'imagem para compartilhar', Array.isArray(r.img) && r.img[0] === 1080 && r.img[2], JSON.stringify(r.img)); ok(tag + 'letras do site carregadas', r.fonts > 0, r.fonts); ok(tag + 'rola a página', r.scroll, r.scroll);
      ok(tag + 'impressão', pr.w && pr.t > 200, JSON.stringify(pr));
      const ref = all[engines[0] + w]; if (ref !== r) { const junto = t => String(t).replace(/\s+/g, ''), dif = Object.keys(ref.txt).filter(k => junto(ref.txt[k]) !== junto(r.txt[k]));   /* o Safari 27 não conta o espaço no fim da linha */ const onde = k => { const x = ref.txt[k], y = r.txt[k]; let i = 0; while (x[i] === y[i]) i++; return `${k}: «${x.slice(Math.max(0, i - 40), i + 40)}» × «${y.slice(Math.max(0, i - 40), i + 40)}»`; };
        ok(tag + 'mesmos textos do ' + engines[0], dif.length === 0, dif.length + ' telas; ' + dif.slice(0, 4).map(onde).join(' | '));
        const d = Object.keys(ref.boxes).filter(k => ref.boxes[k] && r.boxes[k] && (Math.abs(ref.boxes[k][1] - r.boxes[k][1]) > 6 || Math.abs(ref.boxes[k][2] - r.boxes[k][2]) > ref.boxes[k][2] * .12 + 8)); ok(tag + 'mesmas medidas do ' + engines[0], d.length === 0, JSON.stringify([d, ref.boxes, r.boxes])); }
      if (w === 390) console.log('INFO', tag, JSON.stringify({img: r.img, fontes: r.fonts, copia: r.copy, acts: r.acts, boxes: r.boxes}));
      await ctx.close();
    }
    await b.close();
  }
  console.log(`FIM navegadores: ${bad} problema(s)`); process.exit(0);
})().catch(e => { console.log('A ANÁLISE PAROU: ' + (e && e.stack || e)); process.exit(0); });
