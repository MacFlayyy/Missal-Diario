"""Estraga de propósito o texto de cada folheto (como faria uma leitura ruim) e confere se
alguma parte ERRADA sai marcada como "conferida no folheto". Mostra só decisões e números."""
import sys,re,random,copy,io,contextlib,os,json,time
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,"scripts")
import update_folheto as U, liturgical_calendar as lc
from ritos_texts import quick_from_tapes
from datetime import date
N=int(os.environ.get("N","200"))
FORMA={'0':'O','1':'l','5':'S','8':'B','6':'G','3':'8','4':'A','7':'1','9':'g','2':'Z'}; DIG={'3':'8','8':'3','5':'6','6':'5','1':'7','7':'1','0':'8','9':'4','4':'9','2':'7'}
def digitos(t,r,p=.06):          # um algarismo lido como outro
    return re.sub(r'\d',lambda m:DIG[m.group(0)] if r.random()<p else m.group(0),t)
def digito_pagina(t,r):          # um só algarismo errado, em um dos números de página
    ps=list(re.finditer(r'(?i)p\.?\s*(\d{3})',t))
    if not ps: return t
    m=r.choice(ps); i=m.start(1)+r.randrange(3); return t[:i]+str((int(t[i])+r.randrange(1,10))%10)+t[i+1:]
def formas(t,r,p=.08): return re.sub(r'\d',lambda m:FORMA[m.group(0)] if r.random()<p else m.group(0),t)
def letras(t,r,p=.03): return ''.join(r.choice('abcdefghijlmnopqrstuvxz') if c.isalpha() and r.random()<p else c for c in t)
def sem_linhas(t,r,p=.12): return '\n'.join(l for l in t.split('\n') if r.random()>p)
def sem_espacos(t,r,p=.1): return re.sub(' ',lambda m:'' if r.random()<p else ' ',t)
def colunas(t,r):                # duas colunas misturadas linha a linha
    L=t.split('\n'); a=r.randrange(max(1,len(L)-60)); b=min(len(L),a+60); m=(a+b)//2; x,y=L[a:m],L[m:b]; mix=[z for par in zip(x,y) for z in par]+x[len(y):]+y[len(x):]; return '\n'.join(L[:a]+mix+L[b:])
def troca_blocos(t,r):           # páginas fora de ordem
    L=t.split('\n'); k=r.randrange(1,max(2,len(L)-1)); return '\n'.join(L[k:]+L[:k])
def metade(t,r): k=int(len(t)*r.uniform(.25,.95)); return t[:k]
def sem_comeco(t,r): return t[int(len(t)*r.uniform(.05,.6)):]
def tudo(t,r): return letras(sem_linhas(digitos(t,r,.02),r,.05),r,.01)
RUIDOS=[digitos,digito_pagina,formas,letras,sem_linhas,sem_espacos,colunas,troca_blocos,metade,sem_comeco,tudo]
def when(name):
    y,m=int(name[:4]),int(name[5:7]); d,mm=map(int,re.search(r"(?<!\d)([0-3]?\d)_([01]?\d)(?!\d)",name[8:]).groups()); return date(y+(1 if m>=11 and mm<=2 else 0),mm,d)
BASE={}
def aplica(day,text,url):
    if day not in BASE: e=lc.build_entry(day); e["quick"]=quick_from_tapes(e["tapes"]); BASE[day]=e
    e=copy.deepcopy(BASE[day]); e["folhetoDesktopUrl"]=url
    with contextlib.redirect_stdout(io.StringIO()): U.update_entry(e,text,url)
    T={t["n"]:t for t in e["tapes"]}; out={}
    if T[1].get("verifiedByFolheto"): out["saudação"]=str(T[1]["details"][0][0]); out["ato"]=str(T[1]["details"][1][0])
    if T[2].get("verifiedByFolheto"): out["missa"]="ok"
    if T[2].get("folhetoPageMismatch"): out["aviso de página"]=T[2]["folhetoPageMismatch"]
    if T[3].get("verifiedByFolheto"): out["prefácio"]=str(T[3]["page"])
    if T[4].get("verifiedByFolheto"):
        out["oração"]=str(T[4]["page"]).replace('537','536'); a=next((str(x[1]) for x in T[4]["details"] if x[0]=="Aclamação"),"")
        if a and "sugestão" not in a: out["aclamação"]=a
    if T[5].get("verifiedByFolheto"): out["bênção"]=str(T[5]["page"])
    return out
if __name__=="__main__":
    fs=sorted(Path("textos").glob("*.txt")); tot=Counter(); errado=defaultdict(Counter); ex=defaultdict(list); perdeu=Counter(); base=Counter(); quebra=Counter(); ini=time.time()
    for f in fs:
        name=f.name[:-4]
        try: day=when(name)
        except Exception: continue
        text=f.read_text(encoding="utf-8"); url="https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s"%(name[:4],name[5:7],name[8:])
        try: certo=aplica(day,text,url)
        except Exception as x: print("ERRO no original",name[8:60],repr(x)[:120]); continue
        r=random.Random(name)
        for i in range(N):
            fn=RUIDOS[i%len(RUIDOS)]; ruim=fn(text,r)
            try: got=aplica(day,ruim,url)
            except Exception as x: quebra[fn.__name__+' '+repr(x)[:90]]+=1; continue
            tot[fn.__name__]+=1
            for k in ("saudação","ato","prefácio","oração","aclamação","bênção"):
                base[k]+=1
                if k in got and k in certo and got[k]!=certo[k]:
                    errado[k][fn.__name__]+=1
                    if len(ex[k])<14: ex[k].append((day.isoformat(),fn.__name__,certo[k][:60],got[k][:60]))
                elif k in got and k not in certo:
                    errado[k+' (não havia)'][fn.__name__]+=1
                    if len(ex[k+' (não havia)'])<8: ex[k+' (não havia)'].append((day.isoformat(),fn.__name__,got[k][:60]))
                elif k in certo and k not in got: perdeu[k]+=1
            if "aviso de página" in got and "aviso de página" not in certo:
                errado["aviso de página à toa"][fn.__name__]+=1
                if len(ex["aviso"])<8: ex["aviso"].append((day.isoformat(),fn.__name__,got["aviso de página"]))
    print("folhetos",len(fs),"variantes",sum(tot.values()),"em",int(time.time()-ini),"s | quebrou",dict(quebra))
    for k,c in errado.items(): print("ERRADO E CONFERIDO" if "aviso" not in k else "AVISO",k,sum(c.values()),dict(c))
    print("virou sugestão",dict(perdeu))
    for k,v in ex.items():
        for x in v: print("   ex",k,x)
