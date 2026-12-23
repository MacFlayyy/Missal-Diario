"""Lê folhetos reais já publicados pela Arquidiocese para testar o leitor do site.
Só o texto cifrado sai daqui; nada é impresso no log além do nome e do tamanho."""
import sys, re, io, contextlib, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "scripts")
import requests
import update_folheto as U
out = Path("textos"); out.mkdir(exist_ok=True)
rows = []
for page in range(1, 6):
    r = requests.get(U.BASE + "/wp-json/wp/v2/media", params={"search": "Povo", "per_page": 100, "page": page}, headers=U.UA, timeout=30)
    if not r.ok: break
    recs = r.json()
    for x in recs:
        u = str(x.get("source_url") or "")
        if u.lower().endswith(".pdf"): rows.append((u, x.get("date")))
    if len(recs) < 100: break
rows = sorted(set(rows))
(out / "lista.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
pick = [u for u, d in rows if d >= "2025-11-15" and "povo" in U.norm(u)]
mobile = [u for u in pick if U.leaflet_variant(u) == "mobile"]
desk = [u for u in pick if U.leaflet_variant(u) != "mobile"]
import os
todo = (desk + mobile[::4])[int(os.environ['PARTE'])::8]
print("folhetos:", len(rows), "ler:", len(todo), "desktop", len(desk))
def one(u):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            t = U.pdf_text(u, allow_ocr=True)
    except Exception as e:
        return u, "ERRO " + repr(e)
    (out / (re.sub(r"[^A-Za-z0-9._-]", "_", "_".join(u.split("/")[-3:])) + ".txt")).write_text(t, encoding="utf-8")
    return u, len(t)
import threading
with ThreadPoolExecutor(1) as ex:
    pass
# stdout é redirecionado por processo: roda em processos separados
from concurrent.futures import ProcessPoolExecutor
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        for u, n in ex.map(one, todo):
            print(u.rsplit("/", 1)[-1], n, flush=True)
