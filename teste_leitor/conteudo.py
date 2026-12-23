"""Confere pelo CONTEÚDO: em que páginas do Missal estão os textos que o folheto imprime? (Só imprime números e cores.)"""
import sys,re,unicodedata,zlib,json,base64,io,contextlib
from pathlib import Path
sys.path.insert(0,"scripts"); sys.path.insert(0,"teste_leitor")
import update_folheto as N, liturgical_calendar as lc
from ritos_texts import quick_from_tapes
from ruido import when
def palavras(t):
    t=re.sub(r'(?<=[^\W\d_])[-\xad]\s*\n\s*','',t); t=''.join(c for c in unicodedata.normalize('NFD',t) if unicodedata.category(c)!='Mn').lower()
    return re.findall(r'[a-z]+',t)
def dig(t):
    w=palavras(t); return {zlib.crc32(' '.join(w[i:i+4]).encode())&0xFFFFFF for i in range(len(w)-3) if len(''.join(w[i:i+4]))>=12}
D={}
for n,b in json.load(open("teste_leitor/digitais.json")).items():
    r=base64.b85decode(b); D[int(n)]={int.from_bytes(r[i:i+3],'big') for i in range(0,len(r),3)}
nums=lambda s:[int(x) for x in re.findall(r'\d{3,4}',str(s))]
sem=lambda s:''.join(c for c in unicodedata.normalize('NFD',s) if unicodedata.category(c)!='Mn').lower()
def melhor(L,faixa,k=3,mini=10):
    r=sorted(((len(D[n]&L),round(len(D[n]&L)/max(1,len(D[n])),2),n) for n in faixa if n in D),reverse=True)
    return [(n,c,f) for c,f,n in r[:k] if c>=mini]
missas=[n for n in D if n<430 or 655<=n<=890]; prefs=list(range(451,523)); proprios=sorted({int(p) for p in lc.PROPER_PREFACE_NAMES if str(p).isdigit()})
tot=0
for f in sorted(Path("textos").glob("*.txt")):
    name=f.name[:-4]
    try: day=when(name)
    except Exception: continue
    text=f.read_text(encoding="utf-8"); L=dig(text); url="https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s"%(name[:4],name[5:7],name[8:])
    e=lc.build_entry(day); e["quick"]=quick_from_tapes(e["tapes"]); e["folhetoDesktopUrl"]=url
    with contextlib.redirect_stdout(io.StringIO()): N.update_entry(e,text,url)
    T={t["n"]:t for t in e["tapes"]}; conf=set(e.get("officialVerifiedParts") or []); tot+=1
    m=re.search(r'cor\s*lit[a-z]{0,6}\w*\s*[:;.\-–—]*\s*([a-z]+(?:\s*(?:/|ou|e)\s*[a-z]+)?)',sem(text)); cor=m.group(1) if m else '?'
    M=melhor(L,missas); Pf=melhor(L,prefs+proprios,2,8); B=melhor(L,list(range(578,594)),2,6); R=melhor(L,list(range(431,438)),2,8)
    p2=nums(T[2]["page"]); perto=any(abs(x[0]-p)<=1 or x[0]==p+2 for x in M[:2] for p in p2)
    p3=nums(T[3]["page"]); okp=any(x[0] in (p,p+1) for x in Pf[:1] for p in p3)
    p5=nums(T[5]["page"]); okb=any(x[0] in (p,p+1) for x in B[:1] for p in p5)
    print("CONT",day,name[8:34],"| cor folheto:",cor,"| site:",e["color"],"| Missa site",T[2]["page"],"conteúdo",M,"OK" if perto else "VER","| pref site",T[3]["page"],"conteúdo",Pf,("OK" if okp else "VER") if Pf else "sem texto","| bênção site",T[5]["page"],"conteúdo",B,("OK" if okb else "VER") if B else "sem texto","| conferidas",sorted(conf))
print("FIM_CONTEUDO",tot)
