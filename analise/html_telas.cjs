// Guarda o HTML de cada tela já montada pelo JavaScript, para o validador conferir (uso: html_telas.cjs PASTA).
const fs = require('fs'); const {pw, contexto, abrir, passear, rodar} = require('./comum.cjs');
rodar(async () => { const pasta = process.argv[2]; fs.mkdirSync(pasta, {recursive: true}); const b = await pw.chromium.launch(), c = await contexto(b), p = await abrir(c);
  await passear(p, async tela => fs.writeFileSync(`${pasta}/${tela.replace(/ /g, '_')}.html`, await p.content())); console.log('telas guardadas em ' + pasta); await b.close(); });
