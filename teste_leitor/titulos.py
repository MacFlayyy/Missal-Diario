"""Só os títulos (até 90 letras) das indicações impressas: prefácio, Oração, bênção e aclamação."""
import sys,re
from pathlib import Path
sys.path.insert(0,"scripts"); sys.path.insert(0,"teste_leitor")
import update_folheto as U
from ruido import when
for f in sorted(Path("textos").glob("*.txt")):
    n=f.name[:-4]
    try: d=when(n)
    except Exception: continue
    t=f.read_text(encoding="utf-8"); flat=U._flat_leaflet_text(t); plain=U._plain(flat)
    m=re.search(r"ora[cç]?[a-z]{0,2}o\s+eu[cg]ar[a-z]{1,4}stica",plain); a=m.start() if m else 0
    print("#",d,n[8:60]); print("  OE:",flat[a:a+190] if m else "—")
    i=plain.find("misterio da fe"); print("  ACL:",flat[i-12:i+80] if i>=0 else "—")
    L=[re.sub(r"\s+"," ",x).strip() for x in t.split("\n") if x.strip()]
    for k,x in enumerate(L):
        y=U.norm(x)
        if ("bencao" in y and ("solene" in y or "final" in y)) or "oracao sobre o povo" in y: print("  BEN:",(x+" / "+(L[k+1] if k+1<len(L) else ""))[:120])
