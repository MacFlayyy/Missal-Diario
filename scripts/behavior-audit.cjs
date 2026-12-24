/* Auditoria de comportamento do Missal Diário (Chromium e WebKit).
   Cobre o que as outras auditorias não cobrem:
   1. Todos os dias do data.js abrem sem erro de JavaScript, sem texto quebrado
      e sem rolagem horizontal, no celular e no computador.
   2. A página não "pula" ao abrir (CLS < 0,05), mesmo com fontes lentas.
   3. A primeira visita não recarrega quando o Service Worker assume.
   4. Offline: a página abre com o dia certo.
   5. Virada da meia-noite: às 23:59 mostra o dia anterior; à 00h libera o dia;
      no sábado à 00h libera o domingo; aberta na véspera, avança à meia-noite.
   7. Sinal fraco: com o site salvo, abre em poucos segundos sem esperar a rede.
   6. Robô atrasado: o dia de hoje, já preparado com antecedência, aparece assim
      mesmo, com o aviso; se nem os dados do dia existem, abre na última data
      conferida e avisa.
   8. Zoom do celular (150% e 200% deixam a tela com 260 e 195 px): nada sai
      para o lado, nem nas janelas do calendário, de Mais e das Missas votivas.
   9. Versão nova publicada: quem está usando não perde o dia, a tela nem a altura
      em que estava; no modo Celebração nada recarrega (nem na virada do dia, como
      na Missa da Noite de Natal), e quem acabou de abrir não recarrega à toa.
  10. Site que não consegue abrir (navegador antigo demais, cópia salva pela metade):
      explica e oferece "Tentar de novo", em vez de ficar em "Carregando" para sempre.
      Se foram só as marcações que não baixaram, a página reabre sozinha quando elas respondem.
  11. Cada botão, com o toque de verdade: Copiar, Gerar imagem (também com sinal fraco
      ou se o celular recusar o compartilhamento), Compartilhar, Instalar, chave Pix,
      calendário (meses, escolher dia, "Ir para hoje") e Missas votivas.
  12. Navegador que escurece os sites à força ("Escurecer sites" do Chrome no Android, modo
      escuro do Samsung Internet): o branco litúrgico continua branco na fitinha e nas bolinhas.
  13. Site aberto dentro do Instagram, do Facebook etc.: Gerar imagem e Instalar dizem o que fazer.
  14. Em todos os dias, o texto copiado e a imagem trazem o que a tela mostra.
  15. Com "Reduzir movimento" ligado no aparelho, a página aparece de uma vez.
  16. Com o site salvo: servidor fora do ar, um arquivo que falha ou aparelho sem espaço não
      escondem o site nem prendem a pessoa numa versão antiga.
  17. Celular deitado: a barra de baixo não esconde botão nenhum, e os nomes dela dão para ler.
  18. Impressão: a data por extenso, o nome livre da fitinha e as marcações em uma folha.
  20. Barra de baixo: os nomes dos botões dão para ler em qualquer altura da página, nos dois temas.
  19. iPhone que volta de outro site sem avisar os quadros da tela: tudo continua respondendo ao toque.
  20. App instalado no iPhone e no iPad: relógio e bateria legíveis por cima da página, e a câmera não cobre botões.
  21. iPhone antigo (iOS até 14.4), que não separa com "gap" os itens em linha: tudo no mesmo lugar.
  22. Folheto sem internet: explica, em vez de abrir a tela de erro do navegador; o segundo toque tenta assim mesmo.
   Sai com código 1 se qualquer verificação falhar. */
// Permite simular rede lenta também nas buscas feitas pelo Service Worker.
process.env.PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS = '1';
const {chromium, webkit} = require('playwright');
const ORIGIN = process.env.AUDIT_ORIGIN || 'http://127.0.0.1:8765/';
const URL = ORIGIN + 'index.html';
const onlyChromium = process.env.AUDIT_CHROMIUM_ONLY === '1';
const PIX_KEY = '0173246c-3438-4607-9bba-a1109f9501c3', PIX_QR = '42b66f5d01a0ec8a75309ed5c6be7cb439baaf0d17c4671f72fa92321026b02d';
let failures = 0, total = 0;
const ok = (name, cond, extra = '') => {
  total++; if (!cond) failures++;
  console.log((cond ? 'OK    ' : 'FALHA ') + name + (extra && !cond ? ' :: ' + extra : ''));
};
const blockBeacon = ctx => ctx.route(/cloudflareinsights\.com/, r => r.abort());

async function allDays(browserType, label, viewport) {
  const b = await browserType.launch();
  const ctx = await b.newContext({viewport, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block', reducedMotion: 'reduce'});
  await blockBeacon(ctx);
  const page = await ctx.newPage(); const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(URL, {waitUntil: 'load'});
  const res = await page.evaluate(async () => {
    const bad = [];
    const keys = Object.keys(window.MISSAL_DATA).sort();
    for (const k of keys) {
      render(k);
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      const v3 = document.getElementById('v3');
      const txt = v3.innerText;
      const e = getDisplayEntry(k);
      if (/\bundefined\b|\bnull\b|NaN|\[object/.test(txt)) bad.push(k + ' texto quebrado');
      if (document.getElementById('v3Title').textContent.trim() !== e.celebration) bad.push(k + ' título diferente');
      if (document.querySelectorAll('#v3List .v3-r').length !== 5) bad.push(k + ' fitas ≠ 5');
      if (document.documentElement.scrollWidth > innerWidth + 1) bad.push(k + ' rolagem horizontal');
      const MESES = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
      const mon = ((document.getElementById('v3MonthLabel') || {}).textContent || '').toLowerCase();
      if (!mon.includes(MESES[+k.slice(5, 7) - 1])) bad.push(k + ' mês errado no botão: ' + mon);
      const marcados = [...document.querySelectorAll('#v3Week button[aria-pressed="true"]')].map(b => b.dataset.date);
      if (marcados.length !== 1 || marcados[0] !== k) bad.push(k + ' destaque da semana: ' + marcados);
      for (const w of document.querySelectorAll('#v3Week button')) if (!window.MISSAL_DATA[w.dataset.date] && !w.disabled) bad.push(k + ' dia sem dados clicável ' + w.dataset.date);
      // "Terça-feira • 17/11/2026" nunca pode quebrar no meio (ex.: "Terça-" / "feira").
      window.v3SetView && window.v3SetView('cel');
      await new Promise(r => requestAnimationFrame(r));
      const nw = document.querySelector('#v3Kick .v3-nw'), linhas = document.createRange();
      if (nw) linhas.selectNodeContents(nw);
      if (!nw || linhas.getClientRects().length !== 1) bad.push(k + ' dia da semana quebrado no cabeçalho');
      window.v3SetView && window.v3SetView('home');
    }
    return {n: keys.length, bad};
  });
  ok(`${label} ${viewport.width}px: ${res.n} dias sem erro`, res.bad.length === 0 && errors.length === 0,
     JSON.stringify(res.bad.slice(0, 6)) + ' ' + errors.slice(0, 3).join(' | '));
  await b.close();
}

async function phoneZoom(browserType, label) {
  for (const width of [195, 260, 320]) {
    const b = await browserType.launch();
    const ctx = await b.newContext({viewport: {width, height: Math.round(width * 2.1)}, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block', reducedMotion: 'reduce'});
    await blockBeacon(ctx);
    const page = await ctx.newPage();
    await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(400);
    const res = await page.evaluate(async () => {
      const bad = [], W = document.documentElement.clientWidth;
      const wait = ms => new Promise(r => setTimeout(r, ms));
      const check = (name, root) => {
        if (document.documentElement.scrollWidth > W + 1) bad.push(name + ': rolagem lateral de ' + (document.documentElement.scrollWidth - W) + ' px');
        for (const e of root.querySelectorAll('h2,h3,p,b,small,button,a,svg.v3-qr,.v3-num')) {
          const q = e.getBoundingClientRect();
          if (q.width && !e.closest('.v3-sr') && (root.classList.contains('v3-sheet') || !e.closest('.v3-sheet')) && (q.right > W + 1 || q.left < -1)) {
            bad.push(name + ': "' + e.textContent.trim().slice(0, 24) + '" passa da tela'); break; }
        }
      };
      const main = document.getElementById('v3');
      // Os dias com mais números na mesma fita são os mais largos.
      const longest = Object.keys(window.MISSAL_DATA).sort((a, b) => window.MISSAL_DATA[b].quick.length - window.MISSAL_DATA[a].quick.length).slice(0, 4);
      for (const k of longest) for (const v of ['home', 'cel']) { render(k); v3SetView(v); await wait(60); check(k + ' ' + v, main); }
      v3SetView('home');
      const open = {v3CalSheet: '#v3MonthBtn', v3MoreSheet: '.v3-gt[data-v3-tab="more"]', v3VotSheet: '#v3MoreSheet [data-v3-act="votive"]'};
      for (const id in open) { document.querySelector(open[id]).click(); await wait(450);
        if (id === 'v3VotSheet') document.querySelectorAll('#v3VotList details').forEach(d => { d.open = true; });
        check(id, document.getElementById(id));
        if (id === 'v3CalSheet') { document.querySelector('#v3CalSheet [data-v3-close]').click(); await wait(450); } }
      return bad;
    });
    ok(`${label} ${width}px (zoom do celular): nada sai para o lado`, res.length === 0, JSON.stringify(res.slice(0, 5)));
    await b.close();
  }
}

async function layoutShift(browserType, label, viewport) {
  const b = await browserType.launch();
  const ctx = await b.newContext({viewport, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'});
  await blockBeacon(ctx);
  await ctx.route('**/fonts.gstatic.com/**', async r => { await new Promise(s => setTimeout(s, 1200)); r.continue(); });
  await ctx.addInitScript(() => { window.__cls = 0; try { new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({type: 'layout-shift', buffered: true}); } catch (e) { window.__cls = -1; } });
  const page = await ctx.newPage();
  await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(2500);
  const cls = await page.evaluate(() => window.__cls);
  if (cls >= 0) ok(`${label} ${viewport.width}px: página não pula ao abrir (CLS ${cls.toFixed(3)})`, cls < 0.05, String(cls));
  await b.close();
}

async function serviceWorker() {
  const b = await chromium.launch();
  const ctx = await b.newContext({timezoneId: 'America/Sao_Paulo'});
  await blockBeacon(ctx);
  const page = await ctx.newPage(); let navs = 0;
  page.on('framenavigated', f => { if (f === page.mainFrame()) navs++; });
  await page.goto(URL); await page.waitForTimeout(5000);
  const controlled = await page.evaluate(() => !!navigator.serviceWorker.controller);
  ok('primeira visita não recarrega a página', navs === 1, 'navegações: ' + navs);
  ok('Service Worker assume a página', controlled);
  await ctx.setOffline(true); await page.reload(); await page.waitForTimeout(1500);
  const title = await page.evaluate(() => (document.getElementById('v3Title') || {}).textContent || '');
  ok('offline: abre com o dia', title.trim().length > 3 && !/carregando/i.test(title), title);
  await b.close();
}

async function savedCopyBeatsErrors() {
  // Com o site salvo no aparelho, um problema no servidor (GitHub fora do ar, um arquivo que falha) não pode
  // aparecer para a pessoa: vale a cópia salva. Antes, a página de erro do servidor tomava o lugar do site.
  const b = await chromium.launch();
  for (const [name, broken, sick] of [
    ['servidor fora do ar (503)', () => true, null],
    ['só as marcações falham (500)', u => /data\.js/.test(u), null],
    ['aparelho sem espaço, versão nova do sw.js', () => false, 'const cheio=async()=>{throw new DOMException("sem espaço","QuotaExceededError");};Cache.prototype.put=cheio;Cache.prototype.addAll=cheio;']]) {
    const ctx = await b.newContext({viewport: {width: 390, height: 844}, timezoneId: 'America/Sao_Paulo'}); await blockBeacon(ctx);
    let on = false, newer = false;
    await ctx.route(ORIGIN + '**', async r => {
      const u = r.request().url();
      if (on && broken(u)) return r.fulfill({status: 503, contentType: 'text/html', body: '<title>Erro</title><h1>Serviço indisponível</h1>'});
      if (newer && /sw\.js/.test(u)) { const f = await r.fetch(); return r.fulfill({response: f, body: sick + (await f.text()).replace(/(missal-diario-)[^"]+/, '$1nova')}); }
      if (newer && (/index\.html/.test(u) || u === ORIGIN)) { const f = await r.fetch(); return r.fulfill({response: f, body: (await f.text()).replace('<title>', '<title>NOVA ')}); }
      return r.continue().catch(() => {});
    });
    const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(2500); await page.reload({waitUntil: 'load'}); await page.waitForTimeout(800);
    if (sick) {   // o espaço acaba com o site já salvo, sai uma página nova e depois um sw.js novo
      newer = true; await ctx.serviceWorkers()[0].evaluate(code => { (0, eval)(code); }, sick);
      await page.goto(URL, {waitUntil: 'load'}).catch(() => {}); const first = await page.title();
      ok('site salvo: aparelho sem espaço recebe a página nova', first.startsWith('NOVA'), first);
      await page.evaluate(() => navigator.serviceWorker.getRegistration().then(r => r.update())); await page.waitForTimeout(2500);
    } else on = true;
    await page.goto(URL, {waitUntil: 'load'}).catch(() => {}); await page.waitForTimeout(1200);
    const got = await page.evaluate(() => ({aba: document.title, titulo: (document.getElementById('v3Title') || {}).textContent, dias: Object.keys(window.MISSAL_DATA || {}).length}));
    ok(`site salvo: ${name}`, !!got.titulo && got.dias > 30 && !/não carregaram|cadastrada|Carregando/.test(got.titulo) && (!sick || got.aba.startsWith('NOVA')), JSON.stringify(got));
    await ctx.close();
  }
  await b.close();
}

async function release() {
  // Simula a publicação como o robô faz: em cada dia D o status libera D
  // (e, no sábado, marca o domingo como prévia). Assim o teste não depende
  // do status real do dia em que roda.
  const b = await chromium.launch();
  const addDays = (k, n) => { const d = new Date(k + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  const open = async (iso, statusFor) => {
    const ctx = await b.newContext({timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'});
    await blockBeacon(ctx);
    await ctx.route('**/status.js*', r => {
      // Como o robô: o domingo da semana fica marcado como prévia (no sábado
      // sempre; nos outros dias o site só o mostra se o folheto já foi aplicado).
      const wd = new Date(statusFor + 'T12:00:00Z').getUTCDay();
      const body = 'window.MISSAL_STATUS = ' + JSON.stringify({availableThrough: statusFor, timezone: 'America/Sao_Paulo',
        sundayPreview: wd !== 0 ? addDays(statusFor, 7 - wd) : ''}) + ';';
      r.fulfill({status: 200, contentType: 'application/javascript', body});
    });
    const page = await ctx.newPage();
    await page.clock.install({time: new Date(iso)});
    await page.goto(URL, {waitUntil: 'load'}); await page.clock.runFor(1500);
    return {ctx, page};
  };
  // Uma semana com sexta, sábado e domingo cadastrados em data.js.
  const probe = await open(new Date().toISOString(), addDays(new Date().toISOString().slice(0, 10), -1));
  const keys = await probe.page.evaluate(() => Object.keys(window.MISSAL_DATA).sort());
  await probe.ctx.close();
  const fri = keys.find(k => new Date(k + 'T12:00:00Z').getUTCDay() === 5 && keys.includes(addDays(k, 2)) && keys.includes(addDays(k, -1)));
  if (!fri) { ok('virada da meia-noite: semana completa encontrada', false); await b.close(); return; }
  const thu = addDays(fri, -1), sat = addDays(fri, 1), sun = addDays(fri, 2);
  const leafletReady = await (async () => { const {ctx, page} = await open(new Date().toISOString(), fri);
    const r = await page.evaluate(k => sundayLeafletReady(window.MISSAL_DATA[k]), sun); await ctx.close(); return r; })();
  // Domingo com folheto conferido aparece já durante a semana; sem folheto, só no sábado (00h).
  const beforeSat = leafletReady ? sun : null;
  const last = async (iso, statusFor) => { const {ctx, page} = await open(iso, statusFor); const v = await page.evaluate(() => getVisibleDates().slice(-1)[0]); await ctx.close(); return v; };
  // O robô prepara o dia seguinte entre 22h e 23h; o site troca de dia à meia-noite.
  ok(`quinta ${thu} 23:59 mostra até a quinta${leafletReady ? ' (e o domingo com folheto)' : ''}`, await last(thu + 'T23:59:00-03:00', fri) === (beforeSat || thu));
  ok(`sexta ${fri} 00:00 libera a sexta${leafletReady ? ' (e o domingo com folheto)' : ''}`, await last(fri + 'T00:00:30-03:00', fri) === (beforeSat || fri));
  ok(`sexta ${fri} 23:59 mostra até a sexta${leafletReady ? ' (e o domingo com folheto)' : ''}`, await last(fri + 'T23:59:00-03:00', sat) === (beforeSat || fri));
  ok(`sábado ${sat} 00:00 libera o domingo`, await last(sat + 'T00:00:30-03:00', sat) === sun);
  ok(`domingo ${sun} 02:00 continua mostrando o domingo`, await last(sun + 'T02:00:00-03:00', sat) === sun);
  ok(`segunda não aparece antes da hora (domingo ${sun} 13h)`, await last(sun + 'T13:00:00-03:00', addDays(sun, 1)) === sun);
  for (const [label, iso, statusFor] of [['aberta às 23:59:50', thu + 'T23:59:50-03:00', fri], ['aberta na véspera às 22h', thu + 'T22:00:00-03:00', fri]]) {
    const {ctx, page} = await open(iso, statusFor);
    const before = await page.evaluate(() => { window.__paginaAntiga = true; return window.currentDateKey; });
    await page.clock.runFor(label.includes('véspera') ? 2 * 3600e3 + 180e3 : 180e3).catch(() => {});
    // A recarga acontece durante o avanço do relógio; espera a página nova desenhar o dia.
    let after;
    for (let i = 0; i < 40 && !after; i++) {
      await page.waitForLoadState('load').catch(() => {});
      after = await page.evaluate(() => window.__paginaAntiga ? undefined : window.currentDateKey).catch(() => undefined);
      if (!after) await page.clock.runFor(500).catch(() => {});
    }
    ok(`página ${label} avança à meia-noite (${before} → ${after})`, before !== fri && after === fri, after);
    await ctx.close();
  }
  {
    // Meia-noite sem cópia salva: sem internet, ou com o celular dizendo que há internet mas sem o site responder,
    // mostra o dia novo sem recarregar (daria a tela de erro); recarrega quando a conexão volta.
    for (const how of ['sem internet', 'com sinal que não funciona']) {
      const {ctx, page} = await open(thu + 'T23:59:50-03:00', fri); let dead = true;
      if (how !== 'sem internet') await ctx.route('**/*', r => dead ? r.abort() : r.fallback());
      const state = () => page.evaluate(() => [Boolean(window.__paginaAntiga), window.currentDateKey]).catch(() => ['erro']);
      await page.evaluate(() => { window.__paginaAntiga = true; }); if (how === 'sem internet') await ctx.setOffline(true);
      for (let i = 0; i < 6; i++) { await page.clock.runFor(30e3).catch(() => {}); await page.waitForTimeout(60); }
      const off = await state(); let on;
      dead = false; await ctx.setOffline(false);
      for (let i = 0; i < 40; i++) { await page.clock.runFor(5000).catch(() => {}); await page.waitForTimeout(60); await page.waitForLoadState('load').catch(() => {}); on = await state(); if (on[0] === false) break; }
      ok(`meia-noite ${how}: mostra o dia novo e recarrega quando a conexão volta`, off[0] === true && off[1] === fri && on[0] === false && on[1] === fri, JSON.stringify([fri, off, on]));
      await ctx.close();
    }
  }
  await b.close();
}

async function leafletOfSelectedDay() {
  // Ao abrir um domingo anterior pela faixa da semana, o botão Folheto
  // precisa abrir o folheto DAQUELE domingo, não o do próximo.
  const b = await chromium.launch();
  const ctx = await b.newContext({viewport: {width: 1280, height: 800}, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'});
  await blockBeacon(ctx);
  const page = await ctx.newPage();
  await page.goto(URL, {waitUntil: 'load'});
  const res = await page.evaluate(() => {
    const bad = []; let checked = 0;
    const url = d => d && (d.folhetoDesktopUrl || d.folhetoUrl || d.folhetoMobileUrl || '');
    const visible = getVisibleDates();
    for (const k of visible) {
      if (weekdayForKey(k) !== 0 || !url(window.MISSAL_DATA[k]) || k === brasiliaTodayKey()) continue;
      render(k); checked++;
      const got = getDominicalLeafletUrl(); const d = window.MISSAL_DATA[k];
      if (![d.folhetoDesktopUrl, d.folhetoMobileUrl, d.folhetoUrl].includes(got)) bad.push(k + ' → ' + got.slice(-40));
    }
    return {bad, checked};
  });
  ok(`folheto do domingo escolhido (${res.checked} domingos)`, res.checked > 0 && res.bad.length === 0, JSON.stringify(res.bad.slice(0, 4)));
  await b.close();
}

async function copiedText() {
  // Texto do botão "Copiar" de todos os dias: sem lixo, sem frase colada ao título.
  const b = await chromium.launch();
  const page = await b.newPage();
  await page.route(/cloudflareinsights\.com/, r => r.abort());
  await page.goto(URL, {waitUntil: 'load'});
  const bad = await page.evaluate(() => {
    const out = [];
    for (const k of Object.keys(window.MISSAL_DATA).sort()) {
      const text = buildDetailedCopyText(k);
      for (const line of text.split('\n')) {
        const rules = [[/undefined|\bnull\b|NaN|\[object/, 'texto quebrado'], [/\S {2,}\S/, 'espaço duplo'],
          [/\s[,;.](?!\d)|\.\./, 'pontuação'], [/\(sugestão\s*[;,.]|\(sugestão [A-ZÀ-Ú]/, 'sugestão mal formada'],
          [/[”a-zà-ú)] (Indicada|Escolher|Prefácio próprio|Sugestão|Pode-se)/, 'frase colada ao título'], [/—\s*—/, 'traço duplo']];
        for (const [re, name] of rules) if (re.test(line)) out.push(k + ' ' + name + ': ' + line.slice(0, 90));
      }
      if (/Fita 3[^\n]*“([^”]+)”[^\n]*“\1”/.test(text)) out.push(k + ' título repetido na fita 3');
    }
    return out;
  });
  ok(`texto do botão Copiar dos ${'dias'} sem defeitos`, bad.length === 0, JSON.stringify(bad.slice(0, 5)));
  await b.close();
}

async function copyAndImageMatchScreen() {
  // Celebração, cor, grau, títulos e páginas da tela, um por um, no texto copiado e nas palavras desenhadas na imagem.
  const b = await chromium.launch();
  const page = await b.newPage({viewport: {width: 390, height: 844}});
  await page.route(/cloudflareinsights\.com|fonts\.g/, r => r.abort());
  await page.addInitScript(() => { window.DRAWN = []; const f = CanvasRenderingContext2D.prototype.fillText;
    CanvasRenderingContext2D.prototype.fillText = function (t, ...a) { window.DRAWN.push(String(t)); return f.call(this, t, ...a); }; });
  await page.goto(URL, {waitUntil: 'load'});
  const res = await page.evaluate(async () => {
    const bad = [], join = t => String(t || '').replace(/\s+/g, '').toLowerCase(), $ = id => document.getElementById(id); let n = 0;
    for (const k of Object.keys(window.MISSAL_DATA).sort()) for (const choice of k.endsWith('-12-24') ? [null, 'vigil', 'morning'] : [null]) {
      december24Choice = choice; render(k); v3SetView('home'); v3Render(k); n++;
      const quick = [...document.querySelectorAll('#v3Quick b')].map(x => x.textContent), miss = what => bad.push(k + (choice || '') + ' ' + what);
      v3SetView('cel'); v3Render(k);
      const copied = buildDetailedCopyText(), text = join(copied);
      window.DRAWN = []; const image = await buildShareImageBlob(), drawn = join(window.DRAWN.join(' '));
      if (!image || image.size < 50000) miss('imagem vazia');
      // As cores da fitinha e da bolinha da imagem são as da tela (as duas, em 24/12), lidas do próprio desenho.
      const paint = getComputedStyle($('v3Rib')).background, svg = [...paint.matchAll(/%23([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/gi)].map(m => m.slice(1).map(v => parseInt(v, 16)));   // (o branco da tela é um desenho SVG)
      const want = svg.length ? svg : [...paint.matchAll(/rgb\((\d+), (\d+), (\d+)\)/g)].map(m => m.slice(1).map(Number)), paper = Object.assign(document.createElement('canvas'), {width: 1080, height: 320}).getContext('2d', {willReadFrequently: true});
      paper.drawImage(await createImageBitmap(image), 0, 0);
      for (const [what, x, y, color] of [['fitinha', 959, 80, want[0]], ['fitinha, 2ª cor', 997, 80, want[want.length - 1]], ['bolinha', 83, 297, want[0]], ['bolinha, 2ª cor', 97, 297, want[want.length - 1]]]) {
        const got = [...paper.getImageData(x, y, 1, 1).data]; if (!color || color.some((v, i) => Math.abs(v - got[i]) > 3)) miss(`imagem: ${what} ${got.slice(0, 3)} e na tela ${color}`); }
      for (const id of ['v3Title', 'v3Chip', 'v3Grade']) { const v = join($(id).textContent);
        if (!text.includes(v)) miss('copiado sem ' + id); if (id !== 'v3Grade' && !drawn.includes(v)) miss('imagem sem ' + id); }
      const saint = join($('v3SaintName').textContent); if (!$('v3Saint').hidden && saint !== join('Sem memória de santo hoje') && !text.includes(saint)) miss('copiado sem o santo ' + saint);   // (com as devoções do dia)
      for (const q of quick) for (const pg of q.split('/')) if (!drawn.includes(join(pg))) miss('imagem sem a página ' + q);
      document.querySelectorAll('#v3Cards .v3-f').forEach((c, i) => {
        const pg = [...c.querySelector('.v3-num').childNodes].filter(x => x.nodeName !== 'SMALL').map(x => x.textContent).join(' ');
        const m = copied.replace(/\u00a0/g, ' ').match(new RegExp('Fita ' + (i + 1) + ' — (?:pág\\. ([^—]+?) — )?'));
        if (!m || (pg.trim() !== '—' && join(m[1]) !== join(pg))) miss(`fita ${i + 1}: tela ${pg}, copiado ${m && m[1]}`);
        if (!text.includes(join(c.querySelector('h3').textContent))) miss(`copiado sem o título da fita ${i + 1}`); });
    }
    return {n, bad};
  });
  ok(`Copiar e Gerar imagem iguais à tela (${res.n} telas)`, res.bad.length === 0, JSON.stringify(res.bad.slice(0, 6)));
  await b.close();
}

// Cor que a pessoa vê (lida da fotografia da tela, e não do que o CSS declara).
async function seenColor(page, selector) {
  const box = await page.locator(selector).first().boundingBox(); if (!box) return [0, 0, 0];
  const shot = await page.screenshot({clip: {x: Math.round(box.x + box.width / 2) - 1, y: Math.round(box.y + box.height * .45) - 1, width: 3, height: 3}});
  return page.evaluate(async d => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode();
    const c = document.createElement('canvas').getContext('2d'); c.drawImage(i, 0, 0); return [...c.getImageData(1, 1, 1, 1).data].slice(0, 3); }, shot.toString('base64'));
}

async function forcedDark() {
  // Em 25/12 a fitinha branca aparecia PRETA para quem usa o navegador com "Escurecer sites" (visto em 23/12/2026).
  const b = await chromium.launch(), white = c => c.every(v => v > 225);
  for (const [name, colorScheme, forced, choice, theme] of [['Chrome escurecendo os sites', 'dark', true, null, 'auto'], ['navegador que ignora o tema do site', 'light', true, null, 'auto'],
    ['escurecendo, com o tema Claro escolhido aqui', 'dark', true, 'claro', 'claro'], ['aparelho no escuro, sem escurecer sites', 'dark', false, null, 'claro']]) {
    const ctx = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, colorScheme, serviceWorkers: 'block', reducedMotion: 'reduce', timezoneId: 'America/Sao_Paulo'});
    await blockBeacon(ctx); const page = await ctx.newPage();
    if (forced) await (await ctx.newCDPSession(page)).send('Emulation.setAutoDarkModeOverride', {enabled: true});
    await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(500);
    if (choice) {
      await page.locator('.v3-gt[data-v3-tab="more"]').click(); await page.waitForTimeout(400);
      await page.locator(`#v3MoreSheet [data-theme-choice="${choice}"]`).click(); await page.reload({waitUntil: 'load'}); await page.waitForTimeout(500);
    }
    const day = await page.evaluate(() => { const k = getVisibleDates().filter(x => data[x].color === 'Branca').pop(); render(k); return k; }); await page.waitForTimeout(400);
    const got = {dia: day, tema: await page.evaluate(() => document.documentElement.dataset.themePref), fitinha: await seenColor(page, '#v3Rib'), cor: await seenColor(page, '#v3Dot')};
    await page.locator('#v3MonthBtn').click(); await page.waitForTimeout(450);
    got.calendario = await seenColor(page, `#v3CalGrid button[data-date="${day}"] i`); got.legenda = await seenColor(page, '.v3-leg span:nth-child(3) i');
    ok(`branco litúrgico continua branco: ${name}`, got.tema === theme && [got.fitinha, got.cor, got.calendario, got.legenda].every(white), JSON.stringify(got));
    await ctx.close();
  }
  // Alto contraste do Windows: o sistema troca as cores da página, mas não as litúrgicas.
  // Aparelho que não deixa o site guardar nada: o tema escolhido vale enquanto a página está aberta.
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, forcedColors: 'active', serviceWorkers: 'block', reducedMotion: 'reduce', timezoneId: 'America/Sao_Paulo'});
  await blockBeacon(ctx); await ctx.addInitScript(() => Object.defineProperty(window, 'localStorage', {get() { throw new DOMException('bloqueado', 'SecurityError'); }}));
  const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(500); const wrong = [];
  const theme = await page.evaluate(() => document.documentElement.dataset.themePref); ok('alto contraste do Windows não é tomado por navegador que escurece os sites', theme === 'claro', theme);
  for (const [name, hex] of [['Verde', '2e9b57'], ['Roxa', '7b3fb0'], ['Vermelha', 'd92c3a'], ['Branca', 'f4f1ea']]) {
    if (!await page.evaluate(n => { const k = Object.keys(data).filter(x => data[x].color === n).pop(); if (k) render(k); return !!k; }, name)) continue;
    await page.waitForTimeout(350);
    for (const at of ['#v3Rib', '#v3Dot']) { const c = (await seenColor(page, at)).map(v => v.toString(16).padStart(2, '0')).join(''); if (c !== hex) wrong.push([name, at, c]); }
  }
  ok('alto contraste do Windows: cores litúrgicas certas', wrong.length === 0, JSON.stringify(wrong));
  await page.locator('.v3-gt[data-v3-tab="more"]').click(); await page.waitForTimeout(400); await page.locator('#v3MoreSheet [data-theme-choice="escuro"]').click();
  ok('sem poder guardar no aparelho, o tema escolhido vale na hora', await page.evaluate(() => document.documentElement.classList.contains('theme-dark')
    && document.querySelector('#v3MoreSheet [data-theme-choice="escuro"]').getAttribute('aria-pressed') === 'true'));
  await ctx.close();
  await b.close();
}

async function phoneOnItsSide() {
  // Celular deitado: a barra de baixo passa por cima do painel vinho. Em 24/12 ela escondia o botão "Noite de Natal",
  // e as palavras "Celebração" e "Calendário" sumiam no vinho (contraste 2,4; o mínimo é 4,5).
  const b = await chromium.launch(), bad = [], weak = []; let screens = 0;
  for (const [w, h] of [[568, 320], [667, 375], [740, 360], [844, 390], [390, 420]]) {
    const ctx = await b.newContext({viewport: {width: w, height: h}, isMobile: true, hasTouch: true, serviceWorkers: 'block', reducedMotion: 'reduce', timezoneId: 'America/Sao_Paulo'});
    await blockBeacon(ctx); const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(500);
    const days = await page.evaluate(() => [Object.keys(data).filter(k => k.endsWith('-12-24')).pop(), window.currentDateKey].filter(Boolean));
    for (const day of days) { screens++;
      const hidden = await page.evaluate(async k => { render(k); const hero = document.getElementById('v3Hero'), out = []; await new Promise(r => setTimeout(r, 150));
        for (const e of hero.querySelectorAll('button:not([disabled]),#v3Title,.v3-ii')) { if (!e.getClientRects().length) continue;
          e.scrollIntoView({block: 'center', behavior: 'instant'}); await new Promise(r => requestAnimationFrame(r));
          const q = e.getBoundingClientRect(), at = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
          if (!at || at.closest('.v3-glass') || !hero.contains(at)) out.push(k + ' ' + e.textContent.trim().slice(0, 24)); }
        hero.scrollTop = 0; window.scrollTo(0, 0); return out; }, day);
      bad.push(...hidden.map(x => `${w}x${h} ${x}`)); }
    const tabs = await page.evaluate(() => [...document.querySelectorAll('.v3-gt')].map(t => { const q = (t.querySelector('span') || t).getBoundingClientRect(); return {n: t.textContent.trim(), x: q.left, y: q.top, w: q.width, h: q.height, c: getComputedStyle(t).color}; }));
    const style = await page.addStyleTag({content: '.v3-gt,.v3-gt *{color:transparent!important;stroke:transparent!important;fill:transparent!important}'});
    const shot = (await page.screenshot()).toString('base64'); await style.evaluate(e => e.remove());
    weak.push(...(await page.evaluate(async ([d, tabs]) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode();
      const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0);
      const f = v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, lum = a => .2126 * f(a[0]) + .7152 * f(a[1]) + .0722 * f(a[2]);
      return tabs.map(t => { const ink = lum(t.c.match(/[\d.]+/g).map(Number)), px = g.getImageData(t.x, t.y, Math.max(1, t.w), Math.max(1, t.h)).data; let low = 99;
        for (let k = 0; k < px.length; k += 16) { const back = lum([px[k], px[k + 1], px[k + 2]]); low = Math.min(low, (Math.max(ink, back) + .05) / (Math.min(ink, back) + .05)); }
        return low < 4.5 ? t.n + ' ' + low.toFixed(1) : ''; }).filter(Boolean); }, [shot, tabs])).map(x => `${w}x${h} ${x}`));
    await ctx.close();
  }
  ok(`celular deitado: a barra não esconde nada do painel (${screens} telas)`, screens > 5 && bad.length === 0, JSON.stringify(bad.slice(0, 6)));
  ok('celular deitado: nomes da barra legíveis sobre o vinho', weak.length === 0, JSON.stringify(weak.slice(0, 8)));
  await b.close();
}

async function barStaysReadable() {
  // A barra de baixo é de vidro: ao passar por cima do cartão do Pix (vinho, com o QR code claro), os nomes dos botões sumiam (visto em 23/12/2026).
  const b = await chromium.launch(), low = [];
  const lum = c => c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }).reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0);
  const ratio = (x, y) => { const [p, q] = [lum(x), lum(y)].sort((m, n) => n - m); return (p + .05) / (q + .05); };
  for (const theme of ['claro', 'escuro']) {
    const ctx = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, serviceWorkers: 'block', reducedMotion: 'reduce', timezoneId: 'America/Sao_Paulo'});
    await blockBeacon(ctx); const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.evaluate(t => setMissalTheme(t), theme); await page.waitForTimeout(400);
    const names = await page.evaluate(() => [...document.querySelectorAll('.v3-gt span')].map(e => { const r = e.getBoundingClientRect(); return {name: e.textContent, x: r.left, y: r.top, w: r.width, h: r.height, color: getComputedStyle(e).color.match(/\d+/g).slice(0, 3).map(Number)}; }));
    await page.addStyleTag({content: '.v3-gt span{color:transparent!important;text-shadow:none!important}'});
    const card = await page.evaluate(() => { const r = document.querySelector('.v3-qrcard').getBoundingClientRect(); return {from: r.top + scrollY - innerHeight + 10, to: r.bottom + scrollY - innerHeight + 90}; });
    for (let y = Math.max(0, card.from); y < card.to; y += 20) {
      await page.evaluate(y => scrollTo(0, y), y); await page.waitForTimeout(40);
      const shot = await page.screenshot({clip: {x: 0, y: 744, width: 390, height: 100}});
      const seen = await page.evaluate(async ([d, names]) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode();
        const c = Object.assign(document.createElement('canvas'), {width: 390, height: 100}).getContext('2d'); c.drawImage(i, 0, 0);
        return names.map(n => { const p = c.getImageData(Math.floor(n.x), Math.floor(n.y - 744), Math.floor(n.w), Math.floor(n.h)).data, out = []; for (let k = 0; k < p.length; k += 12) out.push([p[k], p[k + 1], p[k + 2]]); return out; }); }, [shot.toString('base64'), names]);
      names.forEach((n, i) => { const r = seen[i].map(c => ratio(n.color, c)).sort((p, q) => p - q), v = r[Math.floor(r.length / 10)]; if (v < 4.5) low.push(`${theme} ${n.name} ${Math.round(y)}: ${v.toFixed(2)}`); });
    }
    await ctx.close();
  }
  ok('barra de baixo: nomes legíveis também por cima do cartão do Pix, nos dois temas', low.length === 0, low.slice(0, 5).join(' | '));
  await b.close();
}

async function insideApps() {
  const b = await chromium.launch(), safari = 'AppleWebKit/605.1.15 (KHTML, like Gecko)';
  for (const [name, userAgent, image, install] of [
    ['Instagram no Android', 'Mozilla/5.0 (Linux; Android 14; SM-A546E; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/131.0.0.0 Mobile Safari/537.36 Instagram 360.0 Android', /Abrir no navegador/, /Abrir no navegador/],
    ['Instagram no iPhone', `Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) ${safari} Mobile/22C152 Instagram 360.0`, /Abrir no navegador/, /Abrir no navegador/],
    ['Safari do iPad', `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ${safari} Version/18.2 Safari/605.1.15`, /^Gerando imagem…$/, /iPad: .*Adicionar à Tela de Início/]]) {
    const ctx = await b.newContext({viewport: {width: 390, height: 780}, isMobile: true, hasTouch: true, userAgent, serviceWorkers: 'block', reducedMotion: 'reduce', timezoneId: 'America/Sao_Paulo'});
    await blockBeacon(ctx); await ctx.addInitScript(() => { delete Navigator.prototype.share; delete Navigator.prototype.canShare;
      Object.defineProperty(navigator, 'maxTouchPoints', {configurable: true, get: () => 5}); });
    const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(500); const said = [];
    for (const act of ['image', 'install']) {
      await page.locator('.v3-gt[data-v3-tab="more"]').click(); await page.waitForTimeout(400);
      const file = act === 'image' ? page.waitForEvent('download', {timeout: 15000}).catch(() => null) : null;
      await page.locator(`#v3MoreSheet [data-v3-act="${act}"]`).click(); await file; await page.waitForTimeout(500);
      said.push(await page.evaluate(() => document.getElementById('v3Toast').textContent));
    }
    ok(`${name}: Gerar imagem e Instalar dizem o que fazer`, image.test(said[0]) && install.test(said[1]), JSON.stringify(said));
    await ctx.close();
  }
  await b.close();
}

async function backButton() {
  // Botão "voltar" do celular fecha a janela aberta e não sai do site;
  // fechar pelo X não deixa "voltas" sobrando no histórico.
  const b = await chromium.launch();
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'});
  await blockBeacon(ctx);
  const page = await ctx.newPage();
  await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(600);
  const start = await page.evaluate(() => history.length);
  const isOpen = id => page.evaluate(i => document.getElementById(i).classList.contains('open'), id);
  await page.locator('.v3-gt[data-v3-tab="more"]').click(); await page.waitForTimeout(400);
  const opened = await isOpen('v3MoreSheet');
  await page.goBack(); await page.waitForTimeout(500);
  const closedByBack = !(await isOpen('v3MoreSheet')) && page.url().startsWith(URL.replace(/index\.html$/, ''));
  ok('voltar do celular fecha o menu Mais sem sair do site', opened && closedByBack);
  await page.locator('.v3-gt[data-v3-tab="cal"]').click(); await page.waitForTimeout(400);
  await page.locator('#v3CalSheet [data-v3-close]').first().click(); await page.waitForTimeout(600);
  const after = await page.evaluate(() => ({len: history.length, state: history.state}));
  ok('fechar pelo X não deixa histórico sobrando', !(after.state && after.state.v3sheet), JSON.stringify(after));
  // Toque duplo no X que cai em outro botão: a janela fecha e outra abre no mesmo instante.
  await page.locator('.v3-gt[data-v3-tab="more"]').click(); await page.waitForTimeout(400);
  await page.evaluate(() => { document.querySelector('#v3MoreSheet [data-v3-close]').click(); document.querySelector('.v3-gt[data-v3-tab="cal"]').click(); }); await page.waitForTimeout(600);
  const second = await isOpen('v3CalSheet'); await page.goBack(); await page.waitForTimeout(500);
  const stays = await page.evaluate(() => !!document.getElementById('v3Title') && !document.querySelector('.v3-sheet.open')).catch(() => false);
  ok('fechar e abrir outra janela no mesmo instante: o voltar fecha a janela sem sair do site', second && stays, second + ' ' + page.url());
  await b.close();
  // No computador o folheto abre o PDF oficial em outra aba (não dentro do site).
  const b2 = await chromium.launch();
  const ctx2 = await b2.newContext({viewport: {width: 1280, height: 800}, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'});
  await blockBeacon(ctx2);
  const p2 = await ctx2.newPage();
  await p2.goto(URL, {waitUntil: 'load'}); await p2.waitForTimeout(600);
  const res = await p2.evaluate(() => {
    const url = getDominicalLeafletUrl(); if (!url) return null;
    let got = null; const orig = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function(){ got = {href: this.href, target: this.target}; };
    try { openDominicalLeaflet(); } finally { HTMLAnchorElement.prototype.click = orig; }
    return {url, got, readerHidden: document.getElementById('leafletReader').hidden};
  });
  if (res) ok('no computador o folheto abre o PDF oficial em outra aba', !!res.got && res.got.href === res.url && res.got.target === '_blank' && res.readerHidden);
  await b2.close();
}

async function lateRobot() {
  // Robô atrasado (ou GitHub fora do ar): o dia já está preparado em data.js com
  // até 40 dias de antecedência, então a página abre nele e avisa. Sem os dados
  // do dia, abre na última data conferida — nunca numa prévia futura.
  const b = await chromium.launch();
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'});
  await blockBeacon(ctx);
  const probe = await ctx.newPage();
  await probe.goto(URL, {waitUntil: 'load'});
  const keys = await probe.evaluate(() => Object.keys(window.MISSAL_DATA).sort());
  // Datas de semana com folheto conferido (podem aparecer antes como prévia).
  const ready = await probe.evaluate(() => Object.keys(window.MISSAL_DATA).filter(k =>
    new Date(k + 'T12:00:00Z').getUTCDay() !== 0 && sundayLeafletReady(window.MISSAL_DATA[k])));
  await probe.close();
  const addDays = (k, n) => { const d = new Date(k + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  // Um dia de semana com o dia anterior e dois dias seguintes cadastrados.
  // De preferência, dois dias antes de uma data com folheto (o caso do Natal).
  const okDay = k => { const wd = new Date(k + 'T12:00:00Z').getUTCDay(); return wd >= 1 && wd <= 6 && !ready.includes(k) && keys.includes(addDays(k, -1)) && keys.includes(addDays(k, 2)); };
  const day = ready.map(k => addDays(k, -2)).find(okDay) || keys.find(okDay);
  if (!day) { ok('robô atrasado: data de teste encontrada', false); await b.close(); return; }
  await ctx.route('**/status.js*', r => r.fulfill({status: 200, contentType: 'application/javascript',
    body: 'window.MISSAL_STATUS = ' + JSON.stringify({availableThrough: addDays(day, -1), timezone: 'America/Sao_Paulo', leafletPreviews: ready}) + ';'}));
  const visit = async (when = day) => {
    const page = await ctx.newPage();
    await page.clock.install({time: new Date(when + 'T09:00:00-03:00')});
    await page.goto(URL, {waitUntil: 'load'}); await page.clock.runFor(1500);
    const r = await page.evaluate(() => { const el = document.getElementById('v3TodayPending');
      return {current: window.currentDateKey, box: !!el && !el.hidden, text: el ? el.innerText : '', future: getVisibleDates().filter(k => k > brasiliaTodayKey())}; });
    await page.close();
    return r;
  };
  const late = await visit();
  ok('robô atrasado: o dia de hoje aparece assim mesmo', late.current === day, JSON.stringify(late));
  ok('robô atrasado: avisa que a atualização de hoje não chegou', late.box && /já estava preparada pelo Missal/.test(late.text), JSON.stringify(late));
  if (ready.length) {
    const checked = await visit(ready[0]);
    ok('robô atrasado, mas com o folheto de hoje já conferido: mostra o dia, sem aviso', checked.current === ready[0] && !checked.box, JSON.stringify(checked));
  }
  // Sem os dados de hoje (robô parado há mais de 40 dias).
  await ctx.route('**/data.js*', async r => {
    const res = await r.fetch(); const src = await res.text();
    const data = JSON.parse(src.slice(src.indexOf('{'), src.lastIndexOf('}') + 1)); delete data[day];
    r.fulfill({status: 200, contentType: 'application/javascript', body: 'window.MISSAL_DATA = ' + JSON.stringify(data) + ';'});
  });
  const none = await visit();
  ok('sem os dados de hoje: abre na última data conferida (não numa data futura)', none.current === addDays(day, -1), JSON.stringify(none));
  ok('sem os dados de hoje: avisa que a Missa de hoje ainda não foi conferida', none.box && /ainda não foi conferida/.test(none.text), JSON.stringify(none));
  await b.close();
}

async function keepsPlace() {
  const b = await chromium.launch();
  const addDays = (k, n) => { const d = new Date(k + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  const open = async (iso, through, preview) => {
    const ctx = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'});
    await blockBeacon(ctx);
    const site = {content: 'um', version: ''};
    await ctx.route('**/status.js*', r => r.fulfill({status: 200, contentType: 'application/javascript',
      body: 'window.MISSAL_STATUS = ' + JSON.stringify({availableThrough: through, timezone: 'America/Sao_Paulo', leafletPreviews: preview ? [preview] : [], contentVersion: site.content, lastSuccessfulUpdateAt: site.content}) + ';'}));
    await ctx.route('**/sw.js*', async r => { const res = await r.fetch(); const src = await res.text();
      r.fulfill({status: 200, contentType: 'application/javascript', body: site.version ? src.replace(/(CACHE_NAME = "missal-diario-)[^"]+/, '$1' + site.version) : src}); });
    // Conta as aberturas da página (a navegação interna de menus e calendário não conta).
    await ctx.addInitScript(() => { if (window !== window.top) return; try { sessionStorage.setItem('aberturas', String(Number(sessionStorage.getItem('aberturas') || 0) + 1)); } catch (e) {} });
    const page = await ctx.newPage();
    await page.clock.install({time: new Date(iso)});
    await page.goto(URL, {waitUntil: 'load'}); await page.clock.runFor(1500);
    const safe = async f => { for (let i = 0; i < 60; i++) { try { return await f(); } catch (e) { if (!/context|navigat|closed/i.test(e.message)) throw e; await new Promise(r => setTimeout(r, 100)); } } };
    const state = async () => { await page.waitForLoadState('load').catch(() => {}); await page.clock.runFor(300).catch(() => {});
      return safe(() => page.evaluate(() => ({view: document.body.classList.contains('v3-cel') ? 'cel' : 'home', day: window.currentDateKey, y: Math.round(scrollY)}))); };
    const pass = async ms => { for (let left = ms; left > 0; left -= 61000) { await page.clock.runFor(Math.min(left, 61000)).catch(() => {}); await new Promise(r => setTimeout(r, 120)); } await new Promise(r => setTimeout(r, 400)); };
    const loads = () => safe(() => page.evaluate(() => Number(sessionStorage.getItem('aberturas')) - 1));
    return {ctx, page, site, state, pass, loads};
  };
  const probe = await open(new Date().toISOString(), new Date().toISOString().slice(0, 10));
  const keys = await probe.page.evaluate(() => Object.keys(window.MISSAL_DATA).sort()); await probe.ctx.close();
  const day = keys.find(k => new Date(k + 'T12:00:00Z').getUTCDay() === 3 && keys.includes(addDays(k, -2)) && keys.includes(addDays(k, 1)));
  const before = addDays(day, -1), next = addDays(day, 1);
  // Preparando outro dia na tela inicial quando sai uma versão nova.
  let t = await open(day + 'T18:00:00-03:00', next);
  await t.page.evaluate(k => { render(k); scrollTo({top: 420, behavior: 'instant'}); }, before); await t.page.clock.runFor(300);
  t.site.content = 'dois'; await t.pass(62000);
  let s = await t.state();
  ok('versão nova: recarrega e volta ao mesmo dia e altura', await t.loads() === 1 && s.view === 'home' && s.day === before && Math.abs(s.y - 420) < 30, JSON.stringify([await t.loads(), s]));
  await t.pass(190000);
  ok('versão nova: não fica recarregando a cada minuto', await t.loads() === 1, 'recargas: ' + await t.loads());
  await t.ctx.close();
  // Rede ainda entregando a página antiga e armazenamento bloqueado (cookies desligados):
  // sem lugar para anotar a última recarga, não pode ficar recarregando em círculo.
  t = await open(day + 'T18:00:00-03:00', next);
  await t.ctx.addInitScript(() => Object.defineProperty(window, 'sessionStorage', {get() { throw new DOMException('bloqueado', 'SecurityError'); }}));
  await t.ctx.route('**/status.js?daily-check*', r => r.fulfill({status: 200, contentType: 'application/javascript',
    body: 'window.MISSAL_STATUS = ' + JSON.stringify({availableThrough: next, contentVersion: 'outra', lastSuccessfulUpdateAt: 'outra'}) + ';'}));
  let opened = 0; t.page.on('request', r => { if (r.isNavigationRequest() && r.frame() === t.page.mainFrame()) opened++; });
  await t.page.reload({waitUntil: 'load'}); opened = 0; await t.pass(250000);
  ok('armazenamento bloqueado: não recarrega em círculo', opened === 0, 'recargas em 4 minutos: ' + opened);
  await t.pass(120000);
  ok('armazenamento bloqueado: mesmo assim se atualiza depois de 5 minutos', opened === 1, 'recargas em 6 minutos: ' + opened);
  await t.ctx.close();
  // No modo Celebração, durante a Missa.
  t = await open(day + 'T19:00:00-03:00', next);
  await t.page.evaluate(k => { render(k); v3SetView('cel'); }, before); await t.page.clock.runFor(300); await t.page.evaluate(() => scrollTo({top: 500, behavior: 'instant'}));
  t.site.content = 'dois'; t.site.version = 'teste-nova'; await t.pass(250000);
  s = await t.state();
  ok('modo Celebração: não recarrega sozinho durante a Missa', await t.loads() === 0 && s.view === 'cel' && s.day === before, JSON.stringify([await t.loads(), s]));
  // Saiu e voltou ao site (tela apagada, outro aplicativo): atualiza e volta ao mesmo ponto.
  await t.page.evaluate(() => { checkPublishedVersion(true); }); await new Promise(r => setTimeout(r, 700));
  s = await t.state();
  ok('modo Celebração: ao voltar ao site, atualiza e continua no mesmo ponto', await t.loads() === 1 && s.view === 'cel' && s.day === before && Math.abs(s.y - 500) < 40, JSON.stringify([await t.loads(), s]));
  await t.ctx.close();
  // Com o calendário aberto, espera fechar.
  t = await open(day + 'T18:00:00-03:00', next);
  await t.page.evaluate(() => document.getElementById('v3MonthBtn').click()); await t.page.clock.runFor(600);
  t.site.content = 'dois'; await t.pass(125000);
  ok('calendário aberto: espera para recarregar', await t.loads() === 0, 'recargas: ' + await t.loads());
  await t.ctx.close();
  // Missa que passa da meia-noite (Noite de Natal, Vigília Pascal).
  t = await open(day + 'T22:30:00-03:00', next);
  await t.page.evaluate(() => v3SetView('cel')); await t.pass(100 * 60000);
  s = await t.state();
  ok('Missa que passa da meia-noite: o modo Celebração continua no mesmo dia', await t.loads() === 0 && s.view === 'cel' && s.day === day, JSON.stringify([await t.loads(), s]));
  await t.page.evaluate(() => v3SetView('home')); await t.pass(125000);
  s = await t.state();
  ok('depois da Missa, na tela inicial, passa para o dia novo', await t.loads() === 1 && s.view === 'home' && s.day === next, JSON.stringify([await t.loads(), s]));
  await t.ctx.close();
  // Virada do dia sem os dados do dia novo (robô parado há semanas) e com o site sem responder: fica na última data que tem, em vez de uma tela vazia.
  t = await open(day + 'T23:57:00-03:00', day);
  await t.page.evaluate(k => { delete data[k]; }, next); await t.ctx.route('**/*app-refresh*', r => r.abort()); await t.pass(6 * 60000);
  s = await t.state();
  ok('meia-noite sem os dados do dia novo e sem internet: continua na última data que tem', await t.loads() === 0 && s.view === 'home' && s.day === day, JSON.stringify([await t.loads(), s]));
  await t.ctx.close();
  // Rede que responde outra coisa no lugar do site (ex.: a página de bloqueio de uma empresa): isso não é uma versão nova.
  t = await open(day + 'T18:00:00-03:00', next);
  await t.ctx.route('**/*app-refresh*', r => r.fulfill({status: 200, contentType: 'text/html', body: '<!doctype html><title>Acesso bloqueado</title>'}));
  await t.page.evaluate(() => { checkPublishedVersion(true); }); await t.pass(125000);
  ok('resposta que não é do site: não recarrega', await t.loads() === 0, 'recargas: ' + await t.loads());
  await t.ctx.close();
  // Esquecido aberto no modo Celebração: depois de 3 horas sem toque, volta ao dia de hoje.
  t = await open(day + 'T20:00:00-03:00', next);
  await t.page.evaluate(() => v3SetView('cel')); await t.pass(5 * 3600000);
  s = await t.state();
  ok('esquecido aberto por horas: começa de novo no dia de hoje', await t.loads() === 1 && s.view === 'home' && s.day === next, JSON.stringify([await t.loads(), s]));
  await t.ctx.close();
  // Site já salvo no aparelho e versão nova publicada: abre uma vez só.
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, timezoneId: 'America/Sao_Paulo'});
  await blockBeacon(ctx);
  let version = '';
  const stamp = async r => { const res = await r.fetch(); const src = await res.text(), cur = (src.match(/(?:v=|missal-diario-)(20\d{6}-[0-9a-f]{12})/) || [])[1];
    r.fulfill({response: res, body: version && cur ? src.split(cur).join(version) : src}); };
  await ctx.route('**/index.html*', stamp); await ctx.route('**/sw.js*', stamp);
  const page = await ctx.newPage(); let loads = 0;
  page.on('framenavigated', f => { if (f === page.mainFrame()) loads++; });
  await page.goto(URL, {waitUntil: 'load'}); await page.waitForFunction(() => !!navigator.serviceWorker.controller, null, {timeout: 20000}); await page.waitForTimeout(500);
  version = '20990101-abcdefabcdef'; loads = 0;
  await page.goto(URL, {waitUntil: 'load'}); await page.evaluate(() => v3SetView('cel')); await page.waitForTimeout(5000);
  const now = await page.evaluate(() => ({cel: document.body.classList.contains('v3-cel'), page: PAGE_VERSION, worker: navigator.serviceWorker.controller.scriptURL}));
  ok('versão nova com o site salvo: abre uma vez só e não sai do modo Celebração', loads === 1 && now.cel && now.page === version && now.worker.endsWith(version), JSON.stringify([loads, now]));
  await b.close();
}

async function noFrames(browserType, label) {
  // Em alguns iPhones, ao voltar de outro site (ex.: do PDF do folheto), o Safari para de chamar requestAnimationFrame.
  // O calendário tem de abrir, o dia tocado tem de aparecer e as telas têm de trocar assim mesmo.
  const b = await browserType.launch();
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'}); await blockBeacon(ctx);
  const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(600);
  await page.evaluate(() => { window.requestAnimationFrame = () => 0; });
  const click = q => page.evaluate(s => document.querySelector(s).click(), q), until = f => page.waitForFunction(f, null, {timeout: 4000, polling: 100}).then(() => true, () => false);
  await click('#v3MonthBtn'); const calendar = await until(() => document.getElementById('v3CalSheet').classList.contains('open'));
  await page.evaluate(() => { const l = [...document.querySelectorAll('#v3CalGrid button[data-date]')].filter(x => x.dataset.date !== window.currentDateKey); window.T = l[l.length - 1].dataset.date; l[l.length - 1].click(); });
  const picked = await until(() => window.currentDateKey === window.T && !document.querySelector('.v3-sheet.open') && document.body.style.position !== 'fixed');
  await page.evaluate(() => { const l = [...document.querySelectorAll('#v3Week button:not([disabled])')].filter(x => x.dataset.date !== window.currentDateKey); window.T = l[0].dataset.date; l[0].click(); });
  const week = await until(() => window.currentDateKey === window.T);
  await click('.v3-gt[data-v3-tab="cel"]'); const cel = await until(() => document.body.classList.contains('v3-cel') && document.querySelectorAll('#v3Cards .v3-f').length === 5);
  ok(`${label} de volta de outro site, sem o aviso de quadro: calendário, dia e telas funcionam`, calendar && picked && week && cel, JSON.stringify({calendar, picked, week, cel}));
  await b.close();
}

async function installedOnIphone() {
  // App instalado no iPhone: relógio e bateria (sempre brancos) ficam por cima da página, e a câmera cobre um lado quando
  // o celular deita. Nenhum navegador de teste tem essas áreas: aqui elas entram no lugar de env(safe-area-inset-…).
  const b = await chromium.launch();
  const open = async (viewport, inset) => {
    const ctx = await b.newContext({viewport, isMobile: true, hasTouch: true, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block', reducedMotion: 'reduce'}); await blockBeacon(ctx);
    await ctx.addInitScript(() => Object.defineProperty(navigator, 'standalone', {get: () => true}));
    await ctx.route('**/index.html*', async r => { const res = await r.fetch();
      r.fulfill({response: res, body: (await res.text()).replace(/env\(safe-area-inset-(top|right|bottom|left)(?:,\s*0px)?\)/g, (_, side) => (inset[side] || 0) + 'px').replace(/\(display-mode:\s*standalone\)/g, '(min-width:1px)')}); });
    const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(600); return page;
  };
  const bad = [];
  for (const [name, viewport, top] of [['iPhone', {width: 393, height: 852}, 59], ['iPad em pé', {width: 820, height: 1180}, 24], ['iPad deitado', {width: 1180, height: 820}, 24]]) {
    const page = await open(viewport, {top});
    const days = await page.evaluate(() => { const white = Object.keys(window.MISSAL_DATA).sort().filter(k => /^branca/i.test(getDisplayEntry(k).color)); return [window.currentDateKey, white[white.length - 1]]; });
    for (const day of days) for (const y of [0, 40, 350]) {
      await page.evaluate(([k, top]) => { render(k); window.scrollTo({top, behavior: 'instant'}); }, [day, y]); await page.waitForTimeout(250);
      const shot = (await page.screenshot({clip: {x: 0, y: 0, width: viewport.width, height: top - 2}})).toString('base64');
      const contrast = await page.evaluate(async src => { const i = new Image(); i.src = 'data:image/png;base64,' + src; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height;
        const g = c.getContext('2d'); g.drawImage(i, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; let most = 0;
        for (let k = 0; k < d.length; k += 4) { const [r, q, z] = [0, 1, 2].map(j => { const v = d[k + j] / 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); most = Math.max(most, .2126 * r + .7152 * q + .0722 * z); }
        return 1.05 / (most + .05); }, shot);
      if (contrast < 4.5) bad.push(`${name} ${day} rolando ${y}: contraste ${contrast.toFixed(1)}`);
    }
    await page.context().close();
  }
  ok('app no iPhone e no iPad: relógio e bateria legíveis, parado, rolando e com a fitinha branca', !bad.length, bad.join(' | '));
  const side = await open({width: 852, height: 393}, {left: 59, right: 59, bottom: 21}), hidden = [];
  for (const [tab, sheet] of [['cal', 'v3CalSheet'], ['more', 'v3MoreSheet']]) {
    await side.locator(`.v3-gt[data-v3-tab="${tab}"]`).click(); await side.waitForTimeout(500);
    hidden.push(...await side.evaluate(id => { const box = document.getElementById(id), r = box.getBoundingClientRect(), out = [...box.querySelectorAll('button')].filter(e => { const q = e.getBoundingClientRect(); return q.width && (q.left < 59 || q.right > innerWidth - 59); }).map(e => id + ' ' + (e.id || e.textContent.trim()).slice(0, 20));
      if (r.top < 4) out.push(id + ' começa fora da tela'); return out; }, sheet));
    await side.keyboard.press('Escape'); await side.waitForTimeout(400);
  }
  ok('app no iPhone deitado: a câmera não cobre os botões das janelas', !hidden.length, hidden.join(', '));
  await b.close();
}

async function oldIphoneSpacing() {
  // iPhone com iOS até 14.4 ignora "gap" nos itens em linha. Tirando o "gap" e ligando .v3-semgap, tudo tem de ficar no
  // mesmo lugar; e nenhum navegador atual pode ser confundido com ele.
  const b = await chromium.launch(), bad = [];
  for (const [width, height] of [[390, 844], [320, 568], [1280, 800]]) {
    const ctx = await b.newContext({viewport: {width, height}, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block', reducedMotion: 'reduce'}); await blockBeacon(ctx);
    const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(600);
    bad.push(...await page.evaluate(() => {
      const root = document.documentElement, out = [], all = [...document.querySelectorAll('#v3 *')].filter(e => !e.closest('svg:not(:scope)') && !e.matches('.v3-sr,.v3-info,.v3-leg,.v3-dec24,.v3-cred div'));
      const places = () => all.map(e => { const r = e.getBoundingClientRect(); return r.width ? [r.left, r.top, r.right, r.bottom] : null; });
      if (root.classList.contains('v3-semgap')) out.push(innerWidth + ' px: navegador atual tratado como antigo');
      const eve = Object.keys(window.MISSAL_DATA).filter(k => k.endsWith('-12-24'));   // o dia com mais botões no topo
      for (const day of [window.currentDateKey, ...eve]) { render(day); const right = places();
        for (const e of all.concat(...document.querySelectorAll('.v3-info,.v3-leg,.v3-dec24,.v3-cred div'))) if (/flex/.test(getComputedStyle(e).display)) e.style.setProperty('gap', '0px', 'important');
        root.classList.add('v3-semgap'); const old = places(); root.classList.remove('v3-semgap');
        for (const e of document.querySelectorAll('#v3 *')) e.style.removeProperty('gap');
        right.forEach((r, i) => { const off = r && old[i] ? Math.max(...r.map((v, k) => Math.abs(v - old[i][k]))) : 0; if (off > 4) out.push(`${innerWidth} px ${day}: ${(all[i].id || all[i].className || all[i].tagName).toString().slice(0, 24)} ${off.toFixed(0)} px fora do lugar`); }); }
      return out; }));
    await ctx.close();
  }
  ok('iPhone antigo (iOS até 14.4): os espaços entre os itens continuam iguais', !bad.length, bad.length + ' → ' + bad.slice(0, 5).join(' | '));
  await b.close();
}

async function printedSheet() {
  // No papel (a faixa da semana não é impressa): a data aparece por extenso, o nome da celebração não passa por
  // baixo da fitinha, o que só serve na tela fica de fora e ninguém gasta folha à toa.
  const b = await chromium.launch();
  const ctx = await b.newContext({viewport: {width: 718, height: 1000}, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block', reducedMotion: 'reduce'}); await blockBeacon(ctx);
  const page = await ctx.newPage(); await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(600);
  await page.emulateMedia({media: 'print', reducedMotion: 'reduce'});
  const bad = await page.evaluate(() => {
    const out = [], seen = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
    for (const view of ['home', 'cel']) { window.v3SetView(view);
      for (const k of Object.keys(window.MISSAL_DATA).sort()) { render(k);
        const date = document.querySelector('#v3Kick .v3-nw'), title = document.createRange(); title.selectNodeContents(document.getElementById('v3Title'));
        const rib = document.getElementById('v3Rib').getBoundingClientRect(), text = [...title.getClientRects()];
        if (!date || !seen(date) || !date.textContent.includes(k.split('-').reverse().join('/')) || parseFloat(getComputedStyle(date).fontSize) < 10) out.push(`${view} ${k}: sem a data`);
        if (text.some(r => r.right > rib.left && r.top < rib.bottom)) out.push(`${view} ${k}: nome por baixo da fitinha`);
        if ([...document.querySelectorAll('.v3-pix,.v3-hint,#v3Glass,#v3Week,#v3MonthBtn')].some(seen)) out.push(`${view} ${k}: imprime o que só serve na tela`);
      } }
    window.v3SetView('home'); render(getVisibleDates().filter(k => k <= brasiliaTodayKey()).pop()); return out; });
  ok('impressão: data, nome livre da fitinha e só o que interessa no papel', !bad.length, bad.length + ' → ' + bad.slice(0, 5).join(' | '));
  const sheets = ((await page.pdf({format: 'A4', margin: {top: '10mm', bottom: '10mm', left: '10mm', right: '10mm'}})).toString('latin1').match(/\/Type\s*\/Page[^s]/g) || []).length;
  ok('impressão: o dia de hoje não gasta folha à toa', sheets === 1 || sheets === 2, sheets + ' folhas');
  await b.close();
}

async function brokenPage() {
  const b = await chromium.launch();
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, timezoneId: 'America/Sao_Paulo', serviceWorkers: 'block'});
  await blockBeacon(ctx);
  let broken = false;
  await ctx.route('**/index.html*', async r => { const res = await r.fetch(); const src = await res.text();
    // Um navegador antigo não entende "?." e descarta o script inteiro.
    r.fulfill({response: res, body: broken ? src.replace('?.tapes', '?.?.tapes') : src}); });
  const page = await ctx.newPage();
  const seen = () => page.evaluate(() => { const v = s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; };
    return {notice: v('#v3Broken'), button: v('#v3Broken button'), page: v('#v3 .v3-lay')}; });
  await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(2200);
  const normal = await seen();
  ok('site normal: sem aviso de erro', !normal.notice && normal.page, JSON.stringify(normal));
  broken = true; await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(2200);
  const failed = await seen();
  ok('site que não consegue abrir: explica e oferece conserto', failed.notice && failed.button && !failed.page, JSON.stringify(failed));
  broken = false;
  await Promise.all([page.waitForNavigation({waitUntil: 'load', timeout: 15000}), page.locator('#v3Broken button').click()]); await page.waitForTimeout(2200);
  const fixed = await seen();
  ok('"Tentar de novo" abre o site', !fixed.notice && fixed.page, JSON.stringify(fixed));
  // A página chegou, mas as marcações (data.js) não: foi a internet, não o robô nem o cadastro.
  let lost = true, half = false, opened = 0; page.on('load', () => opened++);
  await ctx.route('**/data.js*', r => lost ? r.abort() : half ? r.fulfill({contentType: 'application/javascript', body: 'window.MISSAL_DATA = {'}) : r.continue());
  const rows = () => page.evaluate(() => document.querySelectorAll('#v3List .v3-r').length === 5 && !document.querySelector('.v3-empty')).catch(() => false);
  const returns = async ms => { for (const end = Date.now() + ms; Date.now() < end; await page.waitForTimeout(200)) if (await rows()) return true; return false; };
  await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(700);
  const notice = () => page.evaluate(() => { const v = s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; };
    return {title: document.getElementById('v3Title').textContent, button: v('.v3-empty button'), robot: v('#v3TodayPending'), info: v('#v3Info')}; });
  const explains = x => /não carregaram/.test(x.title) && x.button && !x.robot && !x.info;
  const empty = await notice();
  ok('marcações que não baixaram: explica e oferece "Tentar de novo"', explains(empty), JSON.stringify(empty));
  lost = false;
  ok('marcações que não baixaram: quando o arquivo responde, a página reabre sozinha', await returns(12000));
  // A página já foi recarregada uma vez: não recarrega mais sozinha, espera o toque da pessoa.
  lost = true; await page.reload({waitUntil: 'load'}); lost = false; opened = 0; await page.waitForTimeout(4000);
  const waiting = await notice();
  ok('marcações que não baixaram de novo: espera o toque', opened === 0 && explains(waiting), opened + JSON.stringify(waiting));
  await page.locator('.v3-empty button').click();
  ok('"Tentar de novo" traz as marcações', await returns(12000));
  // Arquivo estragado no servidor: reabre uma vez só, sem ficar em círculo.
  half = true; opened = 0; await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(7000);
  const stuck = await notice();
  ok('arquivo de marcações estragado: não recarrega em círculo', opened === 2 && explains(stuck), opened + JSON.stringify(stuck));
  // Só o status e as devoções não baixaram: nada de culpar o robô nem de dizer que o dia não tem santo, e a tela se completa sozinha.
  half = false; let small = true; await ctx.route(/\/(status|devocoes)\.js/, r => small ? r.abort() : r.continue());
  opened = 0; await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(700);
  const partial = await page.evaluate(() => { const saint = Object.keys(window.MISSAL_DATA).filter(k => { render(k); return /Sem memória/.test(document.getElementById('v3Saint').textContent); });
    render(getVisibleDates().pop()); document.querySelector('.v3-gt[data-v3-tab="more"]').click(); document.querySelector('#v3MoreSheet [data-v3-act="votive"]').click();
    return {semSanto: saint.length, robo: !document.getElementById('v3TodayPending').hidden, explica: /tenta de novo sozinho/.test(document.getElementById('v3VotList').textContent)}; });
  ok('só o status e as devoções não baixaram: a página não afirma o que não sabe', !partial.semSanto && !partial.robo && partial.explica, JSON.stringify(partial));
  small = false;
  const whole = await page.waitForFunction(() => window.MISSAL_STATUS && document.querySelectorAll('#v3VotList details').length > 280 && !/tenta de novo sozinho/.test(document.getElementById('v3VotList').textContent), null, {timeout: 15000}).then(() => true, () => false);
  ok('status e devoções chegam depois: a tela se completa sem recarregar', whole && opened === 1, `${whole} ${opened}`);
  await ctx.close();
  const plain = await b.newContext({viewport: {width: 390, height: 844}, javaScriptEnabled: false}); await blockBeacon(plain);
  const p2 = await plain.newPage(); await p2.goto(URL, {waitUntil: 'load'});
  const text = await p2.locator('body').innerText();
  ok('sem JavaScript: explica, sem "Carregando"', /ligue o JavaScript/.test(text) && !/Carregando/.test(text), text.slice(0, 200));
  await b.close();
}

async function tools(browserType, label) {
  const b = await browserType.launch();
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, timezoneId: 'America/Sao_Paulo',
    serviceWorkers: 'block', reducedMotion: 'reduce', acceptDownloads: true});
  await blockBeacon(ctx);
  await ctx.addInitScript(() => {          // guarda o que seria copiado e compartilhado
    window.T = {share: 'ok'};
    Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: t => { window.T.copied = t; return Promise.resolve(); }}});
    navigator.canShare = () => true;
    navigator.share = d => { window.T.shared = d; return window.T.share === 'ok' ? Promise.resolve() : Promise.reject(new DOMException('teste', window.T.share)); };
  });
  const page = await ctx.newPage(); const errors = []; page.on('pageerror', e => errors.push(e.message));
  await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(800);
  const tap = async act => { await page.locator('.v3-gt[data-v3-tab="more"]').click(); await page.waitForTimeout(350);
    await page.locator(`#v3MoreSheet [data-v3-act="${act}"]`).click(); };
  const until = f => page.waitForFunction(f, null, {timeout: 12000}).then(() => true, () => false);
  const set = share => page.evaluate(x => { window.T = {share: x}; document.getElementById('v3Toast').textContent = ''; }, share);
  const now = () => page.evaluate(() => JSON.stringify({toast: document.getElementById('v3Toast').textContent, copied: String(window.T.copied).slice(0, 80), dia: window.currentDateKey}));
  const file = () => page.evaluate(async () => { const f = ((window.T.shared || {}).files || [])[0]; if (!f) return {};
    const i = await createImageBitmap(f); return {ok: f.name === `missal-diario-${window.currentDateKey}.png` && f.type === 'image/png' && i.width === 1080 && i.height > 1000 && f.size > 60000, name: f.name, w: i.width, h: i.height}; });

  await tap('copy');
  ok(`${label} botão Copiar`, await until(() => window.T.copied && window.T.copied === buildDetailedCopyText()
    && document.getElementById('v3Toast').textContent === 'Separação copiada' && !document.querySelector('.v3-sheet.open')), await now());
  await tap('image'); await until(() => window.T.shared);
  const img = await file(); ok(`${label} botão Gerar imagem`, img.ok, JSON.stringify(img));
  // As letras do site chegam depois do toque: a imagem espera por elas (senão, sairia com as do aparelho).
  await set('ok'); await page.evaluate(() => { let ready = false; const write = CanvasRenderingContext2D.prototype.fillText; window.T.early = 0;
    document.fonts.load = () => new Promise(done => setTimeout(() => { ready = true; done([]); }, 700));
    CanvasRenderingContext2D.prototype.fillText = function (...a) { if (!ready) window.T.early++; return write.apply(this, a); }; });
  await tap('image'); await until(() => window.T.shared);
  ok(`${label} Gerar imagem espera as letras do site`, await page.evaluate(() => !!window.T.shared && window.T.early === 0), await page.evaluate(() => window.T.early));
  await set('ok'); await page.evaluate(() => { document.fonts.load = () => new Promise(() => {}); });
  await tap('image'); await until(() => window.T.shared);
  const weak = await file(); ok(`${label} Gerar imagem sem esperar as letras para sempre (sinal fraco)`, weak.ok, JSON.stringify(weak));
  await set('NotAllowedError');
  const [saved] = await Promise.all([page.waitForEvent('download', {timeout: 15000}).catch(() => null), tap('image')]);
  ok(`${label} Gerar imagem: se o celular recusa compartilhar, baixa o arquivo`, !!saved && /^missal-diario-\d{4}-\d\d-\d\d\.png$/.test(saved.suggestedFilename()), await now());
  await set('AbortError'); await tap('image'); await until(() => window.T.shared); await page.waitForTimeout(500);
  ok(`${label} fechar o compartilhamento não mostra erro`, !(await now()).includes('Não foi'), await now());
  await set('ok'); await tap('share');
  ok(`${label} botão Compartilhar`, await until(() => (window.T.shared || {}).url === 'https://missaldiario.com.br/'), await now());
  await set('NotAllowedError'); await tap('share');
  ok(`${label} Compartilhar: sem a janela do celular, copia o endereço`, await until(() => window.T.copied === 'https://missaldiario.com.br/'
    && /Link do site/.test(document.getElementById('v3Toast').textContent)), await now());
  await set('ok'); await tap('install');
  ok(`${label} botão Instalar explica como`, await until(() => /Adicionar à/.test(document.getElementById('v3Toast').textContent)), await now());
  // Android: o navegador oferece a própria janela de instalação, uma vez só; se ela for recusada, vale a explicação.
  await set('ok'); await page.evaluate(() => { window.T.invite = no => { const e = new Event('beforeinstallprompt', {cancelable: true});
    e.prompt = () => { window.T.opened = (window.T.opened || 0) + 1; return no ? Promise.reject(new DOMException('teste', 'NotAllowedError')) : Promise.resolve({outcome: 'dismissed'}); };
    e.userChoice = Promise.resolve({outcome: 'dismissed'}); window.dispatchEvent(e); }; window.T.invite(false); });
  await tap('install'); await page.waitForTimeout(300); const asked = await page.evaluate(() => [window.T.opened, document.getElementById('v3Toast').textContent]);
  await tap('install'); const again = await until(() => /Adicionar à/.test(document.getElementById('v3Toast').textContent) && window.T.opened === 1);
  await page.evaluate(() => { document.getElementById('v3Toast').textContent = ''; window.T.invite(true); }); await tap('install');
  ok(`${label} Instalar abre a janela do Android uma vez e, se recusada, explica`, asked[0] === 1 && asked[1] === '' && again
    && await until(() => window.T.opened === 2 && /Adicionar à/.test(document.getElementById('v3Toast').textContent)), JSON.stringify([asked, again]) + await now());
  await set('ok'); await page.locator('#v3PixCopy').click();
  ok(`${label} chave Pix copiada é a que está escrita`, await until(() => window.T.copied && window.T.copied === document.querySelector('.v3-pixkey').textContent.trim()
    && /Chave Pix copiada/.test(document.getElementById('v3Toast').textContent)), await now());

  // O QR code do Pix é um desenho: se mudar sem querer, a doação falha ou vai para outra conta. Este foi lido e
  // conferido em 22/12/2026 (chave, nome e dígitos de controle). Se trocar de propósito, ler o novo e atualizar aqui.
  const qr = await page.evaluate(async () => { const h = await (await fetch('index.html', {cache: 'no-store'})).text(), i = h.indexOf('<svg class="v3-qr v3-qrcard"');
    return h.slice(i, h.indexOf('</svg>', i) + 6); });
  ok(`${label} QR code do Pix é o conferido`, require('crypto').createHash('sha256').update(qr).digest('hex') === PIX_QR
    && (await page.locator('.v3-pixkey').textContent()).trim() === PIX_KEY, qr.length + ' caracteres');

  // Calendário: mês anterior e próximo, escolher um dia do mês anterior e voltar para hoje.
  const title = () => page.locator('#v3CalTitle').innerText();
  await page.evaluate(() => window.scrollTo(0, 0)); await page.locator('#v3MonthBtn').click(); await page.waitForTimeout(400);
  const first = await title(); await page.locator('#v3CalPrev').click(); const before = await title();
  await page.locator('#v3CalNext').click(); const back = await title(); await page.locator('#v3CalPrev').click();
  ok(`${label} calendário: mês anterior e próximo`, before !== first && back === first, [first, before, back].join(' / '));
  const day = page.locator('#v3CalGrid button[data-date]').last(), key = await day.getAttribute('data-date');
  await day.click(); await page.waitForTimeout(500);
  const chosen = await page.evaluate(() => [window.currentDateKey, !!document.querySelector('.v3-sheet.open')]);
  ok(`${label} calendário: escolher um dia`, chosen[0] === key && !chosen[1], JSON.stringify([key, chosen]));
  await page.locator('#v3MonthBtn').click(); await page.waitForTimeout(400); await page.locator('#v3CalToday').click();
  ok(`${label} calendário: Ir para hoje`, await until(() => window.currentDateKey === getVisibleDates().filter(k => k <= brasiliaTodayKey()).pop()), await now());

  // 24/12: tocar em cada opção troca a Missa inteira, e nada fala da outra (com e sem o folheto do dia).
  const eve = await page.evaluate(() => Object.keys(window.MISSAL_DATA).filter(k => k.endsWith('-12-24')).pop() || '');
  if (eve) {
    const seen = [];
    for (const leaflet of [true, false]) {
      await page.evaluate(([k, keep]) => { if (!keep) { const d = window.MISSAL_DATA[k]; for (const f of ['folhetoUrl', 'folhetoDesktopUrl', 'folhetoMobileUrl']) delete d[f]; for (const t of d.tapes) delete t.verifiedByFolheto;
        d.note = d.liturgicalNote; } render(k); window.scrollTo(0, 0); }, [eve, leaflet]);
      for (const mass of ['morning', 'vigil', 'combined']) { await page.locator(`#v3Dec24 [data-dec24-mass="${mass}"]`).click(); await page.waitForTimeout(150);
        seen.push(await page.evaluate(m => { const both = m === 'combined', pages = [...document.querySelectorAll('#v3List .v3-num')].map(e => e.textContent), note = document.getElementById('v3NoteHome').textContent;
          return (document.querySelector('#v3Dec24 [aria-pressed="true"]').dataset.dec24Mass === m && pages.length === 5 && pages.some(x => / \/ /.test(x)) === both && (both || !/Escolher o prefácio/.test(note))) || m + ' ' + pages + ' ' + note; }, mass)); } }
    ok(`${label} 24/12: cada opção mostra só a Missa dela`, seen.every(x => x === true), JSON.stringify(seen.filter(x => x !== true)));
    await page.evaluate(() => render(getVisibleDates().filter(k => k <= brasiliaTodayKey()).pop()));
  }

  // Celular lento, dois toques seguidos na barra: vale o último.
  const twice = async (a, b) => { await page.evaluate(([x, y]) => { for (const t of [x, y]) document.querySelector(`.v3-gt[data-v3-tab="${t}"]`).click(); }, [a, b]); await page.waitForTimeout(500);
    return page.evaluate(() => `${document.body.classList.contains('v3-cel') ? 'cel' : 'home'}/${document.querySelector('.v3-gt[aria-current="page"]').dataset.v3Tab}`); };
  const taps = [await twice('cel', 'home'), await twice('home', 'cel'), await twice('cel', 'more')];
  await page.locator('#v3MoreSheet [data-v3-close]').click(); await page.locator('.v3-gt[data-v3-tab="home"]').click(); await page.waitForTimeout(400);
  ok(`${label} dois toques seguidos na barra: vale o último`, taps.join() === 'home/home,cel/cel,cel/more', taps.join());

  // Missas votivas: abrir uma, e o atalho "Hoje" leva até a certa.
  await tap('votive'); await page.waitForTimeout(500);
  await page.locator('#v3VotList details summary').first().click(); await page.waitForTimeout(200);
  const vot = await page.evaluate(() => { const l = document.getElementById('v3VotList'), d = l.querySelector('details'); return {n: l.querySelectorAll('details').length, open: d.open, rows: d.querySelectorAll('.v3-r').length, today: !!l.querySelector('[data-vot-go]')}; });
  ok(`${label} Missas votivas abrem com as cinco fitas`, vot.n > 280 && vot.open && vot.rows === 5, JSON.stringify(vot));
  if (vot.today) {
    await page.locator('#v3VotList [data-vot-go]').first().click();
    ok(`${label} Missas votivas: o atalho de hoje abre a Missa e mostra na tela`, await until(() => { const g = document.querySelector('#v3VotList [data-vot-go]'), d = document.getElementById(g.getAttribute('data-vot-go')), r = d.getBoundingClientRect();
      return d.open && r.top > 0 && r.top < innerHeight - 100 && d.querySelector('.v3-vtt b').textContent === g.textContent; }), JSON.stringify(vot));
  }
  const repeated = await page.evaluate(() => { const c = {}; for (const e of document.querySelectorAll('[id]')) c[e.id] = (c[e.id] || 0) + 1; return Object.keys(c).filter(k => c[k] > 1); });
  ok(`${label} nenhum endereço (id) repetido na página`, repeated.length === 0, repeated.join(' '));
  await page.locator('.v3-sheet.open [data-v3-close]').click(); await page.waitForTimeout(400);

  // Folheto sem internet: explica, em vez de abrir a tela de erro do navegador em outra aba. O segundo toque tenta assim mesmo.
  await page.evaluate(() => { window.T = {opened: [], net: false}; document.getElementById('v3Toast').textContent = ''; window.getDominicalLeafletUrl = () => 'https://arqbrasilia.com.br/folheto-de-teste.pdf';
    Object.defineProperty(navigator, 'onLine', {configurable: true, get: () => window.T.net}); HTMLAnchorElement.prototype.click = function () { window.T.opened.push(this.href); }; });
  const leaflet = async () => { await page.locator('.v3-gt[data-v3-tab="leaflet"]').click(); await page.waitForTimeout(200); return page.evaluate(() => [window.T.opened.length, document.getElementById('v3Toast').textContent]); };
  const offline = await leaflet(), insist = await leaflet(); await page.evaluate(() => { window.T.net = true; document.getElementById('v3Toast').textContent = ''; }); const online = await leaflet();
  ok(`${label} Folheto sem internet explica, e o segundo toque tenta`, offline[0] === 0 && /Sem internet/.test(offline[1]) && insist[0] === 1 && online[0] === 2 && online[1] === '', JSON.stringify([offline, insist, online]));
  ok(`${label} nenhum erro ao usar os botões`, errors.length === 0, errors.join(' | '));
  await b.close();
}

async function reducedMotion(browserType, label) {
  // "Reduzir movimento" ligado no aparelho: a página aparece de uma vez, e trocar o tema também.
  const b = await browserType.launch();
  const page = await b.newPage({viewport: {width: 390, height: 844}, reducedMotion: 'reduce'});
  await page.route(/cloudflareinsights\.com|fonts\.g/, r => r.abort());
  await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(900);
  const got = await page.evaluate(() => {
    const seen = () => ['v3Dot', 'v3Title', 'v3Quick', 'v3List'].map(id => getComputedStyle(document.getElementById(id)).visibility), body = document.body;
    body.classList.remove('v3-ready'); const before = seen(); body.classList.add('v3-ready'); const after = seen();
    const ink = () => getComputedStyle(document.querySelector('#v3List h3')).color, light = ink(); setMissalTheme('escuro'); const dark = ink(); setMissalTheme('claro');
    return {before, after, light, dark, moving: document.getAnimations().length};
  });
  ok(`${label} com "Reduzir movimento", tudo aparece de uma vez`, got.before.every(v => v === 'hidden') && got.after.every(v => v === 'visible') && got.light !== got.dark && got.moving === 0, JSON.stringify(got));
  await b.close();
}

async function weakSignal() {
  // Sinal fraco (ex.: dentro da igreja): com o site já salvo no aparelho, a
  // página abre com a cópia salva em poucos segundos, sem esperar a rede.
  const b = await chromium.launch();
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, timezoneId: 'America/Sao_Paulo'});
  await blockBeacon(ctx);
  await ctx.route('**/fonts.g*/**', r => r.abort());
  let slow = false;
  await ctx.route(ORIGIN + '**', async r => { if (slow) await new Promise(s => setTimeout(s, 20000)); r.continue().catch(() => {}); });
  const page = await ctx.newPage();
  await page.goto(URL, {waitUntil: 'load'}); await page.waitForTimeout(2500);
  await page.reload({waitUntil: 'load'}); await page.waitForTimeout(1000);
  slow = true; const t0 = Date.now(); let secs = 99;
  try {
    await page.reload({waitUntil: 'domcontentloaded', timeout: 60000});
    await page.waitForFunction(() => { const t = document.getElementById('v3Title'); return t && t.innerText.length > 3; }, {timeout: 60000});
    secs = (Date.now() - t0) / 1000;
  } catch (e) {}
  ok('sinal fraco: abre com a cópia salva em até 15 s (rede levando 20 s)', secs <= 15, secs.toFixed(1) + ' s');
  // Voltou ao site em outro dia, com o mesmo sinal fraco: o dia novo aparece na hora, sem tela em branco.
  await page.evaluate(() => { const next = addDaysKey(brasiliaTodayKey(), 1); window.brasiliaTodayKey = () => next; window.__mesma = next;
    document.dispatchEvent(new Event('visibilitychange')); });
  await page.waitForTimeout(900);
  const next = await page.evaluate(() => [window.__mesma, window.currentDateKey, document.getElementById('v3Title').textContent === getDisplayEntry(window.__mesma).celebration]).catch(e => [String(e)]);
  ok('sinal fraco: ao voltar em outro dia, mostra o dia novo na hora', !!next[0] && next[0] === next[1] && next[2] === true, JSON.stringify(next));
  await b.close();
}

(async () => {
  const engines = onlyChromium ? [[chromium, 'Chromium']] : [[chromium, 'Chromium'], [webkit, 'WebKit']];
  for (const [type, label] of engines) {
    await allDays(type, label, {width: 390, height: 844});
    await allDays(type, label, {width: 1280, height: 800});
    await phoneZoom(type, label);
    await tools(type, label);
    await reducedMotion(type, label);
    await noFrames(type, label);
  }
  await layoutShift(chromium, 'Chromium', {width: 390, height: 844});
  await layoutShift(chromium, 'Chromium', {width: 1350, height: 940});
  await serviceWorker();
  await savedCopyBeatsErrors();
  await leafletOfSelectedDay();
  await copiedText();
  await copyAndImageMatchScreen();
  await forcedDark();
  await barStaysReadable();
  await insideApps();
  await phoneOnItsSide();
  await installedOnIphone();
  await oldIphoneSpacing();
  await printedSheet();
  await backButton();
  await release();
  await lateRobot();
  await keepsPlace();
  await brokenPage();
  await weakSignal();
  console.log(`COMPORTAMENTO_FIM ${JSON.stringify({total, failures})}`);
  process.exit(failures ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
