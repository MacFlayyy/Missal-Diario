#!/usr/bin/env bash
# O HTML segue a regra? Validador do W3C nos arquivos e em cada tela já montada pelo JavaScript. Precisa de Java e de: npm install --no-save vnu-jar
# O que sobra do desenho antigo, que ninguém vê (aria-label sem papel, seção sem título, letras do Google com "as"), não conta.
set -u; cd "$(dirname "$0")/.."; T="$(mktemp -d)"; node analise/html_telas.cjs "$T" >/dev/null
CONHECIDOS=': info: |attribute must not be specified on any|Section lacks heading|role is unnecessary|with an “as” attribute must have|first occurrence of ID|Picked up'
J="$(node -p 'require("vnu-jar")' 2>/dev/null)"; [ -f "$J" ] || J="$(find node_modules/vnu-jar -name 'vnu.jar' 2>/dev/null | head -1)"
[ -f "$J" ] || { echo "PROBLEMA: o validador do W3C não veio (vnu-jar): nada foi conferido"; echo "FIM HTML: 1 problema(s)"; exit 0; }
java -jar "$J" --stdout --format gnu index.html 404.html Missal-Diario-Standalone.html "$T"/*.html 2>&1 | grep -vE "$CONHECIDOS" | sed -E 's/^"?(file:)?[^"]*\/([^"\/]+)"?:([0-9.-]+): /\2 linha \3: /' | cut -c1-260 > "$T/achados.txt"
sed 's/^/PROBLEMA: /' "$T/achados.txt" | head -40
echo "FIM HTML: $(wc -l < "$T/achados.txt") problema(s) — 3 arquivos e $(ls "$T"/*.html | wc -l) telas"
