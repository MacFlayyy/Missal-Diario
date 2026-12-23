// O que mudou na tela entre duas versões do site: todo texto visível, no mesmo lugar, em todos os dias, larguras e telas.
// Serve para conferir que um conserto só mudou o que devia. Uso: antes_e_depois.cjs PASTA_ANTES PASTA_DEPOIS [larguras]
const {pw, contexto, rodar, servir} = require('./comum.cjs');
const [antes, depois, larguras = '320,390,768,1280'] = process.argv.slice(2);
rodar(async () => {
  const b = await pw.chromium.launch(), A = await servir(antes), D = await servir(depois), achados = new Map(); let telas = 0;
  for (const w of larguras.split(',').map(Number)) {
    const lido = [];
    for (const s of [A, D]) {
      const c = await contexto(b, {viewport: {width: w, height: 850}, isMobile: w < 700, hasTouch: w < 700}), p = await c.newPage(); await p.goto(s.origem + 'index.html', {waitUntil: 'load'}); await p.waitForTimeout(400);
      lido.push(await p.evaluate(async () => {
        await document.fonts.ready; const saida = {};
        const textos = raiz => { const l = [], anda = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT), r = document.createRange();
          while (anda.nextNode()) { const t = anda.currentNode, x = t.textContent.replace(/\s+/g, ' ').trim(); if (!x || t.parentElement.closest('script,style')) continue; r.selectNodeContents(t); const q = r.getBoundingClientRect(), k = getComputedStyle(t.parentElement);
            if (q.width) l.push([x, Math.round(q.left), Math.round(q.top + scrollY), Math.round(q.width), k.fontSize, k.color].join('¦')); } return l; };
        for (const d of Object.keys(MISSAL_DATA).sort()) for (const v of ['home', 'cel']) { render(d); v3SetView(v); saida[d + ' ' + v] = textos(document.getElementById('v3Hero')).concat(textos(document.querySelector('#v3 main') || document.getElementById('v3'))); }
        v3SetView('home'); document.querySelector('[data-v3-act="votive"]').click(); document.querySelectorAll('#v3VotList details').forEach(e => { e.open = true; }); await new Promise(k => setTimeout(k, 900)); saida.votivas = textos(document.getElementById('v3VotSheet'));
        return saida;
      })); await c.close();
    }
    for (const tela of new Set([...Object.keys(lido[0]), ...Object.keys(lido[1])])) {
      telas++; const x = lido[0][tela] || [], y = lido[1][tela] || [], n = Math.max(x.length, y.length);
      for (let i = 0; i < n; i++) if (x[i] !== y[i]) {
        const [a, d] = [x[i] || '(nada)', y[i] || '(nada)'].map(t => t.split('¦')), chave = a[0] !== d[0] ? `texto: «${a[0].slice(0, 90)}» → «${d[0].slice(0, 90)}»` : `mesmo texto, outro lugar ou letra: «${a[0].slice(0, 60)}» ${a.slice(1)} → ${d.slice(1)}`;
        const k = a[0] !== d[0] ? chave : chave.replace(/-?\d+/g, '#'), v = achados.get(k) || {n: 0, ex: `${w}px ${tela} ${chave}`}; v.n++; achados.set(k, v); if (x.length !== y.length) break;
      }
    }
  }
  for (const v of [...achados.values()].sort((p, q) => q.n - p.n).slice(0, 60)) console.log(`${v.n}× ${v.ex}`);
  console.log(`FIM antes e depois: ${telas} telas comparadas, ${achados.size} tipo(s) de mudança`); await b.close(); A.fechar(); D.fechar();
});
