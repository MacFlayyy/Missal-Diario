/* Retrato do site (Chromium). Abre a página com dias de exemplo, sempre os mesmos (retrato/exemplos.json), usa como uma pessoa
   usaria e anota TUDO: cada palavra, etiqueta, cor e botão da tela, o que o leitor de tela lê, o texto copiado, os avisos (e quanto
   tempo ficam), os links que abre e cada traço da imagem de compartilhar. Compara com retrato/esperado.txt, que foi conferido à mão.
   As outras auditorias dizem se algo está errado; esta diz se QUALQUER coisa mudou, mesmo o que ninguém pensou em testar.
   Mudou de propósito?  node scripts/retrato-audit.cjs --gravar  e leia a diferença no Git antes de publicar.
   Os exemplos não são o calendário do site: ficam congelados para o retrato só mudar quando a página muda. */
const fs = require('fs'), path = require('path'), {chromium} = require('playwright');
const ORIGIN = process.env.AUDIT_ORIGIN || 'http://127.0.0.1:8765/', PASTA = path.join(__dirname, 'retrato');
const {dias, devocoes} = JSON.parse(fs.readFileSync(path.join(PASTA, 'exemplos.json'), 'utf8'));
const GRAVAR = process.argv.includes('--gravar'), ESPERADO = path.join(PASTA, 'esperado.txt');
const CELULAR = {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}, COMPUTADOR = {viewport: {width: 1280, height: 800}};
const PDF = 'https://arqbrasilia.com.br/wp-content/uploads/2026/12/';

/* ---------- dentro da página: anota o que ela faz ---------- */
function gravador() {
  const feito = window.__feito = [], nome = el => el.id ? '#' + el.id : el.tagName.toLowerCase() + (el.dataset && el.dataset.tape ? '[' + el.dataset.tape + ']' : ''), n = v => typeof v === 'number' ? Math.round(v) : v;
  HTMLAnchorElement.prototype.click = function () { feito.push(`abre ${this.href.replace(/^blob:.*/, 'blob')} | target=${this.target} rel=${this.rel} download=${this.download}`); };
  window.open = (...a) => { feito.push('janela nova ' + a.join(' ')); return null; };
  Element.prototype.scrollIntoView = function (o) { feito.push(`rola até ${nome(this)} ${JSON.stringify(o)}`); };
  window.scrollTo = (...a) => { feito.push('rola para ' + JSON.stringify(a)); };
  // (O relógio da página é de mentira; esta espera é por um quadro de verdade, em que o navegador acerta o foco e as cores.)
  const animar = Element.prototype.animate; window.__quadro = () => animar.call(document.documentElement, [{}, {}], 1).finished.then(() => 1);
  Element.prototype.animate = function (q, o) { feito.push(`anima ${nome(this)} ${JSON.stringify(q)} ${JSON.stringify(o)}`); return {cancel() {}, finished: Promise.resolve()}; };
  Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: async t => { if (window.__recusa) throw new Error('não'); feito.push(...('copia: ' + t).split('\n').map((l, i) => i ? '       ' + l : l)); }}});
  document.execCommand = c => { const a = document.activeElement || {}; feito.push(`comando ${c}: ${String(a.value || '').slice(a.selectionStart, a.selectionEnd).split('\n')[0]}`); return !window.__recusa; };
  const manda = async d => { feito.push('compartilha ' + JSON.stringify({...d, files: d.files && d.files.map(f => f.name + ' ' + f.type)})); if (window.__desiste) throw Object.assign(new Error('desistiu'), {name: window.__desiste}); };
  if (!window.__semCompartilhar) { navigator.share = manda; navigator.canShare = () => window.__compartilha !== 'só links'; if (window.__compartilha === 'sem canShare') { delete navigator.canShare; delete Navigator.prototype.canShare; } } else { delete Navigator.prototype.share; delete Navigator.prototype.canShare; }
  // Imagem de compartilhar: cada traço, com a cor, a letra e o lugar.
  const P = CanvasRenderingContext2D.prototype, caminho = new WeakMap(), degrade = new WeakMap(), desenho = window.__desenho = [];
  for (const [m, curto] of Object.entries({moveTo: 'M', lineTo: 'L', arcTo: 'canto ', arc: 'círculo ', rect: 'rect ', closePath: 'Z', quadraticCurveTo: 'Q', bezierCurveTo: 'C', roundRect: 'rr '})) if (P[m]) {
    const f = P[m]; P[m] = function (...a) { caminho.set(this, (caminho.get(this) || '') + ` ${curto}${a.map(n).join(',')}`); return f.apply(this, a); };
  }
  // A largura do texto muda um pouco de um navegador para outro; aqui é sempre a mesma conta (a de verdade é conferida em analise/nomes_imagem.cjs).
  P.measureText = function (t) { return {width: String(t).length * parseFloat(/([\d.]+)px/.exec(this.font)[1]) * 0.46}; };
  const comeca = P.beginPath; P.beginPath = function () { caminho.set(this, ''); return comeca.call(this); };
  const linear = P.createLinearGradient, para = CanvasGradient.prototype.addColorStop;
  P.createLinearGradient = function (...a) { const g = linear.apply(this, a); degrade.set(g, `degradê(${a.map(n).join(',')})`); return g; };
  CanvasGradient.prototype.addColorStop = function (p, c) { degrade.set(this, `${degrade.get(this)} ${p}=${c}`); return para.call(this, p, c); };
  const tinta = v => typeof v === 'string' ? v : degrade.get(v) || '?', letra = c => `${c.font.replace(/,.*/, '').replace(/"/g, '')}${c.letterSpacing && c.letterSpacing !== '0px' ? ' espaço ' + c.letterSpacing : ''}${/start|left/.test(c.textAlign) ? '' : ' ' + c.textAlign}${c.textBaseline === 'alphabetic' ? '' : ' ' + c.textBaseline}`;
  const extra = c => (c.globalAlpha !== 1 ? ` alfa ${c.globalAlpha.toFixed(2)}` : '') + (c.shadowBlur ? ` sombra ${c.shadowColor} ${c.shadowBlur} ${c.shadowOffsetX} ${c.shadowOffsetY}` : '');
  const anota = {
    fill: c => `pinta ${tinta(c.fillStyle)}${extra(c)}${caminho.get(c)}`, stroke: c => `contorna ${tinta(c.strokeStyle)} ${n(c.lineWidth)}${extra(c)}${caminho.get(c)}`, clip: c => `recorta${caminho.get(c)}`,
    fillRect: (c, a) => `retângulo ${a.map(n)} ${tinta(c.fillStyle)}${extra(c)}`, drawImage: (c, a) => `figura ${String(a[0].currentSrc || a[0].src || '?').split('/').pop().slice(0, 40)} ${a.slice(1).map(n)}`,
    fillText: (c, a) => `“${a[0]}” ${a.slice(1).map(n)} ${tinta(c.fillStyle)} ${letra(c)}${extra(c)}`, strokeText: (c, a) => `contorno “${a[0]}” ${a.slice(1).map(n)} ${tinta(c.strokeStyle)} ${c.lineWidth.toFixed(1)} ${c.lineJoin}`,
    save: () => 'guarda', restore: () => 'devolve', clearRect: (c, a) => `apaga ${a.map(n)}`, strokeRect: (c, a) => `moldura ${a.map(n)}`, translate: (c, a) => `move ${a.map(n)}`, scale: (c, a) => `escala ${a}`, rotate: (c, a) => `gira ${a}`, setTransform: (c, a) => `transforma ${a}`,
  };
  for (const [m, faz] of Object.entries(anota)) if (P[m]) { const f = P[m]; P[m] = function (...a) { desenho.push(faz(this, a)); return f.apply(this, a); }; }
  const saida = HTMLCanvasElement.prototype.toBlob; HTMLCanvasElement.prototype.toBlob = function (r, ...a) { desenho.push(`imagem ${this.width}×${this.height} ${a.join(' ')}`); return saida.call(this, r, ...a); };
  addEventListener('beforeunload', () => { window.__saindo = true; });
  if (window.__historico) {   // botão "voltar" do celular: o que entra no histórico e quando a volta chega
    for (const m of ['pushState', 'replaceState']) { const f = history[m]; history[m] = function (...a) { feito.push(`histórico: ${m} ${JSON.stringify(a[0])}`); return f.apply(this, a); }; }
    const volta = history.back; history.back = function () { window.__voltando = true; feito.push('histórico: volta'); return volta.call(this); };
    addEventListener('popstate', () => { window.__voltando = false; feito.push('histórico: chegou'); });
  }
  addEventListener('DOMContentLoaded', () => {   // quanto tempo cada aviso fica na tela
    const t = document.getElementById('v3Toast'); let aberto = null; if (!t) return;
    new MutationObserver(() => { const on = t.classList.contains('open'); if (on && aberto === null) aberto = Date.now(); else if (!on && aberto !== null) { feito.push(`aviso ficou ${Math.round((Date.now() - aberto) / 100) / 10} s`); aberto = null; } }).observe(t, {attributes: true, attributeFilter: ['class']});
  });
}

/* ---------- dentro da página: descreve o que está na tela ---------- */
// Uma linha por item, com o texto e o que muda nele; o que é fixo (tipo, papel, cor, letra) vai numa linha "jeito", uma vez por tipo de item.
function fotografa(so) {
  const linhas = [], jeitos = new Set(), FIXO = ['type', 'role', 'aria-hidden', 'aria-haspopup', 'aria-controls', 'aria-live', 'aria-atomic', 'aria-modal', 'aria-labelledby', 'width', 'height', 'decoding', 'rel', 'target'];
  const cor = c => c.replace(/rgba?\(([^)]+)\)/g, (_, v) => { const [r, g, b, a] = v.split(/[, /]+/).map(Number); return '#' + [r, g, b].map(x => Math.round(x).toString(16).padStart(2, '0')).join('') + (a === undefined || a === 1 ? '' : '·' + a); });
  const soma = t => { let h = 7; for (const x of t) h = (h * 31 + x.codePointAt(0)) >>> 0; return h.toString(36); };
  const figura = v => v.replace(/url\("?data:image\/svg\+xml,([^")]+)"?\)/g, (_, s) => 'desenho(' + [...decodeURIComponent(s).matchAll(/fill="([^"]+)" d="([^"]+)"/g)].map(m => m[1] + ' ' + m[2]).join('; ') + ')').replace(/url\("?[^")]{80,}"?\)/g, u => 'figura:' + soma(u));
  const classes = el => el.tagName.toLowerCase() + [...el.classList].map(c => '.' + c).join(''), tag = el => (el.id ? '#' + el.id : '') + (el.id ? '' : el.tagName.toLowerCase()) + [...el.classList].map(c => '.' + c).join('');
  const lista = (el, fixos) => [...el.attributes].filter(a => !['id', 'class', 'data-bound', 'style'].includes(a.name) && FIXO.includes(a.name) === fixos).map(a => a.name + (a.value ? '=' + a.value : '')).concat(!fixos && el.getAttribute('style') ? [figura(cor(el.style.cssText))] : []).join(' ');
  if (!so) {
    for (const el of [document.documentElement, document.body]) linhas.push(`${el.tagName.toLowerCase()} ${[...el.classList].sort().join(' ')} ${lista(el, false)}`);
    document.querySelectorAll('meta[name="theme-color"]').forEach(m => linhas.push(`cor da barra do navegador ${m.content} ${m.media}`));
  }
  const some = el => getComputedStyle(el).display === 'none', letra = x => `${x.fontSize} ${x.fontWeight} ${x.fontFamily.split(',')[0].replace(/"/g, '')}`;
  const um = (el, pai) => {   // descreve um item; o jeito dele vai à parte
    const s = getComputedStyle(el), jeito = [];
    if (el.tagName.toLowerCase() === 'svg') return `svg ${soma(el.outerHTML)}${el.getAttribute('aria-label') ? ' “' + el.getAttribute('aria-label') + '”' : ''}`;
    if (s.color !== pai.color) jeito.push('letra ' + cor(s.color)); if (letra(s) !== letra(pai)) jeito.push(letra(s));
    if (cor(s.backgroundColor) !== '#000000·0') jeito.push('fundo ' + cor(s.backgroundColor)); if (s.backgroundImage !== 'none') jeito.push('pintura ' + figura(cor(s.backgroundImage)));
    if (s.opacity !== '1') jeito.push('opacidade ' + s.opacity); if (s.visibility !== 'visible') jeito.push(s.visibility); if (s.textTransform !== 'none') jeito.push(s.textTransform);
    const fixo = lista(el, true); if (fixo || jeito.length) jeitos.add(`jeito de ${classes(el)}${fixo ? ` {${fixo}}` : ''}${jeito.length ? ' ' + jeito.join('; ') : ''}`);
    const t = [...el.childNodes].filter(x => x.nodeType === 3 && x.nodeValue.trim()).map(x => x.nodeValue.replace(/\s+/g, ' ')).join('…'), at = lista(el, false).replace(/(^| )top: -\d+px;/, el.id === 'v3Hero' ? '$1top: (para cima);' : '$&');   // (quanto sobe depende da letra de cada navegador)
    return `${tag(el)}${at ? ` {${at}}` : ''}${t ? ` “${t}”` : ''}`;
  };
  const ver = (el, pai) => {
    if (some(el)) return; if (el.tagName.toLowerCase() === 'svg') { linhas.push(um(el, pai)); return; }
    if (el.classList.contains('v3-sheet') && !el.classList.contains('open')) { linhas.push(`${tag(el)} fechada${el.inert ? ' e fora do teclado' : ''} ${getComputedStyle(el).visibility}`); return; }
    const filhos = [...el.children].filter(f => !some(f)), s = getComputedStyle(el), linha = um(el, pai);
    if (filhos.length && filhos.length < 6 && filhos.every(f => !f.id && (!f.children.length || f.tagName.toLowerCase() === 'svg'))) linhas.push([linha, ...filhos.map(f => um(f, s))].join(' › '));   // item simples: tudo numa linha
    else { linhas.push(linha); filhos.forEach(f => ver(f, s)); }
  };
  (so ? [...document.querySelectorAll(so)] : [document.getElementById('v3')]).forEach(el => ver(el, getComputedStyle(el.parentElement)));
  const foco = document.activeElement; if (!so && foco && foco !== document.body && !foco.disabled) linhas.push('foco em ' + tag(foco) + ' ' + (foco.getAttribute('aria-label') || foco.textContent || '').trim().slice(0, 40));
  return [...linhas, ...[...jeitos].sort()];
}

/* ---------- diferença entre dois retratos seguidos ---------- */
function novas(antes, depois) {   // só as linhas que apareceram; das que saíram, quantas foram
  const usadas = new Map(); antes.forEach(l => usadas.set(l, (usadas.get(l) || 0) + 1));
  const out = []; for (const l of depois) { const k = usadas.get(l) || 0; if (k) usadas.set(l, k - 1); else out.push(l); }
  const saiu = [...usadas.values()].reduce((a, b) => a + b, 0);
  return out.concat(saiu ? [`(saíram ${saiu} linhas)`] : []);
}

/* ---------- compara, parte por parte ---------- */
function partes(linhas) {
  const m = new Map(); let sessao = '', k = '';
  for (const l of linhas) {
    if (l.startsWith('#### ')) { k = sessao = l.slice(5); m.set(k, []); } else if (l.startsWith('== ')) { k = sessao + ' › ' + l.slice(3); while (m.has(k)) k += "'"; m.set(k, []); } else if (l) m.get(k).push(l);
  }
  return m;
}
const esperado = GRAVAR ? new Map() : partes(fs.readFileSync(ESPERADO, 'utf8').split('\n')), conferidas = new Set(); let falhas = 0;
const falha = (k, porque) => { falhas++; console.log(`FALHA ${k}: ${porque}`); };
function confere(linhas, acabou) {   // chamada a cada foto, para reclamar logo; a última parte pode ainda estar pela metade
  const todas = [...partes(linhas)]; if (!acabou) todas.pop();
  for (const [k, veio] of todas) {
    if (conferidas.has(k)) continue;
    const era = esperado.get(k); conferidas.add(k); if (!era) { falha(k, 'parte nova'); continue; }
    const i = Array.from({length: Math.max(era.length, veio.length)}, (_, j) => j).find(j => era[j] !== veio[j]);
    if (i === undefined) console.log('OK    ' + k); else falha(k, `esperado «${(era[i] || '(nada)').slice(0, 260)}» e veio «${(veio[i] || '(nada)').slice(0, 260)}»`);
  }
}

const relato = [], vistas = new Set();
// Cada foto escreve só as linhas que ainda não apareceram em nenhuma outra, mais um código da foto inteira (muda se faltar ou sobrar qualquer coisa).
function resumo(linhas) {
  let h = 7; for (const x of linhas.join('\n')) h = (h * 31 + x.codePointAt(0)) >>> 0;
  const out = linhas.filter(l => !vistas.has(l) && vistas.add(l)); const estado = linhas.filter(l => /^(html|body) /.test(l)).map(l => l.split(' ').filter(x => /^(theme-dark|v3-cel|v3-rolou|data-theme-pref=.*)$/.test(x)).join(' ')).filter(Boolean).join(' ');
  return [...out, `(foto inteira: ${linhas.length} linhas, código ${h.toString(36)}${estado ? '; ' + estado : ''})`];
}
async function sessao(b, nome, {tela = CELULAR, hoje, status = {}, falta = [], antes, opcoes = {}, so, endereco = ORIGIN + 'index.html'}, faz) {   // falta: arquivos que não baixam
  const c = await b.newContext({...tela, timezoneId: 'America/Sao_Paulo', locale: 'en-US', serviceWorkers: 'block', reducedMotion: 'reduce', ...opcoes});   // aparelho em inglês: o site tem de continuar em português
  const ate = async f => { for (let i = 0; i < 600; i++) { if (await f()) return; await p.waitForTimeout(25); } throw new Error('esperou 15 segundos por algo que não aconteceu'); };
  let negados = 0; const meus = {...dias}; if (so) for (const k of Object.keys(meus)) if (!so.includes(k)) delete meus[k];
  const js = (nome, corpo) => r => falta.includes(nome) ? (negados++, r.abort()) : r.fulfill({contentType: 'text/javascript; charset=utf-8', body: corpo});
  await c.route(u => !u.href.startsWith(ORIGIN) && !/^(data|blob):/.test(u.href), r => r.abort());
  if (!endereco.startsWith(ORIGIN)) await c.route(u => u.href.startsWith(new URL(endereco).origin), async r => r.fulfill({response: await c.request.get(ORIGIN + new URL(r.request().url()).pathname.slice(1))}));
  await c.route(/\/data\.js/, js('data', 'window.MISSAL_DATA=' + JSON.stringify(meus)));
  await c.route(/\/status\.js/, js('status', 'window.MISSAL_STATUS=' + JSON.stringify({availableThrough: hoje.slice(0, 10), sundayPreview: '2026-12-27', leafletPreviews: ['2026-12-24', '2026-12-25'], ...status})));
  await c.route(/\/devocoes\.js/, js('devocoes', 'window.MISSAL_DEVOCOES=' + JSON.stringify(devocoes)));
  await c.route(/\/sw\.js/, r => r.abort()); if (falta.includes('logo')) await c.route(/brand-logo/, r => r.abort());
  const p = await c.newPage(); p.setDefaultTimeout(15000);
  if (antes) await p.addInitScript(antes);
  await p.addInitScript(gravador);
  // Relógio de mentira, parado desde antes de abrir: o tempo só anda quando o teste manda, e computador lento não muda nada.
  await p.clock.install({time: new Date(new Date(hoje + '-03:00') - 1000)}); await p.clock.pauseAt(new Date(hoje + '-03:00'));
  p.on('pageerror', e => relato.push('ERRO NA PÁGINA ' + e.message));
  p.on('dialog', d => { relato.push('JANELA DO NAVEGADOR ' + d.message()); d.dismiss().catch(() => {}); });
  let navegou = 0; p.on('framenavigated', f => { if (f === p.mainFrame()) navegou++; });
  const comeco = relato.push('', '#### ' + nome) - 1;
  let ultimaImagem = [];
  const t = {
    p, ate, espera: async (ms = 300) => { await p.clock.runFor(ms); await p.evaluate(() => 1); },
    abre: async (ms = 1300) => { await p.goto(endereco, {waitUntil: 'load'}); await p.addStyleTag({content: '*,*::before,*::after{transition:none!important;animation:none!important}'});   // foto parada
      await p.evaluate(() => document.fonts.ready.then(() => 1)); await t.espera(ms); },
    foto: async (titulo, so) => { if (!GRAVAR) confere(relato.slice(comeco)); await p.evaluate(() => __quadro().then(__quadro)); const l = await p.evaluate(fotografa, so); relato.push('== ' + titulo, ...await t.feito(), ...resumo(l)); },
    feito: () => p.evaluate(() => window.__feito.splice(0)),
    toca: async (sel, ms) => { await p.evaluate(s => { const el = document.querySelector(s); el.focus({preventScroll: true}); el.click(); }, sel); await t.espera(ms); },
    tecla: async (k, ms) => { await p.keyboard.press(k); await t.espera(ms); },
    // Espera o tempo pedido e diz quantas vezes a página se recarregou sozinha
    recarregou: async ms => {
      const era = navegou; await p.clock.runFor(ms).catch(() => {});
      for (let vistas = era; ; vistas = navegou) {
        const saindo = await p.evaluate(() => __quadro().then(__quadro).then(() => Boolean(window.__saindo))).catch(() => true);   // sem resposta: já está recarregando
        if (saindo) await ate(() => navegou > vistas); if (navegou === vistas) break;
        await ate(() => p.evaluate(() => document.readyState === 'complete' && typeof v3SetView === 'function' && !window.__saindo).catch(() => false)); await t.espera(300);
      }
      relato.push(`recarregou ${navegou - era} vez(es)`);
    },
    // A imagem fica pronta quando ficar (computador lento demora mais): espera por ela, e não um tempo certo
    acao: async a => { await p.evaluate(a => { const f = window.shareCurrentImage; if (!f.minha) { window.shareCurrentImage = () => (window.__imagem = f()); window.shareCurrentImage.minha = true; } document.querySelector(`#v3MoreSheet [data-v3-act="${a}"]`).click(); }, a); await t.espera(); await p.evaluate(() => window.__imagem); await t.espera(50); },
    voltam: () => { falta.length = 0; }, negados: () => negados,
    dia: async (k, escolha) => { await p.evaluate(([k, e]) => { if (e) { december24Choice = e; } render(k); }, [k, escolha]); await t.espera(50); },
    // Lista das Missas votivas: uma linha por cartão
    votivas: async (titulo, quais) => { relato.push('== ' + titulo, ...await p.evaluate(q => [...document.querySelectorAll('#v3VotList > *')].filter(new Function('e', 'return (' + q + ')(e)')).map(e => (e.id ? e.id + ' ' : '') + [...e.querySelectorAll('summary b, summary small, summary .v3-num')].map(x => (x.className ? '[' + x.className + '] ' : '') + x.textContent + (x.querySelector('i') ? ' ' + x.querySelector('i').style.background.slice(0, 18) : '')).join(' | ') || e.className + ' ' + e.textContent), quais.toString())); },
    // …e só o que muda de um dia para o outro: se pode celebrar, quando e por quê
    situacoes: async titulo => { relato.push('== ' + titulo, ...await p.evaluate(() => [...document.querySelectorAll('#v3VotList > *')].filter(e => !/^vot-[ms]-/.test(e.id)).map(e => e.id ? e.id + ' ' + [...e.querySelectorAll('.v3-vwhen, .v3-vwhen ~ small, summary .v3-num, .v3-vls .v3-r:nth-child(2) p')].map(x => x.className.replace('v3-', '') + ' ' + x.textContent).join(' | ') : e.className + ' ' + e.textContent))); },
    copia: async titulo => { await p.evaluate(() => copyQuickSeparation(false)); relato.push('== ' + titulo, ...await t.feito()); },
    imagem: async titulo => { await p.evaluate(async () => { window.__desenho.length = 0; await buildShareImageBlob(); }); const l = (await p.evaluate(() => window.__desenho.splice(0))).map(x => 'traço ' + x); relato.push('== ' + titulo, ...novas(ultimaImagem, l)); ultimaImagem = l; },
  };
  await faz(t); await c.close();
  if (!GRAVAR) confere(relato.slice(comeco), true);
}

(async () => {
  const b = await chromium.launch();

  await sessao(b, 'Celular, 23/12/2026 às 10h', {hoje: '2026-12-23T10:00:00'}, async t => {
    await t.abre(); await t.foto('abre');
    for (const [d, o] of [[1, 'terça, 22'], [3, 'quinta, 24'], [6, 'domingo, 27']]) { await t.toca(`#v3Week button:nth-of-type(${d + 1})`); await t.foto('toca em ' + o); }
    await t.toca('#v3SundayBtn'); await t.foto('toca no aviso do dia já preparado');
    for (const e of ['morning', 'vigil', 'combined']) { await t.toca(`#v3Dec24 [data-dec24-mass="${e}"]`); await t.foto('24 de dezembro: ' + e); }
    await t.toca('.v3-gt[data-v3-tab="cel"]'); await t.foto('modo Celebração'); await t.copia('copiar outro dia');
    await t.toca('.v3-gt[data-v3-tab="home"]'); await t.foto('volta ao início');
    await t.p.evaluate(() => { for (const a of ['cel', 'home']) document.querySelector(`.v3-gt[data-v3-tab="${a}"]`).click(); }); await t.espera(); await t.foto('Celebração e logo Início: vale o último toque');
    await t.toca('#v3Quick button:nth-of-type(3)'); await t.foto('toca na página do prefácio');
    await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.foto('calendário');
    await t.toca('#v3CalPrev'); await t.foto('mês anterior'); await t.toca('#v3CalPrev'); await t.foto('primeiro mês');
    await t.toca('#v3CalGrid button[data-date="2026-10-11"]'); await t.foto('escolhe 11 de outubro');
    await t.toca('#v3MonthBtn'); await t.foto('calendário pelo nome do mês'); await t.toca('#v3Dim'); await t.foto('toque fora não fecha o calendário');
    await t.toca('#v3CalNext'); await t.foto('mês seguinte'); await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.foto('Calendário de novo: fecha'); await t.toca('#v3MonthBtn'); await t.toca('#v3CalToday'); await t.foto('ir para hoje');
    await t.toca('.v3-gt[data-v3-tab="cel"]'); await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.toca('#v3CalGrid button[data-date="2026-12-27"]'); await t.foto('troca de dia dentro do modo Celebração'); await t.toca('.v3-gt[data-v3-tab="home"]'); await t.dia('2026-12-23');
    await t.toca('.v3-gt[data-v3-tab="more"]'); await t.toca('.v3-gt[data-v3-tab="more"]'); await t.foto('Mais de novo: fecha');
    await t.toca('.v3-gt[data-v3-tab="more"]'); await t.toca('.v3-gt[data-v3-tab="cel"]'); await t.foto('Celebração com o Mais aberto: fecha e entra'); await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.toca('.v3-gt[data-v3-tab="home"]'); await t.foto('Início com o calendário aberto: fecha e volta');
    await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.dia('2026-11-02'); await t.foto('o dia muda com o calendário aberto'); await t.tecla('Escape'); await t.dia('2026-12-23');
    for (const a of ['more', 'cal']) { await t.p.evaluate(a => { document.activeElement.blur(); document.querySelector(`.v3-gt[data-v3-tab="${a}"]`).click(); }, a); await t.espera(); await t.tecla('Escape'); await t.foto(`${a}, com um toque que não põe o foco no botão (iPhone): fecha e o foco volta para ele`); }
    await t.toca('.v3-gt[data-v3-tab="more"]'); await t.foto('mais opções');
    for (const tema of ['escuro', 'auto', 'claro']) { await t.toca(`[data-theme-choice="${tema}"]`); await t.foto('tema ' + tema); }
    await t.toca('#v3MoreSheet [data-v3-act="copy"]'); await t.foto('copiar'); await t.espera(9000); await t.foto('o aviso some');
    await t.p.evaluate(() => { window.__recusa = true; }); await t.toca('.v3-gt[data-v3-tab="more"]'); await t.toca('#v3MoreSheet [data-v3-act="copy"]'); await t.foto('copiar, e o aparelho recusa');
    await t.toca('#v3PixCopy'); await t.foto('chave Pix, e o aparelho recusa'); await t.p.evaluate(() => { window.__recusa = false; }); await t.toca('#v3PixCopy'); await t.foto('chave Pix'); await t.espera(9000);
    const mais = async a => { await t.toca('.v3-gt[data-v3-tab="more"]'); await t.acao(a); };
    for (const desiste of ['', 'AbortError', 'NotAllowedError']) {
      await t.p.evaluate(d => { window.__desiste = d; }, desiste);
      for (const a of ['share', 'image']) { await mais(a); await t.foto(`${a} ${desiste || 'aceito'}`); await t.espera(9000); await t.foto('o aviso some'); }
    }
    await mais('install'); await t.foto('instalar'); await t.espera(9000);
    await t.p.evaluate(() => { const e = new Event('beforeinstallprompt', {cancelable: true}); e.prompt = async () => { __feito.push('convite do navegador para instalar'); }; dispatchEvent(e); __feito.push('convite guardado: ' + e.defaultPrevented); });
    await mais('install'); await t.foto('instalar com o convite'); await mais('install'); await t.foto('de novo: o convite só vale uma vez'); await t.espera(9000);
    await t.toca('.v3-gt[data-v3-tab="leaflet"]'); await t.foto('folheto, com o do dia 27 publicado');
    await mais('votive'); await t.foto('Missas votivas', '#v3VotSheet > .v3-shh, #v3VotList > :not(details), ' + ['m-1-0', 'm-2-1', 'd-gracas', 's-01-21-6', 's-01-25-7', 's-11-02-21', 'sabado-maria'].map(i => '#vot-' + i).join(', ')); await t.votivas('a lista toda', () => true);
    await t.toca('#v3VotList details:nth-of-type(4) summary'); await t.toca('#v3VotList details:nth-of-type(4) summary'); await t.toca('#v3VotSheet [data-v3-close]'); await t.foto('fecha no X');
    await mais('calendar'); await t.foto('calendário pelo Mais'); await t.tecla('Escape'); await t.foto('Esc fecha');
  });

  await sessao(b, 'Computador, tema automático no escuro', {tela: COMPUTADOR, hoje: '2026-12-25T08:00:00', opcoes: {colorScheme: 'dark'}, antes: () => { try { if (!localStorage.getItem('missal-tema')) localStorage.setItem('missal-tema', 'auto'); } catch (e) {} }}, async t => {
    await t.abre(); await t.foto('abre'); await t.toca('#v3DeskCel'); await t.foto('Modo Celebração'); await t.toca('#v3DeskCel'); await t.foto('volta');
    for (const a of ['leaflet', 'copy', 'calendar']) { await t.toca(`.v3-hb [data-v3-act="${a}"]`); await t.foto('botão ' + a); }
    for (let i = 0; i < 4; i++) await t.tecla('Shift+Tab', 20); await t.foto('Shift+Tab dá a volta'); await t.tecla('Tab', 20); await t.foto('Tab segue'); await t.tecla('Escape'); await t.foto('Esc');
    await t.toca('.v3-hb [data-v3-act="more"]'); await t.foto('mais');
    for (const tecla of ['Tab', 'Shift+Tab']) {   // o teclado dá a volta dentro da janela, nos dois sentidos, e nunca sai dela
      const nomes = []; for (let i = 0; i < 20; i++) { await t.tecla(tecla, 5); nomes.push(await t.p.evaluate(() => { const a = document.activeElement; return (a.closest('.v3-sheet.open') ? '' : 'FORA DA JANELA: ') + (a.getAttribute('aria-label') || a.textContent || a.id).trim().replace(/\s+/g, ' ').slice(0, 24); })); }
      relato.push(`== ${tecla} dentro da janela`, nomes.join(' | '));
    }
    await t.toca('#v3Dim'); await t.foto('toque fora fecha');
    await t.p.emulateMedia({colorScheme: 'light'}); await t.espera(50); await t.foto('o aparelho passa para o claro'); await t.p.emulateMedia({colorScheme: 'dark'}); await t.espera(50); await t.foto('e volta para o escuro');
    for (const e of ['beforeprint', 'afterprint']) { await t.p.evaluate(e => dispatchEvent(new Event(e)), e); await t.foto(e === 'beforeprint' ? 'imprimindo: cores do papel' : 'depois de imprimir'); }
    await t.toca('[data-theme-choice="claro"]'); await t.abre(); await t.foto('tema claro continua ao abrir de novo');
  });
  await sessao(b, 'Aparelho que não deixa guardar nada', {hoje: '2026-12-23T10:00:00', antes: () => { for (const g of ['localStorage', 'sessionStorage']) Object.defineProperty(window, g, {get() { throw new Error('bloqueado'); }}); }}, async t => {
    await t.abre(); await t.foto('abre'); await t.toca('.v3-gt[data-v3-tab="more"]'); await t.toca('[data-theme-choice="escuro"]'); await t.foto('tema escuro vale enquanto a página está aberta');
  });
  await sessao(b, 'Janela baixa no computador', {tela: {viewport: {width: 1024, height: 560}}, hoje: '2026-12-24T10:00:00'}, async t => {
    await t.abre(); await t.foto('abre', '#v3Hero'); await t.p.setViewportSize({width: 1280, height: 1400}); await t.espera(50); await t.foto('janela alta', '#v3Hero'); await t.p.setViewportSize({width: 600, height: 560}); await t.espera(50); await t.foto('janela estreita', '#v3Hero');
  });
  await sessao(b, 'Com as animações ligadas', {hoje: '2026-12-23T10:00:00', opcoes: {reducedMotion: 'no-preference'}}, async t => {
    await t.abre(); await t.foto('abre', '#v3Week'); await t.toca('#v3Week button:nth-of-type(2)'); await t.foto('outro dia da semana', '#v3Week');
    await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.toca('#v3CalPrev'); await t.toca('#v3CalPrev'); await t.toca('#v3CalGrid button[data-date="2026-10-11"]'); await t.foto('outra semana', '#v3Week');
    await t.toca('.v3-gt[data-v3-tab="cel"]'); await t.foto('modo Celebração', '#v3Week'); await t.toca('.v3-gt[data-v3-tab="home"]'); await t.foto('início', '#v3Week'); await t.toca('#v3Quick button:nth-of-type(3)'); await t.foto('página do prefácio', '#v3Week');
    await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.toca('#v3CalToday'); await t.foto('ir para hoje', '#v3Week');
  });
  await sessao(b, 'Botão "voltar" do celular', {hoje: '2026-12-23T10:00:00', so: ['2026-12-23'], antes: () => { window.__historico = true; }}, async t => {
    const passo = async (titulo, faz) => {
      await faz(); await t.ate(() => t.p.evaluate(() => !window.__voltando)); await t.espera();
      relato.push('== ' + titulo, ...await t.feito(), await t.p.evaluate(() => `${[...document.querySelectorAll('.v3-sheet.open')].map(e => e.id).join(' ') || 'nada aberto'}; no histórico: ${JSON.stringify(history.state)}`));
    };
    await t.abre(); await t.feito();
    await passo('abre o Mais', () => t.toca('.v3-gt[data-v3-tab="more"]')); await passo('voltar: fecha', () => t.p.goBack());
    await passo('Mais e Missas votivas', async () => { await t.toca('.v3-gt[data-v3-tab="more"]'); await t.toca('#v3MoreSheet [data-v3-act="votive"]'); }); await passo('um voltar só fecha tudo', () => t.p.goBack());
    await passo('fecha no X: nada sobra', async () => { await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.toca('#v3CalSheet [data-v3-close]'); });
    await passo('fecha uma e abre outra no mesmo instante', () => t.p.evaluate(() => { for (const s of ['.v3-gt[data-v3-tab="more"]', '#v3MoreSheet [data-v3-close]', '.v3-gt[data-v3-tab="cal"]']) document.querySelector(s).click(); }));
    await passo('voltar: fecha a que ficou', () => t.p.goBack());
  });
  await sessao(b, 'A logo não baixou', {hoje: '2026-12-23T10:00:00', so: ['2026-12-23'], falta: ['logo']}, async t => {
    await t.abre(); const demora = new Promise((_, erro) => setTimeout(() => erro(new Error('a imagem sem a logo não ficou pronta')), 20000).unref());
    relato.push('== gerar imagem', ...await Promise.race([demora, t.p.evaluate(async () => { window.__desenho.length = 0; await buildShareImageBlob(); return window.__desenho.filter(x => /figura|Missal Diário|^imagem/.test(x)); })]));
  });
  // No endereço de verdade, para o link compartilhado (os arquivos vêm daqui mesmo)
  await sessao(b, 'No endereço de verdade', {hoje: '2026-12-23T10:00:00', so: ['2026-12-23'], endereco: 'https://missaldiario.com.br/index.html?origem=whatsapp#v3Home'}, async t => {
    await t.abre(); await t.feito(); await t.p.evaluate(() => shareCurrent()); await t.espera(50); relato.push('== compartilhar', ...await t.feito());
  });

  const recarga = (hora, lugar) => ({hoje: hora, antes: `if (!sessionStorage.getItem('ja')) { sessionStorage.setItem('ja', '1'); sessionStorage.setItem('missal-lugar', JSON.stringify(${JSON.stringify(lugar)})); }`});
  const em = h => new Date(h + '-03:00').getTime();
  await sessao(b, 'Recarga automática: volta ao mesmo dia, Missa, tela e altura', recarga('2026-12-23T10:00:00', {at: em('2026-12-23T09:59:58'), view: 'cel', y: 300, choice: 'vigil', key: '2026-12-24'}), async t => { await t.abre(); await t.foto('abre'); });
  await sessao(b, 'Lugar guardado há mais de um minuto não vale', recarga('2026-12-23T10:00:00', {at: em('2026-12-23T09:58:00'), view: 'cel', y: 300, choice: 'vigil', key: '2026-12-24'}), async t => { await t.abre(); await t.foto('abre'); });
  await sessao(b, 'Lugar guardado num dia que não está liberado não vale', recarga('2026-12-23T10:00:00', {at: em('2026-12-23T09:59:58'), view: 'cel', y: 300, choice: null, key: '2027-01-01'}), async t => { await t.abre(); await t.foto('abre'); });

  // Folheto: que endereço abre em cada aparelho, com os que o dia tiver
  for (const [nome, tela] of [['celular', CELULAR], ['computador', COMPUTADOR]]) await sessao(b, 'Folheto no ' + nome, {tela, hoje: '2026-12-23T10:00:00'}, async t => {
    await t.abre(); await t.feito();
    for (const [oque, tem] of [['os três', ['d', 'm', 'g']], ['só o de computador', ['d']], ['só o de celular', ['m']], ['só o geral', ['g']], ['nenhum', []]]) {
      await t.p.evaluate(([tem, PDF]) => {
        for (const k of Object.keys(data)) for (const c of ['folhetoDesktopUrl', 'folhetoMobileUrl', 'folhetoUrl']) delete data[k][c];
        for (const c of Object.keys(MISSAL_STATUS)) if (/leaflet.*url/i.test(c)) delete MISSAL_STATUS[c];
        const d = data['2026-12-27']; if (tem.includes('d')) d.folhetoDesktopUrl = PDF + 'computador.pdf'; if (tem.includes('m')) d.folhetoMobileUrl = PDF + 'celular.pdf'; if (tem.includes('g')) d.folhetoUrl = PDF + 'geral.pdf';
      }, [tem, PDF]);
      await t.p.evaluate(() => openDominicalLeaflet()); await t.espera(50); relato.push('== ' + oque, ...await t.feito(), 'aviso: ' + await t.p.evaluate(() => { const a = document.getElementById('v3Toast'); return a.classList.contains('open') ? a.textContent : '(nenhum)'; }));
      await t.espera(9000); await t.feito();
    }
    // Só no status (o domingo desta semana, o passado ou o que vem) e endereços que não valem
    for (const [oque, st, d] of [['no status, o deste domingo', {sundayLeafletDate: '2026-12-27', sundayLeafletDesktopUrl: PDF + 'status-computador.pdf', sundayLeafletMobileUrl: PDF + 'status-celular.pdf'}, {}], ['no status, o do domingo passado', {sundayLeafletDate: '2026-12-20', sundayLeafletUrl: PDF + 'status-passado.pdf'}, {}],
      ['no status, de um domingo adiante', {sundayLeafletDate: '2027-01-03', sundayLeafletUrl: PDF + 'status-adiante.pdf'}, {}], ['sem https ou sem PDF', {}, {folhetoUrl: 'http://arqbrasilia.com.br/a.pdf', folhetoMobileUrl: 'https://arqbrasilia.com.br/pagina', folhetoDesktopUrl: ''}], ['só nos dados de um domingo antigo', {}, {}, true]]) {
      await t.p.evaluate(([st, d, antigo, PDF]) => { for (const c of Object.keys(MISSAL_STATUS)) if (/leaflet.*(url|date)/i.test(c)) delete MISSAL_STATUS[c]; Object.assign(MISSAL_STATUS, st); for (const c of ['folhetoDesktopUrl', 'folhetoMobileUrl', 'folhetoUrl']) delete data['2026-12-27'][c]; Object.assign(data['2026-12-27'], d); if (antigo) { data['2026-10-11'].folhetoUrl = PDF + 'antigo.pdf'; data['2026-12-14'].folhetoUrl = PDF + 'dia-de-semana.pdf'; } }, [st, d, oque.startsWith('só nos dados'), PDF]);
      await t.p.evaluate(() => openDominicalLeaflet()); await t.espera(50); relato.push('== ' + oque, ...await t.feito(), 'aviso: ' + await t.p.evaluate(() => { const a = document.getElementById('v3Toast'); return a.classList.contains('open') ? a.textContent : '(nenhum)'; })); await t.espera(9000); await t.feito();
    }
  });
  await sessao(b, 'Folheto do dia escolhido', {hoje: '2026-12-23T10:00:00'}, async t => {
    await t.abre(); await t.feito(); relato.push('== em cada dia');
    for (const k of Object.keys(dias)) { await t.dia(k); await t.feito(); await t.p.evaluate(() => openDominicalLeaflet()); relato.push(k + ' ' + (await t.feito()).join('; ').replace(/ \|.*/, '')); }
  });

  await sessao(b, 'Cada dia de exemplo', {hoje: '2026-12-23T10:00:00'}, async t => {
    await t.abre(); await t.feito();
    const DO_DIA = '#v3Rib, #v3MonthLabel, #v3Kick, #v3Title, #v3Info, #v3Dec24, #v3Quick, #v3SundayNote, #v3TodayPending, #v3List, #v3NoteHome, #v3Cards, #v3NoteCel';
    const DE_PERTO = ['2026-10-05', '2026-10-06', '2026-10-07', '2026-10-10', '2026-11-02', '2026-12-13', '2026-12-24', '2026-12-25', '2027-03-26', '2034-12-24'];   // os mais diferentes: também a imagem e o modo Celebração
    const SIMPLES = ['2026-12-14', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-26', '2026-12-28', '2027-01-10', '2027-01-17', '2027-03-21', '2027-03-28', '2027-05-27', '2027-06-24'];   // iguais a outros: só enchem a semana e o calendário
    const COPIADOS = [...DE_PERTO, '2026-10-04', '2026-10-08', '2026-10-09', '2027-01-16', '2027-03-27'];
    for (const k of Object.keys(dias).filter(k => !SIMPLES.includes(k))) {
      await t.p.clock.setFixedTime(new Date(k + 'T10:00:00-03:00')); await t.p.evaluate(k => { MISSAL_STATUS.availableThrough = k; MISSAL_STATUS.leafletPreviews = []; }, k);
      for (const e of k.endsWith('-12-24') ? ['combined', 'morning', 'vigil'] : ['combined']) {
        const q = k + (e === 'combined' ? '' : ' ' + e); await t.dia(k, e); await t.foto(q, DO_DIA);
        if (DE_PERTO.includes(k)) { await t.p.evaluate(() => v3SetView('cel')); await t.espera(50); await t.foto(q + ' celebração', DO_DIA); await t.p.evaluate(() => v3SetView('home')); await t.espera(50); await t.p.evaluate(() => { window.__feito.length = 0; }); await t.imagem(q + ' imagem'); }
        if (COPIADOS.includes(k)) await t.copia(q + ' texto copiado');
      }
    }
  });

  for (const h of ['2027-01-13', '2027-01-16', '2027-01-25', '2027-02-10', '2027-05-11', '2027-05-24', '2026-10-06', '2027-12-05'])   // (a última: lista velha, com as datas já passadas)
    await sessao(b, 'Missas votivas em ' + h, {hoje: h + 'T10:00:00'}, async t => {
    await t.abre(); await t.feito(); await t.p.evaluate(() => document.querySelector('#v3MoreSheet [data-v3-act="votive"]').click()); await t.espera();
    await t.situacoes(h);
    if (await t.p.evaluate(() => { const g = document.querySelector('[data-vot-go]'); if (g) g.click(); return Boolean(g); })) { await t.espera(50); relato.push('== toca no que é de hoje', ...await t.feito(), await t.p.evaluate(() => [...document.querySelectorAll('#v3VotList details[open]')].map(e => 'aberto ' + e.id + ' ' + e.className).join('; '))); }
  });

  // Instalar e Gerar imagem em cada navegador (dentro de outro aplicativo o caminho é outro)
  const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) ', ANDROID = 'Mozilla/5.0 (Linux; Android 16; SM-A556E';
  for (const [nome, userAgent, toque = 5, jeito = ''] of [['Safari no iPhone', IPHONE + 'Version/26.2 Mobile/15E148 Safari/604.1'], ['Instagram no iPhone', IPHONE + 'Mobile/22H20 Instagram 412.0'], ['aplicativo desconhecido no iPhone', IPHONE + 'Mobile/22H20'],
    ['Safari no iPad', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.2 Safari/605.1.15'], ['Safari no Mac', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.2 Safari/605.1.15', 0],
    ['Chrome no Android', ANDROID + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36'], ['Facebook no Android', ANDROID + '; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/143.0.0.0 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/540.0]'], ['Firefox no Android', 'Mozilla/5.0 (Android 16; Mobile; rv:146.0) Gecko/146.0 Firefox/146.0'],
    ['navegador que só compartilha links', ANDROID + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36', 5, 'só links'], ['navegador antigo, que não diz o que compartilha', IPHONE + 'Version/14.0 Mobile/15E148 Safari/604.1', 5, 'sem canShare']])
    await sessao(b, nome, {hoje: '2026-12-23T10:00:00', so: ['2026-12-23'], opcoes: {userAgent}, antes: `window.__semCompartilhar = ${!jeito}; window.__compartilha = '${jeito}'; Object.defineProperty(navigator, 'maxTouchPoints', {get: () => ${toque}});`}, async t => {
      await t.abre(); await t.feito();
      for (const a of jeito ? ['share', 'image'] : ['install', 'image']) { await t.acao(a); relato.push('== ' + a, ...await t.feito(), 'aviso: ' + await t.p.evaluate(() => document.getElementById('v3Toast').textContent)); }
    });

  // O site aberto enquanto o servidor muda (a resposta do servidor é de mentira; a recarga é de verdade)
  const servidor = () => { window.fetch = async u => {
    const s = JSON.parse(sessionStorage.getItem('servidor') || '{}'), n = String(u).replace(/^.*\//, '').replace(/=[\w-]+/, '=…'); window.__feito.push('pergunta ' + n); if (s.fora) throw new TypeError('sem rede');
    const atual = document.querySelector('script[src^="data.js"]').src.split('v=')[1];
    const corpo = n.startsWith('sw.js') ? `const CACHE_NAME = "missal-diario-${s.versao || atual}";` : n.startsWith('data.js') ? (s.marcacoes ? 'window.MISSAL_DATA=' : '') : JSON.stringify({availableThrough: s.ate || '2026-12-23', contentVersion: s.conteudo || 'a', lastSuccessfulUpdateAt: s.hora || '1'});
    return {ok: !s.erro && Boolean(corpo), text: async () => corpo}; }; };
  await sessao(b, 'O servidor muda com o site aberto', {hoje: '2026-12-23T10:00:00', status: {contentVersion: 'a', lastSuccessfulUpdateAt: '1'}, antes: servidor}, async t => {
    const muda = s => t.p.evaluate(s => sessionStorage.setItem('servidor', JSON.stringify(s)), s), onde = () => t.p.evaluate(() => `mostra ${window.currentDateKey}, ${document.body.classList.contains('v3-cel') ? 'Celebração' : 'início'}, 24/12: ${december24Choice}`);
    const passo = async (titulo, ms) => { relato.push('== ' + titulo); await t.recarregou(ms); relato.push(...await t.feito(), await onde()); }, volta = () => t.p.evaluate(() => { dispatchEvent(new Event('focus')); });
    await t.abre(); await t.feito(); await passo('nada muda em dois minutos', 120000);
    await volta(); await passo('volta ao site, mesma versão', 1000);
    await t.dia('2026-12-24', 'vigil'); await muda({versao: 'nova1'}); await volta(); await passo('versão nova: recarrega e volta ao mesmo dia e Missa', 1000);
    await t.espera(2000); relato.push('== depois da recarga, a rolagem volta a ser a do navegador', ...await t.feito(), await t.p.evaluate(() => history.scrollRestoration));
    await volta(); await passo('a rede ainda entrega a página velha: não insiste', 61000);
    await t.espera(300000); await t.feito(); await volta(); await passo('cinco minutos depois, tenta de novo', 1000);
    await muda({versao: 'nova2'}); await t.p.evaluate(() => v3SetView('cel')); await t.espera(); await t.p.evaluate(() => dispatchEvent(new Event('pointerdown'))); await t.p.evaluate(() => checkPublishedVersion()); await passo('no modo Celebração espera', 61000);
    await t.p.evaluate(() => v3SetView('home')); await passo('saiu da Celebração: recarrega', 61000);
    await muda({versao: 'nova3'}); await t.p.evaluate(() => document.querySelector('.v3-gt[data-v3-tab="more"]').click()); await t.espera(); await volta(); await passo('com uma janela aberta espera', 1000);
    await t.tecla('Escape'); await passo('fechou a janela: recarrega', 61000);
    await muda({conteudo: 'b', ate: '2026-12-22'}); await passo('conteúdo diferente, mas só até ontem: fica como está', 61000);
    await muda({conteudo: 'b', ate: '2026-12-23'}); await passo('conteúdo novo do dia', 61000);
    await muda({hora: '2', ate: '2026-12-23'}); await passo('mesma versão, publicada de novo', 61000);
    await muda({versao: 'nova4', erro: 503}); await volta(); await passo('servidor com erro: fica como está', 1000); await muda({versao: 'nova4', fora: true}); await volta(); await passo('sem rede: fica como está', 1000);
    await muda({}); await t.p.evaluate(() => dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))); await passo('devolvida pelo botão "voltar"', 1000);
    await t.p.evaluate(() => document.dispatchEvent(new Event('visibilitychange'))); await passo('volta de outro aplicativo', 1000);
    await t.p.evaluate(() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true}); document.dispatchEvent(new Event('visibilitychange')); }); await passo('escondida: não pergunta nada', 1000); await t.p.evaluate(() => { delete document.hidden; });
    await t.p.evaluate(() => v3SetView('cel')); for (let i = 0; i < 2; i++) { await t.p.clock.fastForward(2 * 3600000); await t.p.evaluate(() => dispatchEvent(new Event('pointerdown'))); } await t.feito(); await muda({versao: 'nova5'}); await t.p.evaluate(() => checkPublishedVersion()); await passo('quatro horas no modo Celebração, com toques: espera', 1000); await muda({});
    await t.p.clock.fastForward(3 * 3600000 + 60000); await t.feito(); await muda({versao: 'nova5'}); await t.p.evaluate(() => checkPublishedVersion()); await passo('esquecida três horas no modo Celebração: recarrega e começa do zero', 1000);
    await t.p.evaluate(() => render('2026-12-23')); await t.p.clock.runFor(1000); await t.p.clock.pauseAt(new Date('2026-12-23T23:59:50-03:00')); await t.feito(); await passo('passa da meia-noite', 20000);
  });

  // Quem está vendo outro dia continua nele quando vira o dia; quem está no de hoje passa para o novo, com ou sem internet.
  for (const [nome, rede, dia] of [['no Natal, com internet', {}, '2026-12-25'], ['no Natal, sem internet', {fora: true}, '2026-12-25'], ['no dia de hoje, sem internet', {fora: true}, '']])
    await sessao(b, 'Meia-noite ' + nome, {hoje: '2026-12-23T23:59:40', status: {availableThrough: '2026-12-24', leafletPreviews: ['2026-12-24', '2026-12-25'], contentVersion: 'a', lastSuccessfulUpdateAt: '1'}, antes: servidor}, async t => {
      await t.abre(); await t.p.evaluate(s => sessionStorage.setItem('servidor', JSON.stringify(s)), {...rede, ate: '2026-12-24'}); if (dia) await t.dia(dia); await t.p.evaluate(() => dispatchEvent(new Event('pointerdown'))); await t.feito();
      relato.push('== vira o dia'); await t.recarregou(30000); relato.push(...await t.feito(), await t.p.evaluate(() => 'mostra ' + window.currentDateKey));
    });

  await sessao(b, 'Aberta antes de o robô publicar o dia', {hoje: '2026-12-23T00:10:00', status: {availableThrough: '2026-12-22', contentVersion: 'a', lastSuccessfulUpdateAt: '1'}, antes: servidor}, async t => {
    await t.abre(); await t.foto('abre'); await t.p.evaluate(() => sessionStorage.setItem('servidor', JSON.stringify({ate: '2026-12-22'}))); await t.recarregou(61000); relato.push(...await t.feito());
    await t.p.evaluate(() => sessionStorage.setItem('servidor', JSON.stringify({ate: '2026-12-23'}))); await t.recarregou(61000); await t.feito();
  });

  for (const [nome, op] of [
    ['Domingo de madrugada, antes do robô', {hoje: '2026-12-27T00:20:00', status: {availableThrough: '2026-12-26'}, folheto: true}],
    ['Domingo, com o robô parado desde sexta', {hoje: '2026-12-27T10:00:00', status: {availableThrough: '2026-12-25'}}],
    ['Quinta-feira Santa: a Celebração da Paixão já preparada', {hoje: '2027-03-25T10:00:00', status: {sundayPreview: '2027-03-28', leafletPreviews: ['2027-03-26']}}],
    ['Sábado: domingo sem folheto já liberado', {hoje: '2027-01-16T00:05:00', status: {sundayPreview: '2027-01-17', leafletPreviews: []}}],
    ['Robô parado: hoje pronto só pelo Missal', {hoje: '2026-12-28T09:00:00', status: {availableThrough: '2026-12-26'}}],
    ['Robô parado: hoje nem existe', {hoje: '2026-12-28T09:00:00', status: {availableThrough: '2026-12-26'}, so: ['2026-12-25', '2026-12-26']}],
    ['Robô parado: hoje com página a conferir', {hoje: '2026-10-05T09:00:00', status: {availableThrough: '2026-10-04'}}],
    ['Véspera do Natal, com um aviso do calendário', {hoje: '2026-12-24T08:00:00', status: {calendarWarning: 'Aviso de exemplo sobre o calendário.'}}],
    ['Folhetos adiantados: só os aplicados, e só da semana', {hoje: '2026-12-23T10:00:00', status: {leafletPreviews: ['2026-12-20', '2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28', '2027-01-01', 20261225], sundayPreview: '2027-01-03'}}],
    ['App instalado, no ano seguinte', {hoje: '2027-01-17T10:00:00', opcoes: {userAgent: IPHONE + 'Mobile/15E148'}, antes: () => { window.__semCompartilhar = true; Object.defineProperty(navigator, 'standalone', {value: true}); }, status: {sundayPreview: '2027-01-17'}}],
    ['App instalado no Android', {hoje: '2026-12-23T10:00:00', antes: () => { window.__semCompartilhar = true; const m = window.matchMedia; window.matchMedia = q => /display-mode/.test(q) ? {matches: /standalone/.test(q), media: q, addEventListener() {}, addListener() {}} : m.call(window, q); }}],
    ['Folheto de daqui a sete dias, sim; de oito, não', {hoje: '2026-12-17T10:00:00', status: {sundayPreview: '', leafletPreviews: ['2026-12-24', '2026-12-25']}, calendario: true}],
    ['Domingo ainda sem folheto: só no sábado', {hoje: '2027-01-15T10:00:00', status: {sundayPreview: '2027-01-17', leafletPreviews: []}}],
  ]) await sessao(b, nome, op, async t => { await t.abre(); await t.foto('abre'); if (op.so) { await t.dia('2026-12-25'); await t.foto('vê outro dia: o aviso acompanha'); } if (op.folheto) { await t.p.evaluate(() => openDominicalLeaflet()); relato.push('== o folheto é o de hoje', ...await t.feito()); }
    if (op.calendario) { await t.toca('.v3-gt[data-v3-tab="cal"]'); await t.foto('no calendário', '#v3CalSheet'); }
    if (op.antes) { await t.p.evaluate(() => { document.documentElement.scrollTop = 6; dispatchEvent(new Event('scroll')); }); await t.espera(50); await t.foto('rolando'); await t.toca('.v3-gt[data-v3-tab="more"]'); await t.foto('mais, sem Instalar'); await t.acao('image'); await t.foto('imagem: baixa, sem mandar abrir o navegador', '#v3Toast'); } });

  await sessao(b, 'As marcações não baixaram', {hoje: '2026-12-23T10:00:00', falta: ['data'], status: {contentVersion: 'a', lastSuccessfulUpdateAt: '1'}, antes: servidor}, async t => {
    await t.abre(); await t.foto('abre'); await t.recarregou(60000); await t.foto('um minuto depois, ainda sem elas');
    t.voltam(); await t.p.evaluate(() => sessionStorage.setItem('servidor', '{"marcacoes":1}')); await t.recarregou(60000); await t.foto('elas voltaram a responder: reabre sozinha');
  });
  await sessao(b, 'Sem a lista de devoções e sem o estado', {hoje: '2026-12-22T10:00:00', falta: ['status', 'devocoes']}, async t => {
    await t.abre(); await t.foto('abre'); await t.toca('.v3-gt[data-v3-tab="more"]'); await t.toca('#v3MoreSheet [data-v3-act="votive"]'); await t.foto('Missas votivas', '#v3VotList > :not(details), #vot-d-gracas');
    const tentando = () => t.p.evaluate(() => document.querySelectorAll('script[src^="status.js"], script[src^="devocoes.js"]').length > 2);
    // (A resposta pode chegar logo ou só no fim do 1º segundo e meio: a nova tentativa sai entre 6,5 e 8,5 segundos.)
    await t.espera(1600); await t.ate(async () => t.negados() >= 4 && !await tentando()); await t.espera(2000); relato.push('== espera cinco segundos antes de tentar de novo', 'pedidos sem resposta: ' + t.negados()); t.voltam(); await t.espera(3100); await t.ate(() => t.p.evaluate(() => Boolean(window.MISSAL_STATUS && window.MISSAL_DEVOCOES))); await t.p.evaluate(() => __quadro()); await t.espera(50); await t.foto('os arquivos voltaram a responder', '#v3VotList > :not(details)'); await t.tecla('Escape'); await t.foto('tela completa');
  });

  await sessao(b, 'A lista de devoções só baixa quando a internet volta', {hoje: '2026-10-09T10:00:00', falta: ['devocoes']}, async t => {
    const saiu = () => t.ate(() => t.p.evaluate(() => document.querySelectorAll('script[src^="devocoes.js"]').length < 2));
    await t.abre(); for (let i = 0; i < 40; i++) { await t.espera(5000); await saiu(); } relato.push('== cansou de tentar', 'pedidos sem resposta: ' + t.negados()); t.voltam(); await t.espera(60000); await t.foto('não tenta para sempre', '#v3Saint');
    await t.p.evaluate(() => dispatchEvent(new Event('online'))); await t.ate(() => t.p.evaluate(() => Boolean(window.MISSAL_DEVOCOES))); await t.p.evaluate(() => __quadro()); await t.espera(50); await t.foto('a internet voltou', '#v3Saint');
  });

  await b.close();
  if (GRAVAR) { const agora = relato.join('\n').trim() + '\n'; fs.writeFileSync(ESPERADO, agora); console.log(`Retrato gravado: ${agora.split('\n').length} linhas. Leia a diferença (git diff scripts/retrato) antes de publicar.`); return; }
  for (const k of esperado.keys()) if (!conferidas.has(k)) falha(k, 'não apareceu desta vez');
  console.log(falhas ? `\nRETRATO: ${falhas} parte(s) diferente(s) do esperado.` : `\nRETRATO OK: ${conferidas.size} partes iguais ao esperado.`);
  process.exit(falhas ? 1 : 0);
})().catch(e => { console.log('FALHA o retrato parou: ' + (e && e.stack || e)); process.exit(1); });
