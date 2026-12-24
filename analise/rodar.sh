#!/usr/bin/env bash
# Um grupo de análises por vez, sempre do mesmo jeito, aqui ou no GitHub:   bash analise/rodar.sh GRUPO [parte/total]
# Sem Safari e Firefox instalados: MOTORES=chromium. Só lê: não publica nem muda nada no site. Nunca termina em erro; o que achou fica em resultado-GRUPO….txt (linhas PROBLEMA, PONTO CEGO e FIM).
set -u; cd "$(dirname "$0")/.."; G="${1:-}"; P="${2:-1/1}"; M="${MOTORES:-chromium webkit firefox}"; [ "$M" != chromium ] || export AUDIT_CHROMIUM_ONLY=1; R="$PWD/resultado-$G-${P/\//de}.txt"; : > "$R"
faz() {   # faz MINUTOS comando…
  local m="$1"; shift; echo "== $*"; echo "== $*" >> "$R"
  timeout "$((m*60))" "$@" 2>&1 | tee /tmp/saida-"$G".txt; local c="${PIPESTATUS[0]}"
  grep -aE '^(PROBLEMA|PONTO CEGO|FIM|FALHA|FAIL|A ANÁLISE|A CONFERÊNCIA)' /tmp/saida-"$G".txt | cut -c1-600 >> "$R"
  [ "$c" != 0 ] || grep -aq '^FIM' /tmp/saida-"$G".txt || echo "FIM (terminou bem): $(grep -acE '^(OK|PASS|PASSOU)' /tmp/saida-"$G".txt) conferência(s)" >> "$R"   # as auditorias não escrevem FIM
  [ "$c" = 0 ] || echo "PROBLEMA: não terminou direito (código $c; 124 = passou do tempo): $*" | tee -a "$R"
}
pip_() { python3 -c "import $1" 2>/dev/null || python3 -m pip install -q "$2" >/dev/null 2>&1; }
# (Tudo de uma vez: um segundo "npm install --no-save" apaga o que o primeiro trouxe.)
npm_() { local falta=""; for p in "$@"; do node -e "require.resolve('${p%@*}/package.json')" 2>/dev/null || falta="sim"; done; [ -z "$falta" ] || for i in 1 2 3; do npm install --no-save "$@" >/dev/null 2>&1 && break; sleep 20; done; }
navegador() {   # navegador MOTORES…: Playwright mais novo (é o que os aparelhos usam hoje), ícones gerados e o site numa porta desta máquina
  local n i ok; npm_ playwright@latest ${EXTRAS:-}
  for n in "$@"; do   # um de cada vez, com novas tentativas; se não vier, a análise diz (sem navegador, "0 problemas" não valeria nada)
    for i in 1 2 3 4; do
      ok="$(node -e 'const p=require("playwright");p[process.argv[1]].launch().then(async b=>{console.log(b.version());await b.close()}).catch(()=>process.exit(1))' "$n" 2>/dev/null)" && { echo "navegador $n $ok"; break; }
      [ -n "${SEM_INSTALAR:-}" ] && break; timeout 900 npx playwright install --with-deps "$n" > /tmp/instala.txt 2>&1 || sleep 20
    done
    [ -n "$ok" ] || { echo "PROBLEMA: o navegador $n não veio, e as análises dele não valem: $(tail -3 /tmp/instala.txt 2>/dev/null | tr '\n' ' ' | cut -c1-300)" | tee -a "$R"; }
  done
  [ -f app-icon-192.png ] && [ -f brand-logo.webp ] || { python3 -m pip install -q -r requirements.txt >/dev/null 2>&1; python3 scripts/build_app_icons.py; python3 scripts/build_brand_logo.py; } >/dev/null
  if [ -z "${ORIGEM:-}" ]; then export ORIGEM=http://127.0.0.1:8765/; python3 -m http.server 8765 --bind 127.0.0.1 >/dev/null 2>&1 & sleep 2; fi
}
leitor() { python3 -m pip install -q -r requirements.txt >/dev/null 2>&1; command -v tesseract >/dev/null && command -v pdftoppm >/dev/null || { sudo apt-get update -qq; sudo apt-get install -y -qq tesseract-ocr tesseract-ocr-por poppler-utils; } >/dev/null 2>&1; export OMP_THREAD_LIMIT=1; }
trimestre() { python3 -c "
from datetime import date,timedelta as t; n,d=map(int,'$P'.split('/')); h=date.today()+t(1); k=365//d; print(h+t(k*(n-1)),h+t(k*n-1))"; }

case "$G" in
  codigo)       faz 25 bash analise/codigo.sh; faz 5 bash analise/dominio.sh; faz 5 python3 analise/calendario_do_zero.py 2026 2066; faz 10 python3 analise/segunda_fonte.py 60 ;;
  regras)       EXTRAS="axe-core vnu-jar lighthouse"; navegador chromium; export CHROME_PATH="$(node -p 'require("playwright").chromium.executablePath()')"
                faz 15 node analise/acessibilidade.cjs; faz 10 node analise/contraste.cjs; faz 10 bash analise/html.sh; faz 10 bash analise/compatibilidade.sh
                for m in celular computador; do faz 6 node analise/lighthouse.cjs https://missaldiario.com.br/ $m; done ;;
  textos)       navegador chromium; pip_ language_tool_python language-tool-python; faz 10 node analise/textos.cjs /tmp/textos.json; faz 25 python3 analise/portugues.py /tmp/textos.json
                python3 analise/nomes_dados.py /tmp/nomes.json; faz 10 node analise/nomes.cjs /tmp/nomes.json; faz 10 node analise/nomes_imagem.cjs /tmp/nomes.json ;;
  navegadores)  navegador $M; faz 20 node analise/navegadores.cjs "${M// /,}"; faz 10 node analise/temas.cjs "${M// /,}"; for m in $M; do faz 10 node analise/servidor_falha.cjs . $m; done ;;
  auditorias)   navegador $M; export AUDIT_ORIGIN="$ORIGEM" AUDIT_SKIP_PUBLIC=1; python3 scripts/build_standalone.py >/dev/null
                for a in retrato-audit behavior-audit today-public-audit full-site-audit mobile-visual-audit deep-visual-audit; do faz 25 node "scripts/$a.cjs"; done ;;
  uso)          navegador $M; faz 10 node analise/fusos.cjs; faz 10 node analise/uso_longo.cjs; for m in $M; do faz 12 node analise/estragado.cjs $m 300; done ;;
  toques)       navegador $M; faz 14 node analise/toques.cjs 500 1,2,3 chromium 1; faz 9 node analise/toques.cjs 400 4,5 chromium 0; case "$M" in *firefox*) faz 9 node analise/toques.cjs 400 6,7 firefox 1 ;; esac
                case "$M" in *webkit*) SEM=voltar,avancar,recarregar NOHIST=1 faz 9 node analise/toques.cjs 400 8,9 webkit 1 ;; esac ;;   # (o WebKit do Linux cai ao voltar e recarregar, até numa página de 10 linhas)
  antigas)      navegador $M; for m in $M; do IMAGENS="$PWD" faz 22 node analise/versoes_antigas.cjs . $m "$P"; done ;;
  porteiro)     python3 -m pip install -q -r requirements.txt >/dev/null 2>&1; python3 scripts/build_standalone.py >/dev/null; faz 45 python3 analise/porteiro.py . 200 "${P%%/*}"; faz 25 python3 analise/leitor_e_porteiro.py "$P" ;;
  folhetos)     leitor; [ "${P%%/*}" != 1 ] || faz 10 python3 analise/leituras_cortadas.py; faz 50 python3 analise/folhetos_reais.py "$P" "${VERSOES:-220}" ;;
  futuro)       python3 -m pip install -q -r requirements.txt >/dev/null 2>&1; navegador chromium; read -r I F <<< "$(trimestre)"; faz 45 python3 analise/robo_no_futuro.py "$I" "$F"; faz 20 python3 analise/pagina_no_futuro.py "$I" "$F" 7; faz 6 python3 analise/meia_noite.py "$F"
                [ "${P%%/*}" != 1 ] || for d in "2028-02-27 2028-03-02" "2033-12-23 2033-12-27" "2038-06-22 2038-06-26" "2044-02-28 2044-03-01" "2099-12-30 2100-01-02"; do faz 4 python3 analise/robo_no_futuro.py $d; done ;;   # anos distantes
  robos)        python3 -m pip install -q -r requirements.txt >/dev/null 2>&1; faz 65 python3 analise/mutantes_robos.py "PARTE=$P" ;;
  mutacao)      # primeiro "mutacao lista" (deixa mudancas.json), depois "mutacao 1/14"…
                EXTRAS="acorn@8"; navegador chromium; python3 scripts/build_standalone.py >/dev/null
                if [ "$P" = lista ]; then faz 30 node analise/mutantes_pagina.cjs lista mudancas.json; else MINUTOS=60 faz 75 node analise/mutantes_pagina.cjs roda mudancas.json "$P" 9999 4; fi ;;
  *) echo "Grupos: codigo regras textos navegadores auditorias uso toques antigas porteiro folhetos futuro robos mutacao (o que cada um faz está em analise/LEIA-ME.md)"; rm -f "$R"; exit 0 ;;
esac
echo; echo "===== RESULTADO $G $P"; cat "$R"; exit 0
