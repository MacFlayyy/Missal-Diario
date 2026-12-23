/* A cópia salva no aparelho (sw.js), sem navegador: cada situação da rede e do armazenamento, com o relógio na mão. Leva menos de um segundo.
   O arquivo é lido de AUDIT_ORIGIN, se houver (é assim que analise/mutantes_pagina.cjs o estraga de propósito), ou daqui. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const SITE = 'https://missaldiario.com.br/', ARQUIVOS = ['index.html', 'data.js', 'status.js', 'devocoes.js', 'manifest.webmanifest', 'app-icon.svg', 'app-icon-180.png', 'app-icon-192.png', 'app-icon-512.png', 'brand-logo.png', 'brand-logo.webp'];
const resposta = (corpo, status = 200) => () => new Response(corpo, {status});
const cortada = () => new Response(new ReadableStream({start(c) { c.enqueue(new Uint8Array(3)); c.error(new Error('a internet caiu no meio')); }}));
const semRede = () => { throw new TypeError('sem internet'); };
const erro = nome => Object.assign(new Error(nome), {name: nome});

function aparelho(codigo, {salvo = {}, antigas = [], rede = resposta('da rede'), abrir, guardar, procurar, site = SITE} = {}) {
  const pedidos = [], relogio = [], ouvintes = {}, feito = [], gavetas = new Map(antigas.map(n => [n, new Map()])), NOME = /CACHE_NAME = "([^"]+)"/.exec(codigo)[1];
  if (Object.keys(salvo).length) gavetas.set(NOME, new Map(Object.entries(salvo).map(([a, corpo]) => [SITE + a, new Response(corpo)])));
  class Request { constructor(u, o = {}) { this.url = new URL(u, site).href; Object.assign(this, {method: 'GET', mode: 'no-cors'}, o); } }
  const fetch = async (r, o = {}) => { pedidos.push(`${r.method} ${r.url.replace(SITE, '/')}${o.cache || r.cache ? ' (' + (o.cache || r.cache) + ')' : ''}`); return rede(r); };
  const gaveta = m => ({
    addAll: async rs => { const vindas = await Promise.all(rs.map(async r => [r.url, await fetch(r)])); if (vindas.some(([, r]) => !r.ok)) throw new TypeError('um arquivo não veio'); if (guardar) throw guardar; for (const [u, r] of vindas) m.set(u, r); },
    put: async (u, r) => { if (guardar) throw guardar; m.set(u, r); }});
  const caches = {
    open: async n => { if (abrir) throw abrir; if (!gavetas.has(n)) gavetas.set(n, new Map()); return gaveta(gavetas.get(n)); },
    match: async u => { if (procurar) throw procurar; for (const m of gavetas.values()) if (m.has(u)) return m.get(u).clone(); return undefined; },
    keys: async () => [...gavetas.keys()], delete: async n => gavetas.delete(n)};
  const self = {registration: {scope: site}, location: {origin: new URL(site).origin}, addEventListener: (t, f) => { ouvintes[t] = f; }, skipWaiting: () => feito.push('entra já'), clients: {claim: async () => { feito.push('assume as páginas abertas'); }}};
  vm.runInNewContext(codigo, {self, caches, fetch, Request, Response, URL, Set, Promise, console, setTimeout: (f, ms) => { relogio.push([ms, f]); }});
  const evento = async (tipo, extra = {}) => {
    const esperas = []; let r; ouvintes[tipo]({waitUntil: p => esperas.push(p), respondWith: p => { r = p; }, ...extra});
    return {resposta: r, fim: () => Promise.all(esperas).then(() => 'terminou', e => 'falhou: ' + e.message)};
  };
  const descreve = async p => { if (!p) return 'deixa com o navegador'; const r = await p; return r ? `${r.status}${r.statusText ? ' ' + r.statusText : ''} ${JSON.stringify(await r.text())}` : 'nada'; };
  const guardado = async a => { const m = gavetas.get(NOME), r = m && m.get(SITE + a); return r ? JSON.stringify(await r.clone().text().catch(() => 'pela metade')) : 'nada'; };
  return {NOME, pedidos, relogio, feito, gavetas, evento, descreve, guardado, pede: (u, o) => evento('fetch', {request: new Request(u, o)})};
}

(async () => {
  const codigo = process.env.AUDIT_ORIGIN ? await (await globalThis.fetch(process.env.AUDIT_ORIGIN + 'sw.js')).text() : fs.readFileSync(path.join(__dirname, '..', 'sw.js'), 'utf8');
  let falhas = 0; const ok = (titulo, certo, veio) => { if (certo !== veio) falhas++; console.log(certo === veio ? `OK ${titulo}` : `FAIL ${titulo}\n  era: ${certo}\n  veio: ${veio}`); };
  const com = o => aparelho(codigo, o), quieto = p => p.catch(() => {});
  let a, e;

  // ---------- instalar e assumir ----------
  a = com(); e = await a.evento('install');
  ok('instalar: guarda todos os arquivos do site, perguntando ao servidor o que mudou', 'terminou | entra já | / ' + ARQUIVOS.join(' ') + ' | true', `${await e.fim()} | ${a.feito} | ${[...a.gavetas.get(a.NOME).keys()].map(u => u.replace(SITE, '') || '/').join(' ')} | ${a.pedidos.every(p => p.endsWith('(no-cache)'))}`);
  a = com({guardar: erro('QuotaExceededError')}); e = await a.evento('install'); ok('instalar sem espaço no aparelho: a versão nova entra assim mesmo', 'terminou | entra já', `${await e.fim()} | ${a.feito}`);
  a = com({rede: semRede}); e = await a.evento('install'); ok('instalar com a internet caindo no meio: desiste, e o navegador tenta depois', 'falhou: sem internet', await e.fim());
  a = com({rede: r => new Response('x', {status: r.url.endsWith('data.js') ? 503 : 200})}); e = await a.evento('install'); ok('instalar com um arquivo faltando no servidor: desiste', 'falhou: um arquivo não veio', await e.fim());
  a = com({antigas: ['missal-diario-20261001-velha', 'missal-diario-20261101-velha', 'de-outro-site'], salvo: {'index.html': 'nova'}}); e = await a.evento('activate');
  ok('assumir: apaga só as versões antigas do Missal', `terminou | de-outro-site,${a.NOME} | assume as páginas abertas`, `${await e.fim()} | ${[...a.gavetas.keys()]} | ${a.feito}`);

  // ---------- com que pedidos ela se mete ----------
  ok('o nome da gaveta traz a versão do dia', 'true', String(/^missal-diario-\d{8}-[0-9a-f]{12}$/.test(com().NOME)));
  { const cada = []; for (const x of ARQUIVOS) { a = com({rede: semRede, salvo: {[x]: 'salvo ' + x}}); e = await a.pede(x + '?v=9'); cada.push(await a.descreve(e.resposta)); }
    ok('cada arquivo da base abre sem internet', ARQUIVOS.map(x => `200 "salvo ${x}"`).join(), cada.join()); }
  for (const [titulo, url, op, certo] of [
    ['página inicial', '', {}, '200 "da rede"'], ['página com ?data=', '?data=2026-12-25', {mode: 'navigate'}, '200 "da rede"'], ['data.js com a versão', 'data.js?v=1', {}, '200 "da rede"'],
    ['envio (POST)', '', {method: 'POST'}, 'deixa com o navegador'], ['outro site', 'https://arqbrasilia.com.br/data.js', {}, 'deixa com o navegador'], ['arquivo que não é da base', 'og-image.jpg', {}, 'deixa com o navegador'],
    ['pasta de baixo', 'scripts/data.js', {}, 'deixa com o navegador']]) { a = com(); e = await a.pede(url, op); ok('pedido: ' + titulo, certo, await a.descreve(e.resposta)); }
  a = com({site: SITE + 'Missal-Diario/'}); e = await a.evento('fetch', {request: {url: SITE + 'data.js', method: 'GET', mode: 'no-cors'}}); ok('pedido fora da pasta do site (endereço antigo, github.io)', 'deixa com o navegador', await a.descreve(e.resposta));
  a = com({site: SITE + 'Missal-Diario/'}); e = await a.evento('fetch', {request: {url: SITE + 'Missal-Diario/', method: 'GET', mode: 'navigate'}}); ok('pedido dentro da pasta do site', '200 "da rede"', await a.descreve(e.resposta));

  // ---------- a rede primeiro ----------
  a = com({salvo: {'data.js': 'salva'}}); e = await a.pede('data.js?v=2');
  ok('com internet: mostra o da rede, sem guardar cópia velha do navegador', '200 "da rede" | GET /data.js?v=2 (no-store)', `${await a.descreve(e.resposta)} | ${a.pedidos}`); await e.fim();
  ok('com internet: a cópia salva passa a ser a nova, sem o "?v="', '"da rede"', await a.guardado('data.js'));
  a = com({salvo: {'index.html': 'salva'}}); e = await a.pede('?instagram=1', {mode: 'navigate'}); await a.descreve(e.resposta); await e.fim(); ok('a página aberta com qualquer endereço guarda uma cópia só', '"da rede" | 1', `${await a.guardado('index.html')} | ${a.gavetas.get(a.NOME).size}`);
  for (const [titulo, op] of [['sem internet', {rede: semRede}], ['página de erro 404', {rede: resposta('erro', 404)}], ['página de erro 503', {rede: resposta('erro', 503)}], ['download cortado no meio', {rede: cortada}]]) {
    a = com({salvo: {'data.js': 'salva'}, ...op}); e = await a.pede('data.js'); const r = await a.descreve(e.resposta); await e.fim(); ok(`${titulo}: vale a cópia salva, e ela não se estraga`, '200 "salva" | "salva"', `${r} | ${await a.guardado('data.js')}`);
  }
  a = com({salvo: {'data.js': 'salva'}, guardar: erro('QuotaExceededError')}); e = await a.pede('data.js'); ok('sem espaço: mostra o arquivo novo assim mesmo', '200 "da rede" | terminou', `${await a.descreve(e.resposta)} | ${await e.fim()}`);
  a = com({abrir: erro('SecurityError'), procurar: erro('SecurityError')}); e = await a.pede('data.js'); ok('armazenamento bloqueado: mostra o da rede', '200 "da rede" | terminou', `${await a.descreve(e.resposta)} | ${await e.fim()}`);
  a = com({abrir: erro('SecurityError'), procurar: erro('SecurityError'), rede: semRede}); e = await a.pede('data.js'); ok('armazenamento bloqueado e sem internet: diz que está sem internet, sem quebrar', '503 Offline "Offline" | terminou', `${await a.descreve(e.resposta)} | ${await e.fim()}`);

  // ---------- sinal fraco ----------
  { let chega; const lenta = () => new Promise(r => { chega = () => r(new Response('chegou tarde')); });
    a = com({salvo: {'data.js': 'salva'}, rede: lenta}); e = await a.pede('data.js'); let pronta = false; quieto(e.resposta.then(() => { pronta = true; })); await new Promise(r => setTimeout(r, 20));
    ok('sinal fraco: espera a rede por 4 segundos', 'false | 4000', `${pronta} | ${a.relogio.map(x => x[0])}`);
    a.relogio[0][1](); ok('sinal fraco: depois de 4 segundos, mostra a cópia salva', '200 "salva"', await a.descreve(e.resposta));
    chega(); await e.fim(); ok('sinal fraco: o que chega depois fica guardado para a próxima vez', '"chegou tarde"', await a.guardado('data.js'));
    a = com({rede: lenta}); e = await a.pede('data.js'); await new Promise(r => setTimeout(r, 20)); const semPressa = a.relogio.length; chega(); ok('sinal fraco, sem cópia salva: espera a rede o quanto for', '0 | 200 "chegou tarde"', `${semPressa} | ${await a.descreve(e.resposta)}`); }

  // ---------- sem cópia salva do que foi pedido ----------
  a = com({rede: resposta('erro', 404)}); e = await a.pede('data.js'); ok('erro do servidor, sem cópia: mostra o erro', '404 "erro"', await a.descreve(e.resposta)); await e.fim(); ok('erro do servidor nunca vira cópia salva', 'nada', await a.guardado('data.js'));
  a = com({rede: semRede, salvo: {'index.html': 'página salva'}}); e = await a.pede('data.js'); ok('sem internet e sem cópia do arquivo: "Offline"', '503 Offline "Offline"', await a.descreve(e.resposta));
  a = com({rede: semRede}); e = await a.pede('', {mode: 'navigate'}); ok('sem internet e sem nada salvo: "Offline"', '503 Offline "Offline"', await a.descreve(e.resposta));
  console.log(falhas ? `${falhas} FALHA(S)` : 'PASSOU cópia salva no aparelho: instalar, trocar de versão, rede, sinal fraco, erro do servidor e armazenamento cheio ou bloqueado');
  process.exit(falhas ? 1 : 0);
})().catch(e => { console.log('FAIL o teste parou no meio:', e); process.exit(1); });
