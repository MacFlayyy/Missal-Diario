"""Os próximos dias do site, lado a lado com a liturgia diária de fora (API aberta que publica a da CNBB): celebração e cor.
Só lê o título e a cor. Cor diferente é PROBLEMA para conferir; os nomes saem lado a lado para ler (nas memórias facultativas
cada um escolhe). Depois do último dia do data.js, usa o calendário do próprio site. Uso: segunda_fonte.py [quantos dias] [só diferenças]"""
import json
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import liturgical_calendar as lc  # noqa: E402

FONTE = "https://liturgia.up.railway.app/v2/?dia={:%d}&mes={:%m}&ano={:%Y}"
texto = (RAIZ / "data.js").read_text(encoding="utf-8")
dados = json.loads(texto[texto.index("{"):texto.rindex("}") + 1])
quantos, so_diferencas = int(sys.argv[1]) if len(sys.argv) > 1 else 45, len(sys.argv) > 2
CORES = {"branc": "Branca", "verde": "Verde", "vermelh": "Vermelha", "rox": "Roxa", "ros": "Roxa (ou rósea)", "pret": "Preta ou roxa"}
VAZIAS = set("de do da dos das e o a os as na no em ou ano feira santo santa sao santos santas festa solenidade memoria facultativa missa dia tempo semana domingo senhor".split())


def palavras(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    return {p for p in re.findall(r"[a-z]{3,}", s) if p not in VAZIAS}


def de_fora(dia):
    for tentativa in range(4):
        try:
            pedido = urllib.request.Request(FONTE.format(dia, dia, dia), headers={"User-Agent": "missaldiario.com.br (conferencia do calendario)"})
            with urllib.request.urlopen(pedido, timeout=30) as r:
                d = json.loads(r.read().decode("utf-8"))
            return " ".join(str(d.get("liturgia") or "?").split()), str(d.get("cor") or "?")
        except Exception as erro:  # noqa: BLE001
            falha = str(erro)[:60]
            time.sleep(4 * (tentativa + 1))
    return f"não respondeu ({falha})", "?"


hoje, problemas, lidos, para_ler = datetime.now(ZoneInfo("America/Sao_Paulo")).date(), 0, 0, 0
for i in range(quantos):
    dia = hoje + timedelta(days=i)
    nosso = dados.get(dia.isoformat()) or lc.build_entry(dia)
    nome, cor = de_fora(dia)
    esperada = next((v for k, v in CORES.items() if cor.lower().startswith(k)), None)
    lidos += esperada is not None
    ruim = esperada is not None and esperada.lower() not in nosso["color"].lower() and not (esperada == "Roxa (ou rósea)" and "Roxa" in nosso["color"])
    problemas += ruim
    comum = palavras(nome) & palavras(" ".join([nosso["celebration"], nosso["grade"], nosso["saint"], nosso["season"]]))
    ler = not comum and palavras(nome)
    para_ler += bool(ler)
    if ruim or ler or not so_diferencas:
        marca = "PROBLEMA: cor diferente" if ruim else "ler" if ler else "ok"
        print(f"{marca} {dia:%d/%m/%Y} | site: {nosso['celebration']} · {nosso['grade']} · {nosso['color']} | fora: {nome} · {cor}", flush=True)
    time.sleep(.4)
print(f"FIM segunda fonte: {problemas} problema(s) — {lidos} de {quantos} dias comparados; {para_ler} nome(s) para ler com calma")
