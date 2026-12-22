#!/usr/bin/env bash
# Pipeline diário do Missal Diário, com rede de segurança.
#
# 1ª tentativa: gera o dia, aplica os folhetos, passa o robô corretor e roda
# TODAS as verificações.
# Se algo falhar, as mudanças são desfeitas e os folhetos são aplicados UM POR
# VEZ, cada um com TODAS as verificações. Os aprovados vão ao ar; só o folheto
# problemático fica de fora e é avisado (aviso no GitHub + issue).
# Nada é publicado sem passar nos testes.
set -u

FILES="data.js status.js devocoes.js index.html sw.js Missal-Diario-Standalone.html"
SNAP="$(mktemp -d)"

run_checks() {
  # Robô corretor: arruma sozinho o que estiver fora do padrão antes de verificar.
  python scripts/build_devotions.py \
  && python scripts/auto_fix.py \
  && python scripts/validate_daily.py \
  && python scripts/bump_daily_version.py \
  && python scripts/build_standalone.py \
  && python scripts/verify_daily.py \
  && python scripts/test_regressions.py \
  && python scripts/check_missal_references.py \
  && python scripts/check_quality.py
}

python scripts/generate_daily.py || exit 1

for f in $FILES; do cp "$f" "$SNAP/$f"; done

if [ "${SKIP_FOLHETO:-0}" = "1" ]; then
  echo "Leitor de folhetos indisponível: mantendo os folhetos já aplicados."
  run_checks || exit 1
  exit 0
fi

# Folhetos da Missa do dia lidos nesta execução ("2027-01-01 https://…"). A
# conferência final usa a lista para achar folheto que saiu e não foi aplicado.
list_found() {
  grep -oE '^\[folheto\] [0-9]{4}-[0-9]{2}-[0-9]{2} \([a-z]+\): https?://[^ ]+' "$LOG" \
    | sed -E 's/^\[folheto\] ([0-9-]+) \([a-z]+\): (.*)$/\1 \2/' | sort -u -k1,1 > /tmp/folhetos-encontrados.txt || true
}

LOG="$(mktemp)"
if { python scripts/update_folheto.py && run_checks; } 2>&1 | tee "$LOG"; [ "${PIPESTATUS[0]}" -eq 0 ]; then
  list_found
  echo "Pipeline completo com folhetos: OK"
  exit 0
fi

echo "Alguma verificação falhou com todos os folhetos juntos. Tentando um folheto por vez."
list_found
for f in $FILES; do cp "$SNAP/$f" "$f"; done

if ! run_checks > /dev/null 2>&1; then
  echo "::error::As verificações falharam também sem os folhetos. Nada foi publicado."
  run_checks
  exit 1
fi

# Datas dos folhetos lidos nesta execução, da mais próxima para a mais distante.
DATES="$( { grep -oE '^\[folheto\] [0-9]{4}-[0-9]{2}-[0-9]{2} ' "$LOG"; \
            grep -oE '^\[folheto-diagnostico\] [0-9]{4}-[0-9]{2}-[0-9]{2} ' "$LOG"; } \
          | awk '{print $2}' | sort -u )"

OK_DATES=""
FAILED_DATES=""
ONE="$(mktemp -d)"
for d in $DATES; do
  for f in $FILES; do cp "$f" "$ONE/$f"; done
  DLOG="$(mktemp)"
  if { FOLHETO_ONLY="$d" python scripts/update_folheto.py && run_checks; } > "$DLOG" 2>&1; then
    echo "Folheto de $d aplicado e aprovado em todas as verificações."
    OK_DATES="$OK_DATES $d"
  else
    echo "::warning title=Folheto de $d não aplicado::Falhou nas verificações; os demais folhetos seguem normalmente."
    for f in $FILES; do cp "$ONE/$f" "$f"; done
    FAILED_DATES="$FAILED_DATES $d"
    { echo "### Folheto de $d"; echo '```'
      awk '/^Traceback/{buf=""; on=1} on{buf=buf $0 "\n"} on && /^[A-Za-z_.]*(Error|Exception)/{last=buf; on=0} END{printf "%s", last}' "$DLOG"
      grep -E "^(FALHA|FAIL|ERRO)" "$DLOG" | tail -10
      echo '```'; } >> /tmp/folheto-falha-detalhe.md
  fi
done

# Garantia final: o conjunto que vai ao ar passa em todas as verificações.
if ! run_checks; then
  echo "::warning::O conjunto final falhou; publicando sem nenhum folheto novo."
  for f in $FILES; do cp "$SNAP/$f" "$f"; done
  run_checks || exit 1
  FAILED_DATES="$DATES"; OK_DATES=""
fi

echo "Folhetos aplicados:${OK_DATES:- nenhum}"
[ -z "$FAILED_DATES" ] && { echo "Pipeline completo com folhetos (aplicados um a um): OK"; exit 0; }

if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "fallback=1" >> "$GITHUB_OUTPUT"; fi
{
  echo "## ⚠️ Folheto não aplicado nesta execução"
  echo "Folhetos aplicados normalmente:${OK_DATES:- nenhum}"
  echo
  echo "Ficaram de fora (o site mostra esses dias pelo Missal):$FAILED_DATES"
  echo
  cat /tmp/folheto-falha-detalhe.md 2>/dev/null
} > /tmp/folheto-falha.md
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then cat /tmp/folheto-falha.md >> "$GITHUB_STEP_SUMMARY"; fi
exit 0
