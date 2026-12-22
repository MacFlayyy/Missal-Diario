"""Passa o leitor do site por folhetos reais e mostra só o que ele decidiu."""
import sys, re, json
from datetime import date
from pathlib import Path
sys.path.insert(0, "scripts")
import update_folheto as U, liturgical_calendar as lc
from ritos_texts import quick_from_tapes, leaflet_complete, leaflet_required_parts
import auto_fix
from test_special_days import problems_of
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
    printed = U.leaflet_mass_pages(text)
    print("    lido: saud/ato=%s cabecalho=%s bencao=%s narrativa=%s numeral=%s acl=%s" % (U.leaflet_initial_choices(text), printed, U.read_blessing(text), U._oe_by_text(text), U._oe_by_numeral(U._plain(U._flat_leaflet_text(text))), U.detect_acclamation(text)))
    print("    2: p.%s | %s" % (T[2]["page"], " || ".join(str(r[0]) + ": " + str(r[1]) for r in T[2]["details"])[:230]))
    for n in (3, 4, 5):
        print("    %d: p.%s %s | %s" % (n, T[n]["page"], T[n]["title"][:80], str(T[n]["details"][0][1])[:60]))
    print("    quick:", e["quick"])
    e["quick"] = quick_from_tapes(e["tapes"])
    try:
        import copy
        probs = problems_of(day.isoformat(), e) + auto_fix.fix_entry(day.isoformat(), copy.deepcopy(e))
    except Exception as x:
        probs = [repr(x)]
    print("    verificações da publicação:", "OK" if not probs else "PROBLEMA " + "; ".join(probs)[:400])
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines() if l.strip()]
    for word in ("inicial", "penitencial"):
        at = next((i for i, l in enumerate(lines) if word in U.norm(l) and len(l) < 40), None)
        if at is not None: print("      [%s] " % word + " ¶ ".join(l[:46] for l in lines[at+1:at+8]))
    if day.isoformat() in ("2026-12-24", "2025-12-24"):       # onde está o Ato Penitencial na Noite de Natal
        for i, l in enumerate(lines):
            if any(w in U.norm(l) for w in ("reconhecamos os", "tende piedade", "ato penitencial", "tende compaixao", "confesso a deus")):
                print("      PERTO %d: %s" % (i, l[:60]))
    shown = 0
    for i, l in enumerate(lines):
        k = U.norm(l)
        if any(w in k for w in WORDS[:9]) or re.search(r"\bp\.? ?\d{3}\b", k):
            nxt = lines[i+1] if i + 1 < len(lines) else ""
            print("      · " + (l + " / " + nxt)[:120]); shown += 1
            if shown >= 14: break
