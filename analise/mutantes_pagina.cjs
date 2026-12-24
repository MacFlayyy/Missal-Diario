/* Os testes percebem quando a página quebra? Muda um pedacinho do JavaScript por vez (um "se" que nunca entra, um comando a
   menos, um texto trocado…) e roda as auditorias do site: alguma tem de reclamar. O que nenhuma percebe é um PONTO CEGO:
   ou o trecho não faz diferença, ou falta um teste ali. Só muda o que as auditorias executam (o resto sai na lista de cobertura).
   Primeiro passa tudo pelo retrato (segundos cada); no tempo que sobra, o que ele não percebeu vai para as outras auditorias.
   Os que já foram lidos e não fazem diferença estão em pontos_conhecidos.txt (pelo código no fim da linha) e não saem de novo.
   Uso:  node analise/mutantes_pagina.cjs lista mudancas.json            (mede a cobertura e lista todas as mudanças possíveis; SEM_COBERTURA=1 lista sem medir)
         node analise/mutantes_pagina.cjs roda mudancas.json 3/14 60 3   (parte 3 de 14, 60 mudanças, 3 de cada vez) */
const fs = require('fs'), path = require('path'), http = require('http'), crypto = require('crypto'), {spawn} = require('child_process'), acorn = require('acorn');
const RAIZ = path.resolve(__dirname, '..'), [, , MODO, ARQ, PARTE = '1/1', QUANTOS = '40', JUNTOS = '2'] = process.argv;
const AUDITORIAS = (process.env.SO || 'retrato-audit,today-public-audit,behavior-audit,mobile-visual-audit,full-site-audit,deep-visual-audit').split(',');
const TIPOS = {html: 'text/html', js: 'text/javascript', json: 'application/json', webmanifest: 'application/manifest+json', png: 'image/png', webp: 'image/webp', svg: 'image/svg+xml', jpg: 'image/jpeg', ico: 'image/x-icon', txt: 'text/plain', xml: 'text/xml'};
const conhecidos = new Set(fs.readFileSync(path.join(__dirname, 'pontos_conhecidos.txt'), 'utf8').split(/\s+/));
const original = {'index.html': fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8'), 'sw.js': fs.readFileSync(path.join(RAIZ, 'sw.js'), 'utf8')};

// O desenho antigo, que ninguém vê (de … até …): mudar ali não muda nada na tela. Quando for apagado da página, tirar daqui.
const DESENHO_ANTIGO = [['const liturgicalPalettes = {', 'rosa:     {accent:"#a95870"'], ['function applyLiturgicalColor(', 'target.textContent=pretty;'],
  ['function formatCelebrationModeDate(', 'return displayWeekday+" • "+formatSelectedDate(dateKey);'], ['document.getElementById("dec24MassChoice")?.addEventListener(', 'if(legacyUi) requestAnimationFrame(()=>{'],
  ['function updateSundayPreviewNote(){', 'note.hidden=!sundayPreview ||'], ['const dateMenuHome=', 'document.getElementById("nextBtn").addEventListener("click"'],
  ['if(window.matchMedia("(hover: none) and (pointer: coarse)").matches){', 'const prepareLabels='], ['function prepareEscapeHtml(', 'document.getElementById("prepareMissalOverlay")?.addEventListener("click",e=>'],
  ['let leafletReaderPreviousFocus=null;', 'const LEAFLET_OPENS_ORIGINAL_TAB=true;'], ['document.getElementById("leafletReaderClose")?.addEventListener(', 'btn.disabled=window.currentDateKey===brasiliaTodayKey();'],
  ['function updateMobileHeader(){', '\nupdateMobileHeader();'], ['const backToTop = document.getElementById("backToTop");', "if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();"]];
const escondido = DESENHO_ANTIGO.map(([de, ate]) => {
  const h = original['index.html'], i = h.indexOf(de), f = h.indexOf(ate, i);
  if (i < 0 || f < 0 || h.indexOf(de, i + 1) > 0) { console.log(`PROBLEMA: não achei na página este trecho do desenho antigo (mudou ou foi apagado): ${de}`); return [0, 0]; }
  return [i, h.indexOf('\n', f + 1)];
});

function scripts() {   // pedaços de JavaScript: [arquivo, onde começa, texto]
  const out = [['sw.js', 0, original['sw.js']]], h = original['index.html'];
  for (const m of h.matchAll(/<script(?![^>]*\bsrc=)(?![^>]*json)[^>]*>([\s\S]*?)<\/script>/g)) out.push(['index.html', m.index + m[0].indexOf('>') + 1, m[1]]);
  return out;
}

function mudancas(arquivo, base, src) {
  const out = [], add = (tipo, a, b, novo) => { if (src.slice(a, b) !== novo) out.push({arquivo, tipo, a: base + a, b: base + b, novo}); };
  const TROCA = {'===': '!==', '!==': '===', '==': '!=', '!=': '==', '<': '>=', '>=': '<', '>': '<=', '<=': '>', '-': '+', '*': '/', '/': '*', '%': '*'};
  const ver = (n, pai) => {
    if (!n || typeof n.type !== 'string') return;
    if (n.type === 'VariableDeclarator' && n.id.name === 'VOTIVE') return;   // dados das Missas votivas: quem não deixa mudar é scripts/check_quality.py
    if (n.type === 'BinaryExpression' && TROCA[n.operator]) {
      const i = src.indexOf(n.operator, n.left.end);
      if (i < n.right.start) add('conta ou comparação trocada', i, i + n.operator.length, TROCA[n.operator]);
    } else if (n.type === 'LogicalExpression') {
      add('só a primeira condição', n.start, n.end, '(' + src.slice(n.left.start, n.left.end) + ')'); add('só a segunda condição', n.start, n.end, '(' + src.slice(n.right.start, n.right.end) + ')');
    } else if (n.type === 'IfStatement' || n.type === 'ConditionalExpression') {
      add('"se" que sempre entra', n.test.start, n.test.end, 'true'); add('"se" que nunca entra', n.test.start, n.test.end, 'false');
    } else if (n.type === 'ExpressionStatement' && ['CallExpression', 'AssignmentExpression', 'ChainExpression'].includes(n.expression.type)) add('comando a menos', n.start, n.end, ';');
    else if (n.type === 'Literal' && typeof n.value === 'boolean') add('sim/não trocado', n.start, n.end, String(!n.value));
    else if (n.type === 'Literal' && typeof n.value === 'number') add('número trocado', n.start, n.end, n.value === 0 ? '1' : n.value === 1 ? '0' : String(n.value * 3 + 1));
    else if (n.type === 'Literal' && typeof n.value === 'string' && n.value.length > 1 && n.value !== 'use strict' && !(pai.type === 'Property' && pai.key === n)) add('texto trocado', n.start, n.end, '"XX"');
    else if (n.type === 'ReturnStatement' && n.argument) add('devolve nada', n.start, n.end, 'return;');
    else if (n.type === 'CatchClause' && n.body.body.length) add('erro ignorado', n.body.start, n.body.end, '{}');
    else if (n.type === 'UnaryExpression' && n.operator === '!') add('negação tirada', n.start, n.argument.start, '');
    for (const k of Object.keys(n)) {
      const v = n[k];
      if (Array.isArray(v)) v.forEach(x => ver(x, n)); else if (v && typeof v.type === 'string') ver(v, n);
    }
  };
  ver(acorn.parse(src, {ecmaVersion: 'latest', sourceType: 'script'}), {});
  return out;
}

function servidor(estado) {   // serve a cópia do site com o arquivo mudado, sem escrever nada no disco
  return new Promise(ok => {
    const s = http.createServer((q, r) => {
      let p = decodeURIComponent(q.url.split(/[?#]/)[0]); if (p.endsWith('/')) p += 'index.html';
      const nome = p.slice(1), arq = path.join(RAIZ, nome), corpo = estado.mudado[nome] ?? (arq.startsWith(RAIZ) && fs.existsSync(arq) && fs.statSync(arq).isFile() ? fs.readFileSync(arq) : null);
      if (corpo === null) { r.writeHead(404, {'Content-Type': 'text/html'}); return r.end('nada aqui'); }
      r.writeHead(200, {'Content-Type': (TIPOS[nome.split('.').pop()] || 'application/octet-stream') + (/\.(html|js|json|webmanifest)$/.test(nome) ? '; charset=utf-8' : '')}); r.end(corpo);
    }).listen(0, '127.0.0.1', () => ok(s));
  });
}

function auditar(nome, porta, extra = {}, paraNaPrimeira = true) {   // {passou, falhas}
  const arq = path.join(RAIZ, 'scripts', `zz-${porta}-${nome}.cjs`), origem = `http://127.0.0.1:${porta}/`;
  fs.writeFileSync(arq, fs.readFileSync(path.join(RAIZ, 'scripts', nome + '.cjs'), 'utf8').replaceAll('http://127.0.0.1:8765/', origem));
  return new Promise(ok => {
    const falhas = [], p = spawn(process.execPath, [arq], {cwd: RAIZ, detached: true, env: {...process.env, AUDIT_ORIGIN: origem, AUDIT_CHROMIUM_ONLY: '1', AUDIT_SKIP_PUBLIC: '1', AUDIT_SKIP_PDF: '1', ...extra}});
    const mata = () => { try { process.kill(-p.pid, 'SIGKILL'); } catch (e) {} };
    const limite = setTimeout(() => { falhas.push('passou de 12 minutos'); mata(); }, 720000);
    let resto = '';
    p.stdout.on('data', d => {
      const l = (resto + d).split('\n'); resto = l.pop();
      for (const x of l) if (/^(FAIL|FALHA)/.test(x)) { falhas.push(x.slice(0, 160)); if (paraNaPrimeira) mata(); }
    });
    p.stderr.on('data', () => {});
    p.on('close', c => { clearTimeout(limite); mata(); if (c && !falhas.length) falhas.push('a auditoria parou no meio'); fs.rmSync(arq, {force: true}); ok(falhas); });
  });
}

async function lista() {
  const PASTA = fs.mkdtempSync('/tmp/cob-'), estado = {mudado: {}}, s = await servidor(estado), porta = s.address().port;
  for (const a of process.env.SEM_COBERTURA ? [] : AUDITORIAS) {
    fs.mkdirSync(path.join(PASTA, a));
    const f = await auditar(a, porta, {COBERTURA: path.join(PASTA, a), NODE_OPTIONS: `--require ${path.join(__dirname, 'cobertura.cjs')}`}, false);
    console.log(a, f.length ? 'FALHOU SEM MUDANÇA NENHUMA: ' + f.join(' | ') : 'ok sem mudança nenhuma');
  }
  s.close();
  // que trechos deste pedaço de código cada auditoria executou
  const executado = (a, src) => {
    const usado = new Uint8Array(src.length), dir = path.join(PASTA, a);
    for (const f of fs.readdirSync(dir).filter(x => x.startsWith('src-'))) if (fs.readFileSync(path.join(dir, f), 'utf8') === src)
      for (const l of fs.readFileSync(path.join(dir, f.replace('src-', 'cov-').replace('.js', '.jsonl')), 'utf8').split('\n')) if (l) for (const [i, j] of JSON.parse(l)) usado.fill(1, i, j);
    return usado;
  };
  const todas = [];
  for (const [arquivo, base, src] of scripts()) {
    if (process.env.SEM_COBERTURA) { todas.push(...mudancas(arquivo, base, src).map(x => ({...x, em: arquivo === 'sw.js' ? ['test_sw'] : AUDITORIAS}))); continue; }
    // (o navegador não mede o Service Worker: ali entra tudo; quem confere é o teste próprio dele, e depois as auditorias que o usam)
    const por = AUDITORIAS.map(a => arquivo === 'sw.js' ? new Uint8Array(src.length).fill(+['behavior-audit', 'full-site-audit'].includes(a)) : executado(a, src));
    const m = mudancas(arquivo, base, src).map(x => ({...x, em: AUDITORIAS.filter((_, k) => por[k][x.a - base])})), dentro = m.filter(x => x.em.length); todas.push(...dentro);
    let letras = 0; for (let i = 0; i < src.length; i++) letras += por.some(u => u[i]);
    console.log(`${arquivo} linha ${original[arquivo].slice(0, base).split('\n').length}: ${src.length} letras, ${(100 * letras / Math.max(1, src.length)).toFixed(1)}% executadas, ${dentro.length} mudanças possíveis (${m.length - dentro.length} em trecho que nenhuma auditoria executa)`);
  }
  const visiveis = todas.filter(m => m.arquivo !== 'index.html' || !escondido.some(([i, f]) => m.a >= i && m.a < f));
  console.log(`${todas.length - visiveis.length} mudanças no desenho antigo, que ninguém vê: ficam de fora`); todas.splice(0, todas.length, ...visiveis);
  // sempre na mesma ordem embaralhada, para poder repetir
  let x = 23; const sorte = () => (x = (x * 1103515245 + 12345) % 2147483648) / 2147483648;
  for (let i = todas.length - 1; i > 0; i--) { const j = Math.floor(sorte() * (i + 1)); [todas[i], todas[j]] = [todas[j], todas[i]]; }
  fs.writeFileSync(ARQ, JSON.stringify(todas)); console.log(`FIM lista: ${todas.length} mudanças possíveis`); process.exit(0);
}

const linhaDe = m => original[m.arquivo].slice(0, m.a).split('\n').length, limpo = s => s.replace(/\s+/g, ' ').slice(0, 110);
// (para o código, a versão da página, que muda todo dia, vira zeros: senão o mesmo ponto voltaria com outro código no dia seguinte)
const semVersao = Object.fromEntries(Object.entries(original).map(([k, s]) => [k, s.replace(/20\d{6}-[0-9a-f]{12}/g, '00000000-000000000000')]));
const texto = (m, fonte = original) => { const o = fonte[m.arquivo]; return `${m.tipo}: «${limpo(o.slice(m.a, m.b))}» → «${limpo(m.novo)}» | …${limpo(o.slice(Math.max(0, m.a - 60), m.a))}⟦⟧${limpo(o.slice(m.b, m.b + 50))}…`; };
const codigo = m => crypto.createHash('sha1').update(m.arquivo + ' ' + texto(m, semVersao)).digest('hex').slice(0, 8), descreve = m => `${m.arquivo}:${linhaDe(m)} ${texto(m)} [${codigo(m)}]`;   // (o código não depende do número da linha)

async function roda() {
  const so = process.env.SO_ESTES && new Set(fs.readFileSync(process.env.SO_ESTES, 'utf8').split(/[\s[\]]+/));   // só os pontos com estes códigos: para ver se um teste novo os percebe
  const [n, de] = PARTE.split('/').map(Number), minhas = JSON.parse(fs.readFileSync(ARQ, 'utf8')).filter(m => !so || so.has(codigo(m))).filter((_, i) => i % de === n - 1).slice(0, +QUANTOS), t0 = Date.now(), MIN = +(process.env.MINUTOS || 50);
  { // Antes de tudo: sem mudança nenhuma, a primeira auditoria tem de passar; senão pareceria que todos os defeitos são percebidos.
    const s = await servidor({mudado: {}}), f = await auditar(AUDITORIAS[0], s.address().port); s.close();
    if (f.length) { console.log(`PROBLEMA: ${AUDITORIAS[0]} já falha sem mudança nenhuma; o resultado não valeria nada: ${f[0]}`); process.exit(0); }
  }
  const total = minhas.length, resto = [], quem = {}, cedo = MIN * (AUDITORIAS.length > 1 ? 0.7 : 1); let feitas = 0, cegos = 0, lidos = 0;
  await Promise.all(Array.from({length: +JUNTOS}, async () => {
    const estado = {mudado: {}}, s = await servidor(estado), porta = s.address().port;
    const percebe = async (m, quais) => {
      const o = original[m.arquivo]; estado.mudado = {[m.arquivo]: o.slice(0, m.a) + m.novo + o.slice(m.b)};
      // (behavior-audit confere sempre: ele recarrega a página muitas vezes, e a medida do que cada auditoria executa se perde na recarga)
      for (const a of quais) if (m.em.includes(a) || a === quais[0] || a === 'behavior-audit') { const f = await auditar(a, porta); if (f.length) { quem[a] = (quem[a] || 0) + 1; return true; } }
      return false;
    };
    const minutos = () => (Date.now() - t0) / 60000;
    while (minhas.length && minutos() < cedo) { const m = minhas.shift(); feitas++; if (!await percebe(m, m.arquivo === 'sw.js' ? ['test_sw'] : AUDITORIAS.slice(0, 1))) conhecidos.has(codigo(m)) ? lidos++ : resto.push(m); }
    while (resto.length && minutos() < MIN) { const m = resto.shift(); if (AUDITORIAS.length > 1 && await percebe(m, AUDITORIAS.slice(1))) continue; cegos++; console.log('PONTO CEGO: ' + descreve(m)); }
    s.close();
  }));
  for (const m of resto) console.log('SÓ O RETRATO CONFERIU (e não percebeu): ' + descreve(m));
  console.log(`FIM mutantes ${PARTE}: ${feitas} de ${total} mudanças, ${feitas - cegos - resto.length - lidos} percebidas, ${lidos} já lidas (não fazem diferença), ${cegos} ponto(s) cego(s), ${resto.length} sem tempo para as outras auditorias; quem percebeu: ${JSON.stringify(quem)}; ${((Date.now() - t0) / 60000).toFixed(1)} min`); process.exit(0);
}
(MODO === 'lista' ? lista : roda)().catch(e => { console.log('ERRO', e); process.exit(0); });
