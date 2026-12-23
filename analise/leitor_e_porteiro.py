"""Tudo o que o leitor pode aceitar num folheto (cada prefácio, cada Oração Eucarística e cada bênção, com cada página) passa no porteiro?
Se não passasse, o folheto inteiro ficaria de fora. Um dia de cada tipo, nos próximos doze meses. (A versão rápida roda em toda publicação: check_reader_and_gate.)
Uso: python analise/leitor_e_porteiro.py PARTE/TOTAL"""
import contextlib
import copy
import io
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_quality as cq  # noqa: E402
import liturgical_calendar as lc  # noqa: E402
import ritos_texts as rt  # noqa: E402
import test_special_days as ts  # noqa: E402
import update_folheto as uf  # noqa: E402

parte, total = map(int, (sys.argv[1] if len(sys.argv) > 1 else "1/1").split("/"))
TEXTOS = [None] + [(pagina, nome) for pagina, nome, _ in rt.BLESSING_OPENINGS]
PAGINAS = [None, *map(str, range(578, 594)), *rt.OWN_BLESSINGS]
PREFACIOS = [(f"{titulo} — {sub}" if sub else titulo, pagina) for titulo, pagina, sub, *_ in uf._preface_rows()]
ORACOES = [(titulo, pagina) for pagina, titulo in rt.OE_BY_PAGE.items() if pagina != "537"]
ler_bencao, ler_oracao = uf.read_blessing, uf.leaflet_oe_prefacio
recusas, exemplos, feitas = Counter(), {}, 0


def confere(dia, base, oque):
    """O robô aplica o folheto, com a parte escolhida no lugar do que leria, e o porteiro confere o dia."""
    global feitas
    e, url = copy.deepcopy(base), f"{ts.UPLOADS}{dia:%Y/%m}/{dia:%d_%m}-Prova-Final.pdf"
    e["folhetoDesktopUrl"] = url
    with contextlib.redirect_stdout(io.StringIO()):
        uf.update_entry(e, ts.leaflet(), url)
    e["quick"] = rt.quick_from_tapes(e["tapes"])
    cq.problems.clear()
    cq.check_leaflet_day(dia.isoformat(), e, lc.build_entry(dia))
    feitas += 1
    for p in cq.problems:
        chave = (oque, p.split(": ", 1)[-1][:200])
        recusas[chave] += 1
        exemplos.setdefault(chave, dia)


def bencoes(propria):
    """Tudo o que read_blessing pode devolver: página, texto e, sem página, um número mal lido."""
    mal_lidos = {propria[:i] + n + propria[i + 1:] for i in range(3) for n in "0123456789" if n != propria[i]} if propria.isdigit() else set()
    mal_lidos = sorted(n for n in mal_lidos if uf._valid_blessing_page("p. " + n) is None)
    return [{"page": p, "text": t, "wrong": None} for p in PAGINAS for t in TEXTOS] + [{"page": None, "text": t, "wrong": n} for n in mal_lidos for t in TEXTOS]


vistos, dias, hoje = set(), 0, date.today()
for dia in (hoje + timedelta(days=n) for n in range(365)):
    e = ts.new_entry(dia)
    t = ts.tapes_of(e)
    especial = dia.weekday() == 6 or e["grade"].lower().startswith(("solen", "festa"))
    tipo = (t[5]["page"], t[5]["title"], t[3]["title"], e["celebration"] if especial else e["season"])
    if tipo in vistos:
        continue
    vistos.add(tipo)
    if len(vistos) % total != parte % total:
        continue
    dias += 1
    for b in bencoes(str(t[5]["page"])):
        uf.read_blessing = lambda _texto, b=b: b
        confere(dia, e, "bênção")
    uf.read_blessing = ler_bencao
    for oracao in ORACOES:
        uf.leaflet_oe_prefacio = lambda _texto, _own=None, o=oracao: (None, o)
        confere(dia, e, "Oração")
    for prefacio in PREFACIOS + [(t[3]["title"], t[3]["page"])] * str(t[3]["title"]).startswith("Prefácio"):
        uf.leaflet_oe_prefacio = lambda _texto, _own=None, p=prefacio: (p, ("Oração Eucarística III", "545"))
        confere(dia, e, "prefácio")
    uf.leaflet_oe_prefacio = ler_oracao
for (oque, p), n in recusas.most_common(40):
    print(f"PROBLEMA: {n}× {oque}: {p} (ex.: {exemplos[(oque, p)]})")
print(f"FIM leitor e porteiro {parte}/{total}: {len(recusas)} problema(s) — {dias} tipos de dia, {feitas} respostas possíveis do leitor")
