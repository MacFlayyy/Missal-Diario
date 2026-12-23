// Reúne todos os textos que uma pessoa lê no site (todas as telas e dias), para a revisão de português (uso: textos.cjs SAIDA.json).
const fs = require('fs'); const {pw, contexto, abrir, passear, rodar} = require('./comum.cjs');
rodar(async () => { const b = await pw.chromium.launch(), c = await contexto(b), p = await abrir(c), todos = new Map();
  const junta = async onde => { for (const t of await p.evaluate(() => { const out = [], w = document.createTreeWalker(document.getElementById('v3'), NodeFilter.SHOW_ELEMENT);
      for (let e = w.currentNode; e; e = w.nextNode()) { const c = getComputedStyle(e); if (c.display === 'inline' || c.display === 'none') continue; const s = [...e.childNodes].filter(n => n.nodeType === 3 || (n.nodeType === 1 && getComputedStyle(n).display === 'inline')).map(n => n.textContent).join('').replace(/\s+/g, ' ').trim(); if (s.length > 2) out.push(s); }
      for (const e of document.querySelectorAll('#v3 [aria-label],#v3 [title],#v3 [alt]')) for (const a of ['aria-label', 'title', 'alt']) if (e.getAttribute(a)) out.push(e.getAttribute(a)); return out; })) if (!todos.has(t)) todos.set(t, onde); };
  await passear(p, junta); await p.evaluate(() => { document.querySelectorAll('#v3VotList details').forEach(d => d.open = true); });
  for (const dia of await p.evaluate(() => Object.keys(MISSAL_DATA).sort())) { await p.evaluate(k => { render(k); v3SetView('cel'); }, dia); await junta(dia); await p.evaluate(() => v3SetView('home')); await junta(dia); todos.set(await p.evaluate(() => buildDetailedCopyText()), 'texto copiado de ' + dia); }
  const avisos = [...fs.readFileSync(__dirname + '/../index.html', 'utf8').matchAll(/(?:toast|notifyUser)\(\s*"([^"]{6,})"/g)].map(m => m[1]); for (const a of avisos) todos.set(a, 'aviso');
  fs.writeFileSync(process.argv[2], JSON.stringify([...todos].map(([texto, onde]) => ({texto, onde})), null, 0)); console.log(todos.size + ' textos'); await b.close(); });
