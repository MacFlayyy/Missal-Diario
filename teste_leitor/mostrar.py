"""Mostra como ficaram os próximos dias depois do ensaio do robô (nada é publicado)."""
import json, sys
sys.path.insert(0, "scripts")
import ritos_texts as rt
s = open("data.js", encoding="utf-8").read(); d = json.loads(s[s.index("{"):s.rindex("}") + 1])
for k in sorted(k for k in d if "2026-12-22" <= k <= "2027-01-12"):
    e = d[k]
    print("###", k, e["celebration"], "|", e["quick"], "| folheto:", rt.has_leaflet(e), e.get("officialVerifiedParts"), "completo" if rt.leaflet_complete(e) else "")
    if rt.has_leaflet(e):
        for t in e["tapes"]:
            print("   ", t["n"], t["page"], t["title"], {x: y for x, y in t.items() if x not in ("n", "page", "title", "details")})
            for r in t["details"]: print("        -", r[0], ":", r[1][:140])
s = open("status.js", encoding="utf-8").read(); print(s[:1500])
