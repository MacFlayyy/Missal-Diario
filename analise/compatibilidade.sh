#!/usr/bin/env bash
# O que o código usa que celulares antigos não têm (caniuse). Precisa de Node; instala as ferramentas em uma pasta à parte.
set -u; AQUI="$(cd "$(dirname "$0")" && pwd)"; T="$(mktemp -d)"; cd "$T" && npm init -y >/dev/null && npm install --silent eslint@9 eslint-plugin-compat doiuse browserslist caniuse-lite postcss >/dev/null 2>&1
ALVO='ios_saf >= 13.4, safari >= 13.1, chrome >= 84, and_chr >= 84, samsung >= 13, firefox >= 78, edge >= 84'
python3 - "$AQUI/../index.html" <<'P'
import re, sys
from pathlib import Path
h = Path(sys.argv[1]).read_text(encoding="utf-8")
Path("pagina.js").write_text("\n;\n".join(re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*json)[^>]*>(.*?)</script>", h, re.S)), encoding="utf-8")
Path("estilo.css").write_text("\n".join(re.findall(r"<style[^>]*>(.*?)</style>", h, re.S)), encoding="utf-8")
P
cp "$AQUI/../sw.js" sw.js
cat > eslint.config.mjs <<'M'
import compat from "eslint-plugin-compat";
export default [{...compat.configs["flat/recommended"], settings: {browsers: process.env.ALVO.split(", ")}}];
M
echo "== JavaScript"; ALVO="$ALVO" npx eslint pagina.js sw.js > js.txt 2>&1; grep -E "compat/" js.txt | sed "s/^/PROBLEMA: /" | cut -c1-240 | head -30
echo "== CSS (só o que falta em algum desses navegadores)"; npx doiuse --browsers "$ALVO" estilo.css 2>&1 | sed -E 's/^.*estilo.css:?//' | sed -E 's/[0-9]+:[0-9]+: //' | sort | uniq -c | sort -rn | cut -c1-260 | head -60
# O que é novo na lista acima precisa de um jeito para os antigos. Já resolvidos ou sem efeito (lidos em 23/12/2026): os desta linha.
JA='overflow|Flexbox|Gradients|Logical|Backdrop|viewport units|Extrinsic|sticky|overscroll|Masks|scrollbar|:has|focus-visible|touch-action|clip-path|Scroll-behavior|Containment|column|print-color|font-family|Cursors|zoom|contents|:is|unfinished'
novos="$(npx doiuse --browsers "$ALVO" estilo.css 2>&1 | sed -E 's/^.*estilo.css:?//;s/[0-9]+:[0-9]+: //' | sort -u | grep -vE "$JA" | grep .)"; [ -z "$novos" ] || echo "$novos" | cut -c1-240 | sed 's/^/PROBLEMA: CSS novo: /'
echo "FIM compatibilidade: $(( $(grep -c 'compat/' js.txt) + $( [ -z "$novos" ] && echo 0 || echo "$novos" | wc -l) )) problema(s)"
