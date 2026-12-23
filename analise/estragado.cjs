// O site estragado de propósito: dados faltando ou com símbolos, preferências corrompidas, endereço estranho, relógio que pula,
// botões sem internet. Nada pode travar a página, injetar código nem mostrar "undefined" para quem está lendo.
// Uso: estragado.cjs [motor] [quantas mudanças nos dados]
const {pw, ORIGEM, PAGINA, contexto, abrir, relatorio, rodar} = require('./comum.cjs');
const [motor = 'chromium', QTD = '1500'] = process.argv.slice(2);
rodar(async () => {
  const r = relatorio('estragado ' + motor), b = await pw[motor].launch();
  // 1. Dados: muda um campo por vez, em um dia sorteado, e monta o dia nas duas telas, no texto copiado e no calendário.
  {
    const c = await contexto(b), p = await abrir(c); let feitas = 0;
    while (feitas < +QTD) {
      const n = Math.min(100, +QTD - feitas);
      const ruins = await p.evaluate(async ({n, semente}) => {
        let s = semente; const R = () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296, de = a => a[Math.floor(R() * a.length)];
        const VALORES = [['sem o campo'], ['nulo', null], ['vazio', ''], ['número', 7], ['código', '<img src=x onerror="window.INVADIU=1"><b>oi</b>'], ['aspas', `"'\`</p></div>&lt;&amp;`], ['enorme', 'Muito comprido '.repeat(30)], ['palavra enorme', 'Santíssimo'.repeat(14)], ['lista vazia', []], ['objeto', {}]];
        const out = [], dias = Object.keys(MISSAL_DATA).sort();
        const caminhos = (o, pre = []) => o && typeof o === 'object' ? Object.keys(o).flatMap(k => [[...pre, k], ...caminhos(o[k], [...pre, k])]) : [];
        for (let i = 0; i < n; i++) {
          const dia = de(dias), original = MISSAL_DATA[dia], copia = JSON.parse(JSON.stringify(original)), alvo = de(caminhos(copia)), [nome, valor] = de(VALORES);
          let o = copia; for (const k of alvo.slice(0, -1)) o = o[k]; if (nome === 'sem o campo') { if (Array.isArray(o)) o.splice(+alvo.at(-1), 1); else delete o[alvo.at(-1)]; } else o[alvo.at(-1)] = valor;
          MISSAL_DATA[dia] = copia; window.INVADIU = 0; const antes = (window.ERROS_JS = window.ERROS_JS || []).length; let falha = '';
          for (const [onde, faz] of [['início', () => { render(dia); v3SetView('home'); }], ['celebração', () => v3SetView('cel')], ['texto copiado', () => buildDetailedCopyText()]]) {
            try { const t = faz(); await 0; const lido = onde === 'texto copiado' ? String(t) : document.getElementById('v3').innerText;
              const lixo = lido.match(/undefined|\bnull\b|NaN|\[object|Invalid Date/); if (lixo) falha = falha || `${onde}: aparece "${lixo[0]}" em “${lido.slice(Math.max(0, lixo.index - 40), lixo.index + 30).replace(/\s+/g, ' ')}”`;
              if (onde === 'início' && document.querySelectorAll('#v3List .v3-r').length < 3) falha = falha || 'início: sumiram as marcações';
              if (nome !== 'enorme' && nome !== 'palavra enorme' ? false : document.documentElement.scrollWidth > innerWidth + 1) falha = falha || `${onde}: passa da borda`;
            } catch (e) { falha = falha || `${onde}: erro ${e.message}`; }
          }
          await new Promise(k => setTimeout(k, 0)); if (window.INVADIU) falha = 'CÓDIGO DE FORA EXECUTADO';
          MISSAL_DATA[dia] = original; if (falha) out.push(`dado ${alvo.filter(k => k !== dia).join('.').replace(/\.\d+/g, '.#')} = ${nome}: ${falha}`);
        }
        render(getVisibleDates().pop()); v3SetView('home'); return out; }, {n, semente: 1000 + feitas * 7919});
      feitas += n; const vistos = r.vistos = r.vistos || new Map(); for (const x of ruins) { if (!vistos.has(x)) { vistos.set(x, 0); } vistos.set(x, vistos.get(x) + 1); }
    }
    // Defeito daqui é executar código que veio nos dados. O dado sem pé nem cabeça, que quebra a tela, não pode nem ser publicado: isso é com o porteiro.py.
    let quebram = 0; for (const [x, n] of r.vistos) { if (/CÓDIGO DE FORA/.test(x)) r.problema(`${x} (${n}×)`); else quebram += n; }
    console.log(`  ${feitas} estragos nos dados: ${quebram} mudariam a tela, e o porteiro.py confere que eles não são publicados`); if (p.erros.length) r.problema('erros soltos: ' + [...new Set(p.erros)].slice(0, 4).join(' | ')); await c.close();
  }
  // 2. Preferências corrompidas no aparelho, armazenamento cheio ou proibido.
  for (const [nome, prepara] of [
    ['tema inválido', () => localStorage.setItem('missalTheme', '{"x":')], ['tudo com lixo', () => { for (const s of [localStorage, sessionStorage]) for (const k of (window.name || '').split('|').filter(Boolean)) s.setItem(k, '%%%{[')}],
    ['armazenamento cheio', () => { Storage.prototype.setItem = () => { throw new DOMException('cheio', 'QuotaExceededError'); }; }], ['armazenamento proibido', () => { for (const k of ['localStorage', 'sessionStorage']) Object.defineProperty(window, k, {get() { throw new DOMException('proibido', 'SecurityError'); }}); }]]) {
    const c = await contexto(b), fonte = await (await c.request.get(PAGINA)).text(), chaves = [...new Set([...fonte.matchAll(/(?:KEY|key|Key)\s*=\s*"(missal[\w:-]*)"/g)].map(m => m[1]).concat([...fonte.matchAll(/(?:local|session)Storage\.\w+\("([^"]+)"/g)].map(m => m[1])))];
    await c.addInitScript(k => { window.name = k; }, chaves.join('|')); await c.addInitScript(prepara); const p = await abrir(c);
    const e = await p.evaluate(async () => { const w = ms => new Promise(k => setTimeout(k, ms)); const o = {titulo: document.getElementById('v3Title').textContent, linhas: document.querySelectorAll('#v3List .v3-r').length}; window.setMissalTheme('escuro'); await w(50); o.escuro = document.documentElement.classList.contains('theme-dark'); window.setMissalTheme('claro'); await w(50); o.claro = !document.documentElement.classList.contains('theme-dark'); return o; }).catch(x => ({erro: x.message.slice(0, 120)}));
    if (e.linhas !== 5 || !e.escuro || !e.claro || p.erros.length) r.problema(`${nome} [${chaves.join(', ')}]: ${JSON.stringify(e)} ${p.erros.slice(0, 2).join(' | ')}`); await c.close();
  }
  // 3. Endereços que chegam de fora (rede social, busca, link cortado).
  for (const fim of ['', '?utm_source=ig&fbclid=abc', 'index.html?x=<script>window.INVADIU=1</script>', 'index.html#v3Title', 'index.html#nada', 'index.html?dia=2026-12-25', 'index.html#:~:text=Missal', 'index.html?a=%E0%A4%A', 'index.html?'.padEnd(3000, 'a')]) {
    const c = await contexto(b), p = await abrir(c, {endereco: ORIGEM + fim}).catch(e => ({falhou: e.message})); if (p.falhou) { r.problema(`endereço …/${fim.slice(0, 40)}: não abriu`); await c.close(); continue; }
    const e = await p.evaluate(() => ({linhas: document.querySelectorAll('#v3List .v3-r').length, invadiu: !!window.INVADIU, topo: scrollY})).catch(x => ({erro: x.message.slice(0, 80)})); if (e.linhas !== 5 || e.invadiu || p.erros.length) r.problema(`endereço …/${fim.slice(0, 40)}: ${JSON.stringify(e)} ${p.erros.join(' | ')}`); await c.close();
  }
  // 4. Relógio do aparelho que pula com o site aberto (viagem, bateria que acabou, ajuste à mão).
  for (const [nome, para] of [['um mês para a frente', '2027-01-23T10:00:00-03:00'], ['um ano para trás', '2025-12-23T10:00:00-03:00'], ['1970', '1970-01-01T00:00:10-03:00'], ['2099', '2099-05-05T12:00:00-03:00']]) {
    const c = await contexto(b), p = await c.newPage(); p.erros = []; p.on('pageerror', e => p.erros.push(e.message)); await p.clock.install({time: new Date()}); await p.goto(PAGINA); await p.clock.runFor(1500); await p.clock.setSystemTime(new Date(para));
    await p.evaluate(() => { document.dispatchEvent(new Event('visibilitychange')); window.dispatchEvent(new Event('focus')); }); await p.clock.runFor(90000); await p.waitForTimeout(400);
    const e = await p.evaluate(() => ({titulo: (document.getElementById('v3Title') || {}).textContent, linhas: document.querySelectorAll('#v3List .v3-r').length, vazio: !!document.querySelector('.v3-empty'), dia: window.currentDateKey})).catch(x => ({erro: x.message.slice(0, 80)}));
    if ((e.linhas !== 5 && !e.vazio) || p.erros.length) r.problema(`relógio ${nome}: ${JSON.stringify(e)} ${p.erros.slice(0, 2).join(' | ')}`); else console.log(`  relógio ${nome}: ${JSON.stringify(e)}`); await c.close();
  }
  // 5. Cada botão sem internet, com o site salvo no aparelho.
  if (motor === 'chromium') {
    const c = await contexto(b, {serviceWorkers: 'allow'}), p = await abrir(c); await p.evaluate(() => navigator.serviceWorker.ready.then(() => 1)); await p.waitForTimeout(800); await p.reload(); await p.waitForTimeout(800); await c.setOffline(true); await p.reload({waitUntil: 'load'}); await p.waitForTimeout(900);
    const abas = []; c.on('page', q => abas.push(q)); await p.evaluate(() => { window.AVISOS = []; new MutationObserver(() => window.AVISOS.push(document.getElementById('v3Toast').textContent)).observe(document.getElementById('v3Toast'), {childList: true, characterData: true, subtree: true}); try { delete Navigator.prototype.share; } catch (e) { } });
    for (const acao of ['copy', 'image', 'share', 'install', 'votive', 'leaflet']) {
      abas.length = 0; await p.evaluate(() => { window.AVISOS.length = 0; }); const alvo = acao === 'leaflet' ? '.v3-gt[data-v3-tab="leaflet"]' : `#v3MoreSheet [data-v3-act="${acao}"]`; if (acao !== 'leaflet') { await p.locator('.v3-gt[data-v3-tab="more"]').click(); await p.waitForTimeout(350); }
      const baixou = p.waitForEvent('download', {timeout: 6000}).catch(() => null); await p.locator(alvo).click({timeout: 4000}).catch(e => r.problema(`sem internet, ${acao}: não deu para tocar`)); const d = acao === 'image' ? await baixou : null; await p.waitForTimeout(900);
      const e = await p.evaluate(() => ({avisos: window.AVISOS.filter(Boolean), votivas: document.querySelectorAll('#v3VotList details').length, janela: (document.querySelector('.v3-sheet.open') || {}).id}));
      console.log(`  sem internet, ${acao}: ${JSON.stringify(e.avisos)}${d ? ' baixou ' + d.suggestedFilename() : ''}${acao === 'votive' ? ' votivas ' + e.votivas : ''}${abas.length ? ' abriu outra aba' : ''}`);
      if (acao === 'votive' && e.votivas < 200) r.problema('sem internet: Missas votivas incompletas'); if (acao !== 'votive' && !e.avisos.length && !d && !abas.length) r.problema(`sem internet, ${acao}: nada acontece e nada é explicado`);
      for (const q of abas) await q.close().catch(() => {}); await p.keyboard.press('Escape'); await p.waitForTimeout(350);
    }
    if (p.erros.length) r.problema('sem internet: ' + p.erros.join(' | ')); await c.close();
  }
  r.fim(QTD + ' mudanças nos dados'); await b.close();
});
