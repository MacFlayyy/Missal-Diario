"""Revisão de português (LanguageTool, pt-BR) de tudo o que se lê no site, menos o que já foi lido e está certo (nomes em
palavras_conhecidas.txt e os casos abaixo). Uso: portugues.py textos.json   (a lista vem de textos.cjs; pip install language-tool-python)"""
import collections
import json
import re
import sys
from pathlib import Path

import language_tool_python

# Regras que só apontam estilo ou não servem para título, data e frase curta (lidas uma a uma em 23/12/2026).
IGNORAR = {"WHITESPACE_RULE", "UPPERCASE_SENTENCE_START", "PT_WEASELWORD", "CONSECUTIVE_SPACES", "DOUBLE_PUNCTUATION", "UNLIKELY_OPENING_PUNCTUATION",
           "AO90_WEEKDAYS_CASING_PT_BR", "PT_DATE_WEEKDAY_CURRENTYEAR", "UPPERCASE_AFTER_COMMA", "NUMBER_ABREVIATION"}
CERTOS = {"Para que continue", "para que tenha", "app", "as vezes", "Tomás More", "São Leão"}
nomes = set((Path(__file__).parent / "palavras_conhecidas.txt").read_text(encoding="utf-8").split())
textos = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
ferramenta = language_tool_python.LanguageTool("pt-BR")
achados, vistos = collections.OrderedDict(), set()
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
            if regra in IGNORAR or trecho in CERTOS or (("HUNSPELL" in regra or "MORFOLOGIK" in regra) and trecho in nomes):
                continue
            achados.setdefault((regra, trecho), []).append((linha[max(0, m.offset - 40):m.offset + tam + 40], m.message[:110], (m.replacements or [])[:3], item["onde"]))
for (regra, trecho), casos in achados.items():
    ao_redor, motivo, troca, onde = casos[0]
    print(f"PROBLEMA: «{trecho}» em “{ao_redor}” → {troca} ({motivo}) [{onde}, {len(casos)}×, {regra}]")
print(f"FIM português: {len(achados)} problema(s) — {len(vistos)} frases lidas")
