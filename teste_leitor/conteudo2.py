"""Prefácio e Oração Eucarística pelo CONTEÚDO (frases que só existem naquela página do Missal) contra o que o site mostra. Só imprime números."""
import sys,re,unicodedata,zlib,json,base64,io,contextlib
from collections import Counter
from pathlib import Path
sys.path.insert(0,"scripts"); sys.path.insert(0,"teste_leitor")
import update_folheto as N, liturgical_calendar as lc
from ritos_texts import quick_from_tapes
from ruido import when
from conteudo_base import dig,D,nums
G={"523":range(523,536),"536":range(536,545),"545":range(545,554),"554":range(554,564),"564":range(564,578),"602":range(602,607),"608":range(608,614),
   "614":range(614,616),"620":range(620,622),"626":range(626,628),"632":range(632,634),"639":range(639,645),"645":range(645,651),"651":range(651,656)}
uso=Counter()
S={k:set().union(*(D.get(n,set()) for n in r)) for k,r in G.items()}
for s in S.values(): uso.update(s)
S={k:{x for x in s if uso[x]==1} for k,s in S.items()}
# prefácios: frases que só existem numa página de prefácio (fora das Orações com prefácio próprio)
fora=set().union(*(D.get(n,set()) for n in range(523,545)))
ver=tot=0
for f in sorted(Path("textos").glob("*.txt")):
    name=f.name[:-4]
    try: day=when(name)
    except Exception: continue
    text=f.read_text(encoding="utf-8"); L=dig(text); url="https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s"%(name[:4],name[5:7],name[8:])
    e=lc.build_entry(day); e["quick"]=quick_from_tapes(e["tapes"]); e["folhetoDesktopUrl"]=url
    with contextlib.redirect_stdout(io.StringIO()): N.update_entry(e,text,url)
    T={t["n"]:t for t in e["tapes"]}; conf=set(e.get("officialVerifiedParts") or []); tot+=1
    r=sorted(((len(S[k]&L),round(len(S[k]&L)/max(1,len(S[k])),2),k) for k in S),key=lambda x:-x[1])[:2]
    p4=str(T[4]["page"]); g4={"537":"536"}.get(p4,p4); ok4=r[0][2]==g4 if r[0][0]>=8 else None
    # Missa, prefácio e bênção: a parte da página do site que aparece no folheto
    parte=lambda t:[(n,round(len(D[n]&L)/max(1,len(D[n])),2)) for p in nums(T[t]["page"]) for n in (p,p+1) if n in D]
    p2,p3,p5=parte(2),parte(3),parte(5); m=lambda x:max((b for _,b in x),default=None)
    aviso=[]
    if ok4 is False: aviso.append("OE")
    if m(p2) is not None and m(p2)<.3: aviso.append("MISSA")
    if m(p3) is not None and m(p3)<.25: aviso.append("PREF")
    if 5 in conf and m(p5) is not None and m(p5)<.25: aviso.append("BENCAO")
    ver+=bool(aviso)
    print("CONT2",day,name[8:34],"| OE site",p4,"conteúdo",r,"OK" if ok4 else ("sem texto" if ok4 is None else "VER"),"| Missa",T[2]["page"],p2,"| pref",T[3]["page"],p3,"| bênção",T[5]["page"],p5,"| conferidas",sorted(conf),"| AVISO "+",".join(aviso) if aviso else "| certo")
print("FIM_CONTEUDO2",tot,"avisos",ver)
