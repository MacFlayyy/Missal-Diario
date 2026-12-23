// Quem tem salva QUALQUER versão já publicada recebe a atual? Para cada versão antiga (do histórico do Git): instala no
// navegador, publica a atual por cima e confere: abrir de novo, voltar para a página que ficou aberta, e abrir sem internet.
// Uso: versoes_antigas.cjs REPOSITÓRIO [motor] [parte/total] [desde]      (o repositório precisa do histórico completo)
const http = require('http'), fs = require('fs'), path = require('path'), {execFileSync} = require('child_process');
const {pw, relatorio, rodar} = require('./comum.cjs');
const [repo, motor = 'chromium', fatia = '1/1', desde = '2026-11-13'] = process.argv.slice(2), git = (...a) => execFileSync('git', ['-C', repo, ...a], {maxBuffer: 1 << 28});
const TIPOS = {'.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.webmanifest': 'application/manifest+json', '.png': 'image/png', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.ico': 'image/x-icon'};
rodar(async () => {
  const r = relatorio('versões antigas ' + motor), [parte, total] = fatia.split('/').map(Number), porta = 8900 + parte;
  const vistas = new Set(), versoes = git('log', '--format=%h|%ad|%s', '--date=format:%d/%m %H:%M', '--since=' + desde, '--', 'sw.js').toString().trim().split('\n').map(l => l.split('|')).filter(([h]) => { const v = (git('show', h + ':sw.js').toString().match(/missal-diario-[\w-]+/) || [h])[0]; return !vistas.has(v) && vistas.add(v); }).filter((_, i) => i % total === parte - 1);
  let commit = null;   // commit null = versão atual (arquivos do repositório como estão)
  // Os ícones são gerados na publicação e não ficam no Git: vêm da pasta (ou da cópia em IMAGENS).
  const pronto = nome => { for (const d of [repo, process.env.IMAGENS].filter(Boolean)) if (fs.existsSync(path.join(d, nome))) return fs.readFileSync(path.join(d, nome)); return null; };
  const guardado = new Map(), arquivo = nome => { if (!commit || /\.(png|webp|ico)$/.test(nome)) return pronto(nome); const k = commit + ':' + nome; if (!guardado.has(k)) { try { guardado.set(k, execFileSync('git', ['-C', repo, 'show', k], {maxBuffer: 1 << 28, stdio: ['ignore', 'pipe', 'ignore']})); } catch (e) { guardado.set(k, null); } } return guardado.get(k); };
  const S = http.createServer((q, s) => { let u = decodeURIComponent(q.url.split('?')[0]).slice(1); if (!u) u = 'index.html'; const b = arquivo(u);
    if (!b) { s.writeHead(404); return s.end('404'); } s.writeHead(200, {'Content-Type': TIPOS[path.extname(u)] || 'text/plain', 'Cache-Control': 'max-age=600', 'Content-Length': b.length}); s.end(b); });
  // Sem internet = servidor desligado de verdade. (Aceitar e cortar a conexão derruba o WebKit do Linux, até numa página de 10 linhas.)
  const conexoes = new Set(); S.on('connection', c => { conexoes.add(c); c.on('close', () => conexoes.delete(c)); });
  const liga = () => S.listening ? 0 : new Promise(k => S.listen(porta, '127.0.0.1', k)), desliga = () => new Promise(k => { S.close(k); for (const c of conexoes) c.destroy(); });
  await liga(); const O = `http://127.0.0.1:${porta}/`, b = await pw[motor].launch();
  const versaoDe = html => (String(html).match(/data\.js\?v=([\w-]+)/) || [])[1], ATUAL = versaoDe(arquivo('index.html'));
  const ver = p => p.evaluate(() => ({v: ((document.querySelector('script[src*="data.js"]') || {}).src || '').split('v=')[1] || '', dados: typeof window.MISSAL_DATA === 'object' ? Object.keys(window.MISSAL_DATA).length : 0, titulo: ((document.getElementById('v3Title') || {}).textContent || document.title).slice(0, 50), aba: !!document.querySelector('.v3-gt,.v3-hb')})).catch(e => ({erro: e.message.slice(0, 80)}));
  const chega = async (p, ms) => { const t = Date.now(); let e; do { e = await ver(p); if (e.v === ATUAL && e.dados > 30) return [true, Date.now() - t, e]; await p.waitForTimeout(250); } while (Date.now() - t < ms); return [false, ms, e]; };
  console.log(`${versoes.length} versões antigas; atual ${ATUAL}`); const tempos = {abrir: [], aberta: []};
  for (const [h, quando, titulo] of versoes) {
    commit = h; await liga(); const c = await b.newContext({viewport: {width: 390, height: 844}, timezoneId: 'America/Sao_Paulo'}); await c.route(/fonts\.g|arqbrasilia/, q => q.abort()); await c.route(/cloudflare/, q => q.fulfill({contentType: 'text/javascript', headers: {'Access-Control-Allow-Origin': '*'}, body: ''})); const erros = [];
    try {
      let trocou = false; const p = await c.newPage(); p.on('pageerror', e => { if (trocou) erros.push(e.message); }); /* erro do código antigo não conta */ await p.goto(O, {waitUntil: 'load'}); await p.evaluate(() => Promise.race([navigator.serviceWorker.ready.then(() => 1), new Promise((_, n) => setTimeout(() => n(new Error('o guardador de cópias antigo não instalou')), 12000))])); await p.waitForTimeout(500); await p.reload({waitUntil: 'load'}); await p.waitForTimeout(500);
      const antes = await ver(p); if (antes.v === ATUAL) console.log('  (igual à atual) ' + h);
      commit = null;   // sai a versão atual
      const nova = await c.newPage(); nova.on('pageerror', e => erros.push(e.message)); await nova.goto(O, {waitUntil: 'load'}); const [ok1, t1, e1] = await chega(nova, 15000); tempos.abrir.push(t1);
      if (!ok1) r.problema(`${h} (${quando}) ao abrir de novo continua em ${JSON.stringify(e1)} — ${titulo.slice(0, 60)}`);
      await p.bringToFront(); await p.evaluate(() => { document.dispatchEvent(new Event('visibilitychange')); window.dispatchEvent(new Event('focus')); }).catch(() => {}); const [ok2, t2, e2] = await chega(p, 75000); trocou = true; tempos.aberta.push(t2);
      if (!ok2) r.problema(`${h} (${quando}) a página que ficou aberta não se atualizou em 75 s: ${JSON.stringify(e2)} — ${titulo.slice(0, 60)}`);
      await nova.reload({waitUntil: 'load'}).catch(() => {}); await nova.waitForTimeout(700); await desliga(); const fora = await c.newPage(); await fora.goto(O, {waitUntil: 'load', timeout: 20000}).catch(() => {}); const [ok3, , e3] = await chega(fora, 6000);
      if (!ok3) r.problema(`${h} (${quando}) sem internet, depois de atualizar, abre ${JSON.stringify(e3)}`);
      const novos = erros.filter(x => !/status|devocoes/.test(x)); if (novos.length) r.problema(`${h} (${quando}) erro na página: ${novos.slice(0, 2).join(' | ')}`);
    } catch (e) { r.problema(`${h} (${quando}) o teste parou: ${e.message.split('\n')[0]}`); }
    await c.close(); guardado.clear();
  }
  const max = l => l.length ? Math.max(...l) : 0; r.fim(`${versoes.length} versões; ao abrir, até ${max(tempos.abrir)} ms; página que estava aberta, até ${max(tempos.aberta)} ms`); await b.close();
});
