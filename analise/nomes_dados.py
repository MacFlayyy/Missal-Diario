"""Um exemplo de cada celebração possível (nome, grau, santo) nos próximos dez anos, para nomes.cjs. Uso: nomes_dados.py SAIDA.json"""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from datetime import date,timedelta
from generate_daily import new_entry
vis={}; santos={}
d=date(date.today().year,1,1); fim=date(d.year+11,1,1)
while d<fim:
    e=new_entry(d); ch=(e['celebration'],e['grade'])
    if ch not in vis: vis[ch]=(d.isoformat(),e)
    s=e['saint']
    if len(s)>40 and s not in santos: santos[s]=(d.isoformat(),e)
    d+=timedelta(1)
L=[{'k':k,'e':e} for k,e in vis.values()]+[{'k':k,'e':e} for k,e in santos.values()]
vistos=set(); out=[]
for x in L:
    if x['k'] in vistos: continue
    vistos.add(x['k']); out.append(x)
json.dump(out,open(sys.argv[1],'w',encoding='utf-8'),ensure_ascii=False); print(len(out),'dias diferentes; nome mais comprido:',max((x['e']['celebration'] for x in out),key=len))
