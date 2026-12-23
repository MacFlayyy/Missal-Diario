"""O leitor de folhetos, com cada texto do Missal cortado ou trocado em cada ponto, um por um (folhetos_reais.py estraga ao acaso; aqui é tudo).

Prefácio, Oração Eucarística, aclamação, saudação e ato penitencial: nome ou subtítulo cortado em cada palavra, número romano trocado, página com cada
algarismo trocado, título perdido. Com uma pista errada, ou com o texto pela metade, o leitor pode ficar na dúvida (vira sugestão), mas nunca pode dizer
que é outro. Uso: python analise/leituras_cortadas.py"""
import itertools
import random
import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import retrato_robos as rr  # noqa: E402
import ritos_texts as rt  # noqa: E402
import update_folheto as uf  # noqa: E402
from folhetos_reais import aplicar, decisoes  # noqa: E402
from test_special_days import UPLOADS, leaflet, printed_leaflet  # noqa: E402

total, certos, errados = Counter(), Counter(), {}


def conta(tipo, certo, lido, texto):
    total[tipo] += 1
    if lido == certo:
        certos[tipo] += 1
    elif lido is not None:
        errados.setdefault((tipo, certo, lido), texto[:150])


# ---------- prefácios ----------
linhas = uf._preface_rows()
iguais = {(t, s) for t, _, s, _ in linhas}                # "da Ascensão II — O mistério da Ascensão" também existe: não é número errado


def prefacio(tipo, texto, impressa, certa, proprio=None):
    lido = uf._choose_preface(texto, impressa, proprio)
    conta(f"prefácio, {tipo}", certa, lido and lido[1], f"{texto} (p. {impressa})")


def trocas(pagina):
    return [pagina[:i] + d + pagina[i + 1:] for i in range(len(pagina)) for d in "0123456789" if d != pagina[i]]


for titulo, pagina, sub, e_proprio in linhas:
    proprio = (f"{titulo} — {sub}", pagina) if e_proprio else None
    nome = titulo.removeprefix("Prefácio ")
    ps, ss = nome.split(), sub.split()
    if not e_proprio:
        for k in range(1, len(ps) + 1):
            prefacio("nome cortado", " ".join(ps[:k]), None, pagina)
            prefacio("nome cortado, com a página", " ".join(ps[:k]), pagina, pagina)
            for j in range(1, len(ss) + 1):
                prefacio("nome e subtítulo cortados", " ".join(ps[:k]) + " - " + " ".join(ss[:j]), None, pagina)
        for k in range(1, len(ps)):
            prefacio("sem o começo do nome", " ".join(ps[k:]), None, pagina)
            prefacio("sem o começo do nome, com a página", " ".join(ps[k:]), pagina, pagina)
            prefacio("sem o começo do nome, com o subtítulo", " ".join(ps[k:]) + " - " + sub, None, pagina)
        numero = re.search(r" [IVX]+A?$", nome)
        for outro in ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX") if numero else ():
            trocado = nome[:numero.start()] + " " + outro
            if trocado != nome and ("Prefácio " + trocado, sub) not in iguais:
                for tipo, texto, impressa in (("número trocado", f"{trocado} - {sub}", None), ("número trocado, com a página", f"{trocado} - {sub}", pagina), ("número trocado, sem subtítulo", trocado, pagina)):
                    prefacio(tipo, texto, impressa, pagina)
        for trocada in trocas(pagina):
            prefacio("um algarismo trocado", nome, trocada, pagina)
            prefacio("um algarismo trocado, com subtítulo", f"{nome} - {sub}", trocada, pagina)
    for j in range(1, len(ss) + 1):
        prefacio("só o subtítulo, cortado", " ".join(ss[:j]), None, pagina, proprio)
        prefacio("nome ilegível e subtítulo cortado", "xqz wkv - " + " ".join(ss[:j]), None, pagina, proprio)
        prefacio("só o fim do subtítulo", " ".join(ss[j - 1:]), None, pagina, proprio)

# ---------- Oração Eucarística: título, página, nome e frase própria, com no máximo uma pista errada ----------
for pagina, titulo in rt.OE_BY_PAGE.items():
    certa = "536" if pagina == "537" else pagina          # (a mesma Oração II, com outro prefácio)
    nome, _, sub = titulo.partition(" — ")
    raiz, _, numero = nome.rpartition(" ")
    irmas = max(3, sum(x.startswith(raiz + " ") and x != titulo for x in set(rt.OE_BY_PAGE.values())) + 1)
    frases = [f for paginas, todas in uf.OE_PHRASES if certa in paginas for f in todas]
    titulos = [("certo", nome), ("sem o número", raiz), ("perdido", "")] + [("trocado", f"{raiz} {n}") for n in ("I", "II", "III", "IV", "V")[:irmas] if n != numero]
    paginas = [("certa", pagina), ("perdida", None)] + [("trocada", x) for x in trocas(pagina)]
    for (a, t), (b, p), frase, s in itertools.product(titulos, paginas, ["", *frases, "\n".join(frases)], {"", sub}):
        if (a, b) != ("trocado", "trocada"):
            texto = " - ".join(x for x in (t.upper(), s, f"MR., p.{p}" if p else "") if x) + "\n" + frase
            lida = uf.leaflet_oe_prefacio(texto)[1]
            conta(f"Oração, título {a}, página {b}", certa, lida and lida[1].replace("537", "536"), texto)

# ---------- aclamação, com e sem a resposta, as duas cortadas em cada palavra ----------
for frase, resposta in rt.ACLAMACOES.items():
    fs, rs = frase.split(), resposta.split()
    for k, j, meio, antes in itertools.product(range(len(fs) + 1), range(len(rs) + 1), ("\n", "\nT.: ", " ", "\n\nT. "), ("", "em memória de mim.\n", "P.: ")):
        texto = f"ORAÇÃO EUCARÍSTICA III\n{antes}{' '.join(fs[:k])}{meio}{' '.join(rs[:j])}\nPR.: Celebrando, pois, a memória da morte"
        conta("aclamação " + ("inteira" if k == len(fs) else "cortada"), frase, uf.detect_acclamation(texto), texto)

# ---------- saudação e ato penitencial, sem o fim e sem o começo ----------
for certo, texto in rt.SAUDACOES.items():
    ps = texto.split()
    for j, cruz in itertools.product(range(1, len(ps) + 1), ("", "Em nome do Pai e do Filho e do Espírito Santo. Amém.\n")):
        for parte in (ps[:j], ps[j - 1:]):
            conta("saudação cortada", certo, uf.leaflet_initial_choices(leaflet("x", rites=cruz + " ".join(parte), ato="nada"))[0], " ".join(parte))
for certo, texto in rt.ATO_PENITENCIAL.items():
    ps = texto.split()
    for j in range(1, len(ps) + 1):
        for parte in (ps[:j], ps[j - 1:]):
            conta("ato penitencial cortado", certo, uf.leaflet_initial_choices(leaflet("x", ato=" ".join(parte)))[1], " ".join(parte))

# ---------- folhetos inteiros, com cada algarismo de cada página trocado, um por vez ----------
dias = [(dia, f"{dia:%Y/%m}/{dia:%d_%m}-Prova-Final.pdf", leaflet(rr.MASS + p, ato=ato, body=corpo, blessing=bencao), str(p)) for dia, p, ato, corpo, bencao in rr.SPECIAL_DAYS]
dias += [(dia, f"{dia:%Y}/12/05-Povo-Deus-62-{nome}-Prova-Final.pdf", texto, titulo) for titulo, dia, nome, texto in rr.CHRISTMAS_EVES]
sorteio, dia = random.Random(1), date(2027, 1, 3)
while dia < date(2028, 1, 1):
    dias.append((dia, f"{dia:%Y/%m}/{dia:%d_%m}-Prova-Final.pdf", printed_leaflet(dia, sorteio)[0], "sorteado"))
    dia += timedelta(days=7)
for dia, nome, texto, rotulo in dias:
    certas = decisoes(aplicar(dia, texto, UPLOADS + nome))
    for m in re.finditer(r"(?<!\d)\d{3}(?!\d)", texto):
        for trocada in trocas(m.group()):
            lidas = decisoes(aplicar(dia, texto[:m.start()] + trocada + texto[m.end():], UPLOADS + nome))
            for parte, certa in certas.items():
                conta("folheto inteiro, um algarismo trocado", certa, lidas.get(parte), f"{dia} ({rotulo}), {parte}: p. {m.group()} lida como {trocada}")

for tipo in total:
    print(f"{tipo}: {total[tipo]} textos, {certos[tipo]} reconhecidos, {sum(1 for x in errados if x[0] == tipo)} errado(s)")
for (tipo, certo, lido), texto in list(errados.items())[:40]:
    print(f"PROBLEMA: {tipo}: era {certo} e o leitor disse {lido}: {texto!r}")
print(f"FIM leituras cortadas: {len(errados)} problema(s) — {sum(total.values())} textos, {sum(certos.values())} reconhecidos; os outros ficam como sugestão")
