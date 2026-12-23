"""Os folhetos reais lidos com os pacotes novos dão o mesmo que com os antigos? Mostra só contagens e decisões."""
import contextlib, difflib, io, json, sys
from pathlib import Path
sys.path.insert(0, "scripts"); sys.path.insert(0, "teste_leitor")
import liturgical_calendar as lc, update_folheto as U
from ritos_texts import leaflet_complete, quick_from_tapes
from ruido import when

def aplica(day, text, url):
    e = lc.build_entry(day); e["quick"] = quick_from_tapes(e["tapes"]); e["folhetoDesktopUrl"] = url
    with contextlib.redirect_stdout(io.StringIO()): U.update_entry(e, text, url)
    return e

n = iguais = mesma = 0
antes = {f.name: f for f in Path("textos_antes").glob("*.txt")}; agora = {f.name: f for f in Path("textos").glob("*.txt")}
print("antes", len(antes), "agora", len(agora), "faltam", sorted(set(antes) - set(agora))[:5], "a mais", sorted(set(agora) - set(antes))[:5])
for nome in sorted(set(antes) & set(agora)):
    a, b = antes[nome].read_text(encoding="utf-8"), agora[nome].read_text(encoding="utf-8"); n += 1
    if a == b: iguais += 1; continue
    try: day = when(nome[:-4])
    except Exception: print("sem data:", nome[:60]); continue
    m = nome[:-4]; url = "https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s" % (m[:4], m[5:7], m[8:])
    x, y = aplica(day, a, url), aplica(day, b, url)
    dif = [(t["n"], k, t.get(k), u.get(k)) for t, u in zip(x["tapes"], y["tapes"]) for k in sorted(set(t) | set(u)) if t.get(k) != u.get(k)]
    r = difflib.SequenceMatcher(None, " ".join(a.split()), " ".join(b.split()), autojunk=False).quick_ratio()
    if not dif: mesma += 1; print("texto diferente, decisões iguais:", day, nome[8:50], len(a), "→", len(b), "letras; semelhança", round(r, 4)); continue
    print("MUDOU", day, nome[8:60], x["officialVerifiedParts"], "→", y["officialVerifiedParts"], "semelhança", round(r, 4))
    for t in dif: print("    fita", t[0], t[1], ":", json.dumps(t[2], ensure_ascii=False)[:150], "→", json.dumps(t[3], ensure_ascii=False)[:150])
print("RESUMO", n, "folhetos; texto igual letra por letra:", iguais, "; texto diferente mas mesmas decisões:", mesma, "; decisões diferentes:", n - iguais - mesma)
