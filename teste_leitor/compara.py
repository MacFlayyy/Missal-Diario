"""Leitor novo × leitor de antes, nos folhetos reais: mostra só as decisões que mudaram."""
import sys,copy,io,contextlib,json,shutil
from pathlib import Path
sys.path.insert(0,"scripts"); sys.path.insert(0,"teste_leitor"); shutil.copy("teste_leitor/uf_antes.py","scripts/uf_antes.py")
import update_folheto as N, uf_antes as A, liturgical_calendar as lc
from ritos_texts import quick_from_tapes, leaflet_complete
from test_special_days import problems_of
from ruido import when
def aplica(U,day,text,url):
    e=lc.build_entry(day); e["quick"]=quick_from_tapes(e["tapes"]); e["folhetoDesktopUrl"]=url
    with contextlib.redirect_stdout(io.StringIO()): U.update_entry(e,text,url)
    return e
n=ig=comp=0
for f in sorted(Path("textos").glob("*.txt")):
    name=f.name[:-4]
    try: day=when(name)
    except Exception: continue
    text=f.read_text(encoding="utf-8"); url="https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s"%(name[:4],name[5:7],name[8:])
    a,b=aplica(A,day,text,url),aplica(N,day,text,url); n+=1; comp+=leaflet_complete(b)
    b["quick"]=quick_from_tapes(b["tapes"]); p=problems_of(day.isoformat(),b)
    if p: print("PROBLEMA",day,name[8:50],p[:3])
    dif=[(x["n"],k,x.get(k),y.get(k)) for x,y in zip(a["tapes"],b["tapes"]) for k in sorted(set(x)|set(y)) if x.get(k)!=y.get(k)]
    if not dif and a["officialVerifiedParts"]==b["officialVerifiedParts"]: ig+=1; continue
    print("MUDOU",day,name[8:60],a["officialVerifiedParts"],"→",b["officialVerifiedParts"])
    for x in dif: print("    fita",x[0],x[1],":",json.dumps(x[2],ensure_ascii=False)[:170],"→",json.dumps(x[3],ensure_ascii=False)[:170])
print("RESUMO folhetos",n,"iguais",ig,"completos",comp)
