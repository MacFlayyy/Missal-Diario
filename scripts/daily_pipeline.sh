#!/usr/bin/env bash
# Pipeline diário do Missal Diário, com rede de segurança.
#
# 1ª tentativa: gera o dia, aplica os folhetos, passa o robô corretor e roda
# TODAS as verificações.
# Se algo falhar por causa de um folheto (leitura ruim do PDF escaneado, regra
# nova etc.), o site NÃO fica sem o dia: as mudanças do folheto são desfeitas,
# o dia é gerado de novo pelo Missal e TODAS as verificações rodam outra vez.
# Nada é publicado sem passar nos testes; só o folheto problemático fica de fora
# e é avisado (aviso no GitHub + issue no repositório).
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

LOG="$(mktemp)"
if { python scripts/update_folheto.py && run_checks; } 2>&1 | tee "$LOG"; [ "${PIPESTATUS[0]}" -eq 0 ]; then
  echo "Pipeline completo com folhetos: OK"
  exit 0
fi

echo "::warning title=Folheto não aplicado::A leitura de algum folheto falhou nas verificações. Publicando o dia pelo Missal, sem as mudanças do folheto."
for f in $FILES; do cp "$SNAP/$f" "$f"; done

if ! run_checks; then
  echo "::error::As verificações falharam também sem os folhetos. Nada foi publicado."
  exit 1
fi

if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "fallback=1" >> "$GITHUB_OUTPUT"; fi
# Folhetos que o robô encontrou e leu antes de a verificação falhar. Assim a
# conferência do domingo sabe que o folheto JÁ saiu (e não diz "não publicado").
grep -oE "^\[folheto\] [0-9]{4}-[0-9]{2}-[0-9]{2} \([a-z]+\): https?://[^ ]+" "$LOG" \
  | sed -E 's/^\[folheto\] ([0-9-]+) \([a-z]+\): (.*)$/\1 \2/' > /tmp/folhetos-encontrados.txt || true
{
  echo "## ⚠️ Folheto não aplicado nesta execução"
  echo "O dia foi publicado normalmente pelo Missal, sem as mudanças dos folhetos."
  echo
  echo "Folhetos lidos nesta execução:"
  echo '```'
  cat /tmp/folhetos-encontrados.txt 2>/dev/null
  echo '```'
  echo "Verificação que falhou:"
  echo '```'
  # Mostra o erro completo (arquivo, linha e teste), não só "AssertionError".
  awk '/^Traceback/{buf=""; on=1} on{buf=buf $0 "\n"} on && /^[A-Za-z_.]*(Error|Exception)/{last=buf; on=0} END{printf "%s", last}' "$LOG"
  grep -E "^(FALHA|FAIL|ERRO)" "$LOG" | tail -10
  echo '```'
} > /tmp/folheto-falha.md
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then cat /tmp/folheto-falha.md >> "$GITHUB_STEP_SUMMARY"; fi
exit 0
