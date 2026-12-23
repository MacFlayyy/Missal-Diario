// Acessibilidade pelo axe-core (o mesmo motor usado por auditorias profissionais): todas as telas, claro e escuro, três larguras.
// Precisa de: npm install --no-save axe-core
const {pw, contexto, abrir, passear, relatorio, rodar, CELULAR, COMPUTADOR} = require('./comum.cjs');
const axe = require('fs').readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
rodar(async () => {
  const r = relatorio('acessibilidade'), b = await pw.chromium.launch(), vistos = new Map(), duvida = new Map(); let telas = 0;
  for (const [nome, aparelho] of [['celular', CELULAR], ['computador', COMPUTADOR], ['celular pequeno', {viewport: {width: 320, height: 568}, isMobile: true, hasTouch: true}]])
    for (const tema of ['claro', 'escuro']) {
      const c = await contexto(b, aparelho), p = await abrir(c, {tema}); await p.evaluate(axe);
      await passear(p, async tela => {
        const res = await p.evaluate(() => axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'], resultTypes: ['violations', 'incomplete']})); telas++;
        for (const [mapa, lista] of [[vistos, res.violations], [duvida, res.incomplete]]) for (const v of lista) for (const n of v.nodes) {
          const k = `${v.id} (${v.impact}): ${v.help} → ${n.target.join(' ')}`; if (!mapa.has(k)) mapa.set(k, {onde: [], html: n.html.slice(0, 140), por: (n.failureSummary || '').split('\n').slice(1, 3).join(' ').trim()}); mapa.get(k).onde.push(`${nome} ${tema} ${tela}`); }
      });
      await c.close();
    }
  for (const [k, v] of vistos) r.problema(`${k}\n      ${v.html}\n      ${v.por}\n      em ${v.onde.length} tela(s): ${v.onde.slice(0, 4).join('; ')}`);
  console.log('Para conferir a olho (o axe não decide sozinho):'); for (const [k, v] of [...duvida].slice(0, 40)) console.log(`  ? ${k} | ${v.por.slice(0, 160)} | ${v.onde.length} tela(s)`);
  r.fim(`${telas} telas`); await b.close();
});
