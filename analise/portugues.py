"""Revisão de português (LanguageTool, pt-BR) de tudo o que se lê no site.
Uso: portugues.py textos.json   (a lista vem de textos.cjs; precisa de: pip install language-tool-python)
Fragmentos curtos geram muito alarme falso: por isso os achados saem agrupados por regra, para ler a olho."""
import collections
import json
import re
import sys

import language_tool_python

IGNORAR = {"WHITESPACE_RULE", "UPPERCASE_SENTENCE_START", "PT_WEASELWORD", "CONSECUTIVE_SPACES", "DOUBLE_PUNCTUATION"}
textos = json.load(open(sys.argv[1], encoding="utf-8"))
ferramenta = language_tool_python.LanguageTool("pt-BR")
regras, palavras, vistos = collections.defaultdict(list), collections.Counter(), set()
for item in textos:
    for linha in re.split(r"\n+", re.sub(r"[*\\]{1,2}", "", item["texto"])):
        linha = linha.strip()
        if len(linha) < 4 or linha in vistos:
            continue
        vistos.add(linha)
        for m in ferramenta.check(linha):
            regra = getattr(m, "ruleId", None) or getattr(m, "rule_id", "?")
            tam = getattr(m, "errorLength", None) or getattr(m, "error_length", 0)
            trecho = linha[m.offset:m.offset + tam]
            if regra in IGNORAR:
                continue
            if "HUNSPELL" in regra or "MORFOLOGIK" in regra:
                palavras[trecho] += 1
            else:
                regras[regra].append((trecho, linha[max(0, m.offset - 40):m.offset + tam + 40], m.message[:110], (m.replacements or [])[:3], item["onde"]))
print(f"{len(vistos)} frases lidas")
print("PALAVRAS que o corretor não conhece:", ", ".join(f"{p} ({n})" for p, n in palavras.most_common(400)))
for regra, casos in sorted(regras.items(), key=lambda x: -len(x[1])):
    print(f"REGRA {regra}: {len(casos)} caso(s) — {casos[0][2]}")
    for trecho, ao_redor, _, troca, onde in casos[:7]:
        print(f"    «{trecho}» em “{ao_redor}” → {troca} [{onde}]")
print(f"FIM português: {len(regras)} tipo(s) de achado para ler")
