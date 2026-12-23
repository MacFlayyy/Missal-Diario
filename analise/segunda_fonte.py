"""Os próximos dias do site, lado a lado com a liturgia diária de fora (Canção Nova): celebração e cor. Só lê título e cor de cada dia.
Cor diferente é PROBLEMA para conferir; os nomes saem lado a lado para ler (memória facultativa costuma ser escolha de cada um).
Uso: python analise/segunda_fonte.py [quantos dias]"""
import html
import json
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
FONTE = "https://liturgia.cancaonova.com/pb/liturgia/?sDia={d}&sMes={m:02d}&sAno={a}"
texto = (RAIZ / "data.js").read_text(encoding="utf-8")
dados = json.loads(texto[texto.index("{"):texto.rindex("}") + 1])
quantos = int(sys.argv[1]) if len(sys.argv) > 1 else 40


def limpo(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def raiz_cor(s):
    s = unicodedata.normalize("NFD", s.lower())
    return {"b": "branca", "ve": "verde", "vm": "vermelha", "ro": "roxa", "rs": "rosa", "p": "preta"}.get(
        "vm" if s.startswith("verm") else "rs" if s.startswith("ros") else s[:2] if s[:2] in ("ve", "ro") else s[:1], s)


def de_fora(dia):
    pedido = urllib.request.Request(FONTE.format(d=dia.day, m=dia.month, a=dia.year), headers={"User-Agent": "Mozilla/5.0 (Missal Diario; conferencia do calendario)"})
    with urllib.request.urlopen(pedido, timeout=30) as r:
        pagina = r.read().decode("utf-8", "replace")
    titulo = re.search(r'<h1[^>]*class="[^"]*entry-title[^"]*"[^>]*>(.*?)</h1>', pagina, re.S) or re.search(r"<title>(.*?)</title>", pagina, re.S)
    cor = re.search(r"Cor\s+Lit[úu]rgica\s*:?\s*(?:<[^>]+>\s*)*([A-Za-zÀ-ú]+)", html.unescape(pagina), re.I)
    return limpo(titulo.group(1)) if titulo else "?", cor.group(1) if cor else "?"


hoje, problemas, lidos = datetime.now(ZoneInfo("America/Sao_Paulo")).date(), 0, 0
for i in range(quantos):
    dia = hoje + timedelta(days=i)
    nosso = dados.get(dia.isoformat())
    if not nosso:
        continue
    for tentativa in range(3):
        try:
            nome, cor = de_fora(dia)
            break
        except Exception as erro:  # noqa: BLE001
            nome, cor = f"não respondeu ({erro})", "?"
            time.sleep(5)
    lidos += cor != "?"
    cores = {raiz_cor(c) for c in re.split(r"\s*(?:/|ou)\s*|\s+de manhã\s*|\s+à tarde\s*|[()]", nosso["color"]) if len(c.strip()) > 3}
    diferente = cor != "?" and raiz_cor(cor) not in cores
    problemas += diferente
    print(f"{'PROBLEMA: cor diferente ' if diferente else ''}{dia:%d/%m} | site: {nosso['celebration']} · {nosso['grade']} · {nosso['color']} | fora: {nome} · {cor}", flush=True)
    time.sleep(1)
print(f"FIM segunda fonte: {problemas} problema(s) — {lidos} dias comparados com a Canção Nova")
