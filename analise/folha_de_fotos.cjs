// Fotos de cada um dos próximos dias, para olhar um por um: tela inicial (ou Celebração) no celular, várias por folha.
// Uso: folha_de_fotos.cjs PASTA [quantos dias] [inicio|celebracao|escuro] [por folha]
const fs = require('fs'), path = require('path'), {contexto, abrir, rodar, pw, CELULAR} = require('./comum.cjs');
const [pasta = '/tmp/fotos', quantos = '40', modo = 'inicio', POR = '6'] = process.argv.slice(2);
rodar(async () => {
  fs.mkdirSync(pasta, {recursive: true}); const b = await pw.chromium.launch(), c = await contexto(b), p = await abrir(c);
  // Na foto da página inteira apareceria o que fica guardado abaixo da tela: barra, janelas e avisos saem.
  await p.addStyleTag({content: '.v3-glass,.v3-sheet,.v3-toast,.v3-bk{display:none!important}'});
  if (modo === 'escuro') await p.evaluate(() => setMissalTheme('escuro'));
  const dias = await p.evaluate(n => { const h = brasiliaTodayKey(); return Object.keys(MISSAL_DATA).sort().filter(k => k >= h).slice(0, n); }, +quantos), fotos = [];
  for (const k of dias) {
    await p.evaluate(([k, m]) => { render(k); v3SetView(m === 'celebracao' ? 'cel' : 'home'); scrollTo(0, 0); }, [k, modo]); await p.waitForTimeout(120);
    fotos.push([k, (await p.screenshot({fullPage: true})).toString('base64')]);
  }
  const f = await b.newPage({viewport: {width: 300 * +POR + 10 * (+POR + 1), height: 900}});
  for (let i = 0; i < fotos.length; i += +POR) {
    await f.setContent(`<body style="margin:0;background:#888;display:flex;gap:10px;padding:10px;align-items:flex-start">${fotos.slice(i, i + +POR).map(([k, x]) => `<div style="width:300px;font:700 16px sans-serif;color:#fff">${k}<img style="width:300px;display:block" src="data:image/png;base64,${x}"></div>`).join('')}</body>`, {waitUntil: 'load'});
    const nome = path.join(pasta, `${modo}-${String(i / +POR + 1).padStart(2, '0')}.png`); await f.screenshot({path: nome, fullPage: true}); console.log(nome, fotos[i][0], '…');
  }
  await b.close(); console.log(`FIM folha de fotos: ${fotos.length} dias`);
});
