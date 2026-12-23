"""Por que o leitor marcou como conferida uma parte errada? Só títulos curtos e números."""
import collections, os, random, re, sys
from pathlib import Path
sys.path.insert(0, "analise"); sys.path.insert(0, "scripts"); sys.path.insert(0, "teste_leitor")
import folhetos_reais as fr, update_folheto as uf
from ruido import when
N = int(os.environ.get("N", "1100")); visto = collections.Counter(); versoes = 0; perdidas = collections.Counter()
def pista(k, t):
    flat = uf._flat_leaflet_text(t); plain = uf._plain(flat); c = uf.leaflet_compact(re.sub(r"-\s*\n\s*", "", t))
    if k == "aclamação": return " ⁞ ".join(c[max(0, m.start() - 12):m.end() + 34] for m in list(re.finditer("misteriodafe", c))[:3])
    if k == "bênção":
        ls = [uf.norm(l)[:90] for l in t.splitlines() if re.search(r"b[eê]n[cç][aã]o (solene|final)|sobre o povo", uf.norm(l))]; b = uf.read_blessing(t); return f"{ls[:2]} lido {b}"
    if k == "oração": m = re.search(uf._OE_TITLE + r".{0,60}", plain); return f"{m and m.group(0)[:95]!r} numeral {uf._oe_by_numeral(plain)} frase {uf._oe_by_text(uf.leaflet_compact(flat))}"
    if k == "prefácio": return f"escrito {str(uf._written_preface(flat, plain))[:120]}"
    ini = uf.leaflet_initial_choices(t); return f"{ini}"
for f in sorted(Path("textos").glob("*.txt")):
    nome = f.name[:-4]
    try: dia = when(nome)
    except Exception: continue
    texto = f.read_text(encoding="utf-8"); url = "https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s" % (nome[:4], nome[5:7], nome[8:]); r = random.Random(nome + os.environ.get("SEM", ""))
    base = fr.decisoes(fr.aplicar(dia, texto, url))
    for i in range(N):
        faz = fr.RUINS[i % len(fr.RUINS)]; ruim = faz(texto, r); versoes += 1
        try: lido = fr.decisoes(fr.aplicar(dia, ruim, url))
        except Exception as x: print("QUEBROU", dia, faz.__name__, repr(x)[:120]); continue
        for k in lido:
            if k in base and lido[k] != base[k]:
                ch = f"{k}: {base[k][:45]} → {lido[k][:45]}"; visto[ch] += 1
                if visto[ch] <= 3: print(f"ERRADO {dia} {nome[8:40]} {faz.__name__} {ch}\n     antes: {pista(k, texto)}\n     depois: {pista(k, ruim)}", flush=True)
            elif k not in base:
                ch = f"{k} que não havia: {lido[k][:45]}"; visto[ch] += 1
                if visto[ch] <= 2: print(f"A MAIS {dia} {nome[8:40]} {faz.__name__} {ch}\n     antes: {pista(k, texto)}\n     depois: {pista(k, ruim)}", flush=True)
        for k in base:
            perdidas[k] += k not in lido
print("RESUMO versões", versoes, "perdidas", dict(perdidas)); [print("  ", n, k) for k, n in visto.most_common()]
