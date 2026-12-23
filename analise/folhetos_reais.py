"""Os folhetos de verdade, já publicados pela Arquidiocese, lidos de novo pelo leitor do site: todo folheto da Missa do dia é aceito, sem problema
nas conferências, e o que o site mostra é o que o leitor lê hoje. Depois estraga cada texto (como faria uma leitura ruim) e confere se alguma parte
ERRADA sai como "conferida no folheto", e se o porteiro da publicação recusaria um dia que devia passar. Mostra só decisões e números, nunca o texto. Precisa de internet, poppler-utils e tesseract (português).
Uso: python analise/folhetos_reais.py [parte/total] [versões estragadas por folheto] [dias para trás]"""
import contextlib
import copy
import io
import json
import random
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import check_quality as cq  # noqa: E402
import liturgical_calendar as lc  # noqa: E402
import requests  # noqa: E402
import update_folheto as uf  # noqa: E402
from ritos_texts import OWN_BLESSINGS, leaflet_complete, quick_from_tapes  # noqa: E402
from test_special_days import problems_of  # noqa: E402

ARGS = sys.argv[1:] if __name__ == "__main__" else []
parte, total = map(int, (ARGS[0] if ARGS else "1/1").split("/"))
VERSOES, DIAS = int(ARGS[1]) if len(ARGS) > 1 else 110, int(ARGS[2]) if len(ARGS) > 2 else 400
hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()

# ---------- leituras ruins ----------
FORMA = {"0": "O", "1": "l", "5": "S", "8": "B", "6": "G", "3": "8", "4": "A", "7": "1", "9": "g", "2": "Z"}
TROCA = {"3": "8", "8": "3", "5": "6", "6": "5", "1": "7", "7": "1", "0": "8", "9": "4", "4": "9", "2": "7"}


def digitos(t, r, p=.06):
    return re.sub(r"\d", lambda m: TROCA[m.group(0)] if r.random() < p else m.group(0), t)


def digito_da_pagina(t, r):
    ps = list(re.finditer(r"(?i)p\.?\s*(\d{3})", t))
    if not ps:
        return t
    i = r.choice(ps).start(1) + r.randrange(3)
    return t[:i] + str((int(t[i]) + r.randrange(1, 10)) % 10) + t[i + 1:]


def digito_vira_letra(t, r):
    return re.sub(r"\d", lambda m: FORMA[m.group(0)] if r.random() < .08 else m.group(0), t)


def letras(t, r, p=.03):
    return "".join(r.choice("abcdefghijlmnopqrstuvxz") if c.isalpha() and r.random() < p else c for c in t)


def linhas_a_menos(t, r, p=.12):
    return "\n".join(x for x in t.split("\n") if r.random() > p)


def espacos_a_menos(t, r):
    return re.sub(" ", lambda m: "" if r.random() < .1 else " ", t)


def colunas_misturadas(t, r):
    x = t.split("\n")
    a = r.randrange(max(1, len(x) - 60))
    b = min(len(x), a + 60)
    m = (a + b) // 2
    e, d = x[a:m], x[m:b]
    return "\n".join(x[:a] + [z for par in zip(e, d) for z in par] + e[len(d):] + d[len(e):] + x[b:])


def paginas_fora_de_ordem(t, r):
    x = t.split("\n")
    k = r.randrange(1, max(2, len(x) - 1))
    return "\n".join(x[k:] + x[:k])


def sem_o_fim(t, r):
    return t[:int(len(t) * r.uniform(.25, .95))]


def sem_o_comeco(t, r):
    return t[int(len(t) * r.uniform(.05, .6)):]


def de_tudo_um_pouco(t, r):
    return letras(linhas_a_menos(digitos(t, r, .02), r, .05), r, .01)


RUINS = [digitos, digito_da_pagina, digito_vira_letra, letras, linhas_a_menos, espacos_a_menos, colunas_misturadas, paginas_fora_de_ordem, sem_o_fim, sem_o_comeco, de_tudo_um_pouco]


# ---------- leitura ----------
def lista():
    """(endereço, data da Missa) dos folhetos publicados nesse período."""
    achados = {}
    for pagina in range(1, 8):
        r = requests.get(uf.BASE + "/wp-json/wp/v2/media", params={"search": "Povo", "per_page": 100, "page": pagina}, headers=uf.UA, timeout=40)
        if not r.ok:
            break
        registros = r.json()
        for x in registros:
            u = str(x.get("source_url") or "")
            m = re.search(r"(?<!\d)([0-3]?\d)_([01]?\d)(?!\d)", u.rsplit("/", 1)[-1])
            pasta = re.search(r"/(\d{4})/(\d\d)/", u)
            if not (u.lower().endswith(".pdf") and "povo" in uf.norm(u) and m and pasta):
                continue
            ano, mes, d, mm = int(pasta[1]), int(pasta[2]), int(m[1]), int(m[2])
            with contextlib.suppress(ValueError):
                dia = date(ano + (mes >= 11 and mm <= 2), mm, d)
                if hoje - timedelta(days=DIAS) <= dia:
                    achados[u] = dia
        if len(registros) < 100:
            break
    return sorted(achados.items(), key=lambda x: (x[1], x[0]))


def aplicar(dia, texto, url):
    e = lc.build_entry(dia)
    e["quick"], e["folhetoDesktopUrl"] = quick_from_tapes(e["tapes"]), url
    with contextlib.redirect_stdout(io.StringIO()):
        uf.update_entry(e, texto, url)
    e["quick"] = quick_from_tapes(e["tapes"])
    return e


def decisoes(e):
    """Só o que o site marcaria como "Conferido no folheto"."""
    t, out = {x["n"]: x for x in e["tapes"]}, {}
    if t[1].get("verifiedByFolheto"):
        out["saudação"], out["ato penitencial"] = str(t[1]["details"][0][0]), str(t[1]["details"][1][0])
    if t[2].get("verifiedByFolheto"):
        out["Missa"] = str(t[2]["page"])
    if t[3].get("verifiedByFolheto"):
        out["prefácio"] = str(t[3]["page"])
    if t[4].get("verifiedByFolheto"):
        out["oração"] = str(t[4]["page"]).replace("537", "536")
        acl = next((str(x[1]) for x in t[4]["details"] if x[0] == "Aclamação"), "")
        if acl and "sugestão" not in acl:
            out["aclamação"] = acl
    if t[5].get("verifiedByFolheto"):
        # O Missal repete a mesma bênção em mais de uma página (a do Natal, a da Páscoa…): trocar uma pela outra não é erro.
        pagina, nome = str(t[5]["page"]), str(t[5]["title"]).partition(" — ")[2]
        out["bênção"] = OWN_BLESSINGS.get(pagina) or (nome if nome in OWN_BLESSINGS.values() else pagina)
    return out


def recusas(dia, e):
    """O que o porteiro da publicação recusaria neste dia por causa do folheto (mesmo num dia que já passou)."""
    cq.problems.clear()
    cq.check_leaflet_day(dia.isoformat(), e, lc.build_entry(dia))
    achados = list(cq.problems)
    cq.problems.clear()
    return achados


def main():
    s = (RAIZ / "data.js").read_text(encoding="utf-8")
    site = json.loads(s[s.index("{"):s.rindex("}") + 1])
    ruins = lidos = completos = versoes = 0
    errados, perdidas = Counter(), Counter()
    todos = lista()
    for url, dia in todos[parte - 1::total]:
        nome = url.rsplit("/", 1)[-1][:70]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                texto = uf.pdf_text(url, allow_ocr=True)
            e = aplicar(dia, texto, url)
        except Exception as erro:  # noqa: BLE001
            ruins += 1
            print(f"PROBLEMA: {dia} {nome}: não deu para ler ({str(erro)[:120]})", flush=True)
            continue
        lidos += 1
        certo, completo = decisoes(e), leaflet_complete(e)
        completos += completo
        for p in (problems_of(dia.isoformat(), e) + recusas(dia, e))[:3]:
            ruins += 1
            print(f"PROBLEMA: {dia} {nome}: {p}", flush=True)
        no_site = site.get(dia.isoformat())
        if no_site and url in (no_site.get("folhetoDesktopUrl"), no_site.get("folhetoMobileUrl"), no_site.get("folhetoUrl")) and no_site.get("officialLeafletApplied"):
            dif = {k: (v, certo.get(k)) for k, v in decisoes(no_site).items() if k in certo and certo[k] != v and "Invocações alternativas" not in v}   # (25/10/2026: completado à mão)
            if dif:
                ruins += 1
                print(f"PROBLEMA: {dia} {nome}: o site mostra uma coisa e o leitor lê outra: {dif}", flush=True)
        print(f"{'completo ' if completo else 'em parte'} {dia} {nome}: {certo}", flush=True)
        r = random.Random(nome)
        base = copy.deepcopy(certo)
        for i in range(VERSOES):
            faz = RUINS[i % len(RUINS)]
            try:
                estragado = aplicar(dia, faz(texto, r), url)
                lido = decisoes(estragado)
            except Exception as erro:  # noqa: BLE001
                ruins += 1
                print(f"PROBLEMA: {dia} {nome}, {faz.__name__}: o leitor quebrou ({str(erro)[:120]})", flush=True)
                continue
            versoes += 1
            for p in recusas(dia, estragado)[:1]:
                errados[f"o porteiro recusaria o dia: {p[:150]} ({faz.__name__})"] += 1
            for k in set(lido) | set(base):
                if k in lido and k in base and lido[k] != base[k]:
                    errados[f"{k}: {base[k][:50]} → {lido[k][:50]} ({faz.__name__})"] += 1
                elif k in base and k not in lido:
                    perdidas[k] += 1
    for k, n in errados.most_common(30):
        print(f"PROBLEMA: {'' if k.startswith('o porteiro') else 'parte errada marcada como conferida, '}{n}×: {k}")
    print(f"FIM folhetos reais {parte}/{total}: {ruins + len(errados)} problema(s) — {lidos} folhetos lidos, {completos} completos; {versoes} versões estragadas, em que a parte vira sugestão: {dict(perdidas)}")


if __name__ == "__main__":
    main()
