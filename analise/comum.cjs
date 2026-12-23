// Base das análises: abre o site como uma pessoa abriria (horário de Brasília, sem contar visita) e passa por todas as telas.
const pw = require('playwright');
const ORIGEM = (process.env.ORIGEM || 'http://127.0.0.1:8765/').replace(/\/?$/, '/');
const PAGINA = ORIGEM + 'index.html';
const FORA = /cloudflareinsights|instagram\.com|arqbrasilia/;
const CELULAR = {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true};
const COMPUTADOR = {viewport: {width: 1280, height: 800}};

async function contexto(navegador, opcoes = {}) {
  const firefox = navegador.browserType().name() === 'firefox', o = {...CELULAR, ...opcoes};
  if (firefox) delete o.isMobile;   // o Firefox não tem esse modo
  const c = await navegador.newContext({timezoneId: 'America/Sao_Paulo', locale: 'pt-BR', serviceWorkers: 'block', reducedMotion: 'reduce', ...o});
  await c.route(FORA, r => r.abort());
  return c;
}
async function abrir(c, {tema, endereco = PAGINA} = {}) {
  const p = await c.newPage(); p.setDefaultTimeout(10000); p.erros = [];
  p.on('pageerror', e => p.erros.push(e.message));
  p.on('dialog', d => { p.erros.push('janela do navegador: ' + d.message()); d.dismiss().catch(() => {}); });
  await p.goto(endereco, {waitUntil: 'load'}); await p.waitForTimeout(500);
  if (tema) await p.evaluate(t => window.setMissalTheme(t), tema);
  return p;
}
const largo = p => p.evaluate(() => innerWidth >= 900);
const fechar = async p => { await p.keyboard.press('Escape'); await p.waitForTimeout(350); };
const janela = async (p, qual) => { await p.locator((await largo(p)) ? `.v3-hb [data-v3-act="${qual}"]` : `.v3-gt[data-v3-tab="${qual}"]`).first().click(); await p.waitForTimeout(400); };
const abreCalendario = async p => { await p.locator('#v3MonthBtn').click(); await p.waitForTimeout(400); };
const abreVotivas = async p => { await janela(p, 'more'); await p.locator('#v3MoreSheet [data-v3-act="votive"]').click(); await p.waitForTimeout(500); };
// Cada tela: como chegar e como sair.
const TELAS = {
  inicio: [async p => p.evaluate(() => { v3SetView('home'); window.scrollTo(0, 0); }), async () => {}],
  celebracao: [async p => p.evaluate(() => v3SetView('cel')), async p => p.evaluate(() => v3SetView('home'))],
  calendario: [abreCalendario, fechar],
  mais: [p => janela(p, 'more'), fechar],
  votivas: [abreVotivas, fechar],
  'votiva aberta': [async p => { await abreVotivas(p); await p.locator('#v3VotList details summary').nth(3).click(); await p.waitForTimeout(200); }, fechar],
  '24 de dezembro': [async p => p.evaluate(() => { const k = Object.keys(MISSAL_DATA).filter(x => x.endsWith('-12-24')).pop(); if (k) render(k); }), async p => p.evaluate(() => render(getVisibleDates().pop()))],
};
async function passear(p, faz, quais = Object.keys(TELAS)) {
  for (const nome of quais) { const [ir, sair] = TELAS[nome]; await ir(p); await p.waitForTimeout(150); await faz(nome, p); await sair(p); }
}
// Todo resultado sai igual: "PROBLEMA: …" ou "FIM <análise>: n problema(s)". O comando nunca termina em erro: quem lê decide.
function relatorio(nome) {
  const lista = [];
  return {problema(t) { lista.push(t); if (lista.length <= 60) console.log('PROBLEMA: ' + t); }, get total() { return lista.length; },
    fim(extra = '') { console.log(`FIM ${nome}: ${lista.length} problema(s)${extra ? ' — ' + extra : ''}`); }};
}
const rodar = faz => faz().then(() => process.exit(0), e => { console.log('A ANÁLISE PAROU: ' + (e && e.stack || e)); process.exit(0); });
module.exports = {pw, ORIGEM, PAGINA, CELULAR, COMPUTADOR, contexto, abrir, passear, relatorio, rodar, TELAS};
