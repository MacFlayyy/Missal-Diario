"""Saudação, Ato Penitencial e aclamação pelo CONTEÚDO do folheto, sem usar o leitor do site: qual texto está impresso? Só imprime a decisão."""
import sys,re,unicodedata,io,contextlib
from pathlib import Path
sys.path.insert(0,"scripts"); sys.path.insert(0,"teste_leitor")
import update_folheto as N, liturgical_calendar as lc
from ritos_texts import quick_from_tapes,SAUDACOES,ATO_PENITENCIAL
from ruido import when
def pal(t):
    t=re.sub(r'(?<=[^\W\d_])[-\xad]\s*\n\s*','',t); t=''.join(c for c in unicodedata.normalize('NFD',t) if unicodedata.category(c)!='Mn').lower(); return re.findall(r'[a-z]+',t)
def g3(t): w=pal(t); return {tuple(w[i:i+3]) for i in range(len(w)-2)}
RESP={"Anunciamos":"Anunciamos, Senhor, a vossa morte e proclamamos a vossa ressurreição. Vinde, Senhor Jesus!","Todas as vezes":"Todas as vezes que comemos deste pão e bebemos deste cálice, anunciamos, Senhor, a vossa morte, enquanto esperamos a vossa vinda!","Salvador":"Salvador do mundo, salvai-nos, vós que nos libertastes pela cruz e ressurreição."}
uni=lambda d:{k:g3(v)-set().union(*(g3(o) for j,o in d.items() if j!=k)) for k,v in d.items()}
S,A,R=uni(SAUDACOES),uni(ATO_PENITENCIAL),uni(RESP)
def melhor(d,L): r=sorted(((len(s&L)/max(1,len(s)),k) for k,s in d.items()),reverse=True); return [(k,round(v,2)) for v,k in r[:2]]
tot=ver=0
for f in sorted(Path("textos").glob("*.txt")):
    name=f.name[:-4]
    try: day=when(name)
    except Exception: continue
    text=f.read_text(encoding="utf-8"); L=g3(text); url="https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s"%(name[:4],name[5:7],name[8:])
    e=lc.build_entry(day); e["quick"]=quick_from_tapes(e["tapes"]); e["folhetoDesktopUrl"]=url
    with contextlib.redirect_stdout(io.StringIO()): N.update_entry(e,text,url)
    T={t["n"]:t for t in e["tapes"]}; conf=set(e.get("officialVerifiedParts") or []); tot+=1
    d1=[str(x[0]) for x in T[1].get("details") or []]; saud=next((re.search(r'Saudação ([A-H])',x).group(1) for x in d1 if re.search(r'Saudação ([A-H])',x)),'-'); ato=next((x for x in d1 if x.startswith('Ato Penitencial')),'-')
    resp=next((str(x[1]) for x in T[4].get("details") or [] if str(x[0]).startswith("Resposta")),'-'); rk=next((k for k in RESP if resp.startswith(k)),'-')
    ms,ma,mr=melhor(S,L),melhor(A,L),melhor(R,L); av=[]
    if 1 in conf and ms[0][1]>=.5 and ms[0][0]!=saud: av.append("SAUDACAO")
    if 1 in conf and ma[0][1]>=.5 and ma[0][0].replace('fórmula, ','fórmula ').split(',')[0][:16] not in ato.replace('fórmula, ','fórmula ').replace('(introdução, ',''): av.append("ATO")
    if 4 in conf and mr[0][1]>=.4 and mr[0][0]!=rk: av.append("ACLAMACAO")
    ver+=bool(av)
    print("CONT3",day,name[8:34],"| saudação site",saud,"impressa",ms,"| ato site",ato[18:75],"impresso",ma,"| resposta site",rk,"impressa",mr,"| conferidas",sorted(conf),"| "+("AVISO "+",".join(av) if av else "certo"))
print("FIM_CONTEUDO3",tot,"avisos",ver)
