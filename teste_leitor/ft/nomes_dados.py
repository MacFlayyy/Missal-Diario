"""Todos os dias diferentes (nome, grau, santo, fitas) de 2026 a 2036, um exemplo de cada celebração."""
import sys,json
sys.path.insert(0,sys.argv[1]+'/scripts')
from datetime import date,timedelta
from generate_daily import new_entry
vis={}; santos={}
d=date(2026,1,1)
while d<date(2037,1,1):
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
json.dump(out,open(sys.argv[2],'w'),ensure_ascii=False); print(len(vis),len(santos),len(out)); print(sorted((len(x['e']['celebration']),x['e']['celebration']) for x in out)[-6:])
