#!/usr/bin/env bash
# O código, os pacotes e os robôs do GitHub vistos por ferramentas de segurança e de qualidade. Rode na raiz do repositório, com o histórico completo.
set -u; T="$(mktemp -d)"
python3 -m pip install -q pip-audit bandit vulture zizmor pyright ruff pyflakes >/dev/null 2>&1
echo "== pacotes de Python com falha de segurança conhecida (pip-audit)"
python3 -m pip_audit -r requirements.txt -f json -o "$T/pip.json" >/dev/null 2>&1; python3 - "$T/pip.json" <<'P'
import json, sys
# Lidas uma por uma e sem efeito aqui. Só valem enquanto não houver versão corrigida: quando sair, voltam a aparecer.
LIDAS = {"CVE-2026-137940": "Pillow, ImageMath: os robôs não usam essa parte (23/12/2026)"}
try:
    r = json.load(open(sys.argv[1]))
except Exception as e:
    print("PROBLEMA: pip-audit não terminou:", e); sys.exit()
for d in r["dependencies"]:
    v = d.get("vulns") or []
    for i in [i for i in v if i["id"] in LIDAS and not i["fix_versions"]]:
        print("ok, sem correção ainda:", i["id"], "—", LIDAS[i["id"]]); v.remove(i)
    if v:
        print(f"PROBLEMA: {d['name']} {d['version']} — {len(v)} falha(s); corrigidas em: {sorted({x for i in v for x in i['fix_versions']})}; sem correção: {[i['id'] for i in v if not i['fix_versions']]}")
        for i in v[:4]:
            print("     ", i["id"], " ".join((i.get("description") or "").split())[:170])
    else:
        print("ok:", d["name"], d.get("version"))
P
echo "== pacotes de JavaScript (npm audit)"; (cd scripts/lint && npm audit --json 2>/dev/null | python3 -c '
import json,sys
r=json.load(sys.stdin); v=r.get("vulnerabilities",{})
[print("PROBLEMA:",k,x["severity"],x["range"],"conserta com npm audit fix:",x["fixAvailable"]) for k,x in v.items()] or print("ok")')
echo "== bandit (segurança em Python)"; python3 -m bandit -q -r scripts -f json 2>/dev/null | python3 -c '
import json,sys,collections
c=collections.defaultdict(list)
for x in json.load(sys.stdin)["results"]:
    if x["issue_severity"]!="LOW": c[x["test_id"]+" "+x["issue_text"][:110]].append(x["filename"].split("/")[-1]+":"+str(x["line_number"]))
[print("  ?",k,"→",", ".join(v)) for k,v in c.items()]'
echo "== código que ninguém usa (vulture)"; python3 -m vulture scripts --min-confidence 80
echo "== nomes e tipos (pyflakes, pyright)"; python3 -m pyflakes scripts/*.py; python3 -m pyright --pythonversion 3.12 scripts 2>/dev/null | tail -1
echo "== workflows (actionlint, zizmor) e shell (shellcheck)"
(cd "$T" && bash <(curl -fsSL https://raw.githubusercontent.com/rhysd/actionlint/main/scripts/download-actionlint.bash) >/dev/null 2>&1); "$T/actionlint" -oneline .github/workflows/*.yml
python3 -m zizmor --no-progress --format json .github/workflows 2>/dev/null > "$T/z.json" || zizmor --no-progress --format json .github/workflows > "$T/z.json" 2>/dev/null; python3 - "$T/z.json" <<'P'
import collections, json, sys
try:
    c = collections.defaultdict(list)
    for x in json.load(open(sys.argv[1])):
        l = x["locations"][0]; onde = l["symbolic"]["key"].get("Local", {}).get("given_path", "?").split("/")[-1]; linha = l["concrete"]["location"]["start_point"]["row"] + 1
        c[(x["determinations"]["severity"], x["ident"], x["desc"])].append(f"{onde}:{linha} ({l['symbolic'].get('annotation', '')[:70]})")
    for (g, i, d), v in sorted(c.items()):
        print(f"  {g} {i}: {d} — {len(v)}"); [print("       ", a) for a in v[:14]]
except Exception as e:
    print("zizmor não leu:", e)
P
shellcheck -f gcc scripts/*.sh analise/*.sh 2>/dev/null
echo "== senhas no histórico inteiro (gitleaks)"; curl -fsSL https://github.com/gitleaks/gitleaks/releases/download/v8.24.3/gitleaks_8.24.3_linux_x64.tar.gz | tar xz -C "$T" gitleaks
cat > "$T/senhas.toml" <<'S'
[extend]
useDefault = true
[allowlist]
description = "Os dois são públicos, escritos na própria página: a chave Pix da doação e o código de visitas da Cloudflare"
regexes = ['''0173246c-3438-4607-9bba-a1109f9501c3''', '''cb75642ba0fd461cb190865b8bbc390e''']
S
"$T/gitleaks" git --no-banner --redact --config "$T/senhas.toml" --report-format json --report-path "$T/g.json" . >/dev/null 2>&1; python3 -c '
import json,sys
try: r=json.load(open(sys.argv[1]))
except Exception as e: print("PROBLEMA: gitleaks não terminou:",e); sys.exit()
for x in r: print("PROBLEMA: senha no histórico?",x["RuleID"],x["File"],x["StartLine"],x["Commit"][:8],x["Date"][:10])
print(len(r),"achado(s)")' "$T/g.json"
echo "FIM código"
