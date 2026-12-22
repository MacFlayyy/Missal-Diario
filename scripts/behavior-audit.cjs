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
   Sai com código 1 se qualquer verificação falhar. */
// Permite simular rede lenta também nas buscas feitas pelo Service Worker.
process.env.PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS = '1';
const {chromium, webkit} = require('playwright');
const ORIGIN = process.env.AUDIT_ORIGIN || 'http://127.0.0.1:8765/';
const URL = ORIGIN + 'index.html';
const onlyChromium = process.env.AUDIT_CHROMIUM_ONLY === '1';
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
  await b.close();
}

(async () => {
  const engines = onlyChromium ? [[chromium, 'Chromium']] : [[chromium, 'Chromium'], [webkit, 'WebKit']];
  for (const [type, label] of engines) {
    await allDays(type, label, {width: 390, height: 844});
    await allDays(type, label, {width: 1280, height: 800});
    await phoneZoom(type, label);
  }
  await layoutShift(chromium, 'Chromium', {width: 390, height: 844});
  await layoutShift(chromium, 'Chromium', {width: 1350, height: 940});
  await serviceWorker();
  await leafletOfSelectedDay();
  await copiedText();
  await backButton();
  await release();
  await lateRobot();
  await weakSignal();
  console.log(`COMPORTAMENTO_FIM ${JSON.stringify({total, failures})}`);
  process.exit(failures ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
