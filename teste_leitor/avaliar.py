"""Passa o leitor do site por folhetos reais e mostra só o que ele decidiu."""
import sys, re, json
from datetime import date
from pathlib import Path
sys.path.insert(0, "scripts")
import update_folheto as U, liturgical_calendar as lc
from ritos_texts import quick_from_tapes, leaflet_complete, leaflet_required_parts
WORDS = ("saudac", "penitencial", "asper", "prefacio", "eucaristica", "bencao", "sobre o povo", "misterio da fe", "misterio de fe", "mr", "p.")
def when(name):
    y, m = int(name[:4]), int(name[5:7])
    d, mm = map(int, re.search(r"(?<!\d)([0-3]?\d)_([01]?\d)(?!\d)", name[8:]).groups())
    return date(y + (1 if m >= 11 and mm <= 2 else 0), mm, d)
for f in sorted(Path("textos").glob("*.txt")):
    name = f.name[:-4]
    try:
        day = when(name)
    except Exception as e:
        print("SEM DATA", name, e); continue
    text = f.read_text(encoding="utf-8")
    url = "https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s" % (name[:4], name[5:7], name[8:])
    e = lc.build_entry(day); e["quick"] = quick_from_tapes(e["tapes"]); e["folhetoDesktopUrl"] = url
    kind = U.leaflet_kind(url, day)
    try:
        U.update_entry(e, text, url)
    except Exception as x:
        print("### ERRO", day, name[8:], repr(x)); continue
    T = {t["n"]: t for t in e["tapes"]}
    ok = leaflet_complete(e)
    print("### %s %s | %s | tipo=%s | completo=%s partes=%s" % (day, name[8:][:70], e["celebration"][:34], kind, ok, e["officialVerifiedParts"]))
    print("    ritos:", " + ".join(str(r[0]) for r in T[1]["details"])[:170])
    print("    lido: saud/ato=%s pagina=%s bencao=%s" % (U.leaflet_initial_choices(text), U.detect_missal_page(text), U.read_blessing(text)))
    for n in (3, 4, 5):
        print("    %d: p.%s %s | %s" % (n, T[n]["page"], T[n]["title"][:80], str(T[n]["details"][0][1])[:60]))
    print("    quick:", e["quick"])
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    shown = 0
    for i, l in enumerate(lines):
        k = U.norm(l)
        if any(w in k for w in WORDS[:9]) or re.search(r"\bp\.? ?\d{3}\b", k):
            nxt = lines[i+1] if i + 1 < len(lines) else ""
            print("      · " + (l + " / " + nxt)[:120]); shown += 1
            if shown >= 16: break
