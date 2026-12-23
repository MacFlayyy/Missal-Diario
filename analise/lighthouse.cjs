// Notas e avisos do Lighthouse (Google) para o endereço dado. Uso: lighthouse.cjs ENDEREÇO celular|computador   (precisa de: npm install --no-save lighthouse)
const {execFileSync} = require('child_process'), fs = require('fs');
const [url, modo = 'celular'] = process.argv.slice(2), saida = `/tmp/lh-${modo}.json`;
try { execFileSync('npx', ['lighthouse', url, '--quiet', '--output=json', '--output-path=' + saida, '--chrome-flags=--headless=new --no-sandbox', '--blocked-url-patterns=*cloudflareinsights*', ...(modo === 'computador' ? ['--preset=desktop'] : [])], {stdio: 'inherit', timeout: 240000}); } catch (e) { console.log('Lighthouse não terminou: ' + e.message.slice(0, 200)); }
if (fs.existsSync(saida)) { const r = JSON.parse(fs.readFileSync(saida, 'utf8'));
  console.log(`NOTAS ${modo} ${r.finalDisplayedUrl}: ` + Object.values(r.categories).map(c => `${c.title} ${Math.round((c.score || 0) * 100)}`).join(' · '));
  for (const id of ['first-contentful-paint', 'largest-contentful-paint', 'total-blocking-time', 'cumulative-layout-shift', 'speed-index', 'interactive']) if (r.audits[id]) console.log(`  ${r.audits[id].title}: ${r.audits[id].displayValue}`);
  for (const c of Object.values(r.categories)) for (const ref of c.auditRefs) { const a = r.audits[ref.id]; if (a.score === null || a.score >= .9 || ['notApplicable', 'manual', 'informative'].includes(a.scoreDisplayMode)) continue;
    console.log(`  ABAIXO [${c.title}] ${a.title} — ${a.displayValue || ''}`); for (const i of ((a.details || {}).items || []).slice(0, 5)) console.log('       ' + JSON.stringify(i, (k, v) => ['boundingRect', 'lhId', 'path', 'screenshot', 'nodeLabel'].includes(k) ? undefined : v).slice(0, 260)); } }
let baixas = 0; if (fs.existsSync(saida)) for (const c of Object.values(JSON.parse(fs.readFileSync(saida, 'utf8')).categories)) { const n = Math.round((c.score || 0) * 100), min = /perf/i.test(c.id) ? 80 : 100; if (n < min) { baixas++; console.log(`PROBLEMA: ${c.title} ${n} no ${modo} (o esperado é pelo menos ${min})`); } }
console.log(`FIM lighthouse ${modo}: ${baixas} problema(s)`);
