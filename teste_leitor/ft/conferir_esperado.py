"""Compara o que foi para o site com o que cada folheto inventado dizia."""
import json,sys
s=open('data.js',encoding='utf8').read(); d=json.loads(s[s.index('{'):s.rindex('}')+1]); esp=json.load(open('esperado.json'))
bad=[]
for k,e in esp.items():
    x=d[k]; t={a['n']:a for a in x['tapes']}
    got={'pag':t[2]['page']}
    if 'saud' in e: got['saud']=t[1]['details'][0][0]; got['ato']=t[1]['details'][1][0]
    if 'oe' in e: got['oe']=t[4]['page']; got['pref']=t[3]['page']; got['acl']=t[4]['details'][0][1]
    if 'ben' in e: got['ben']=t[5]['page']
    dif={c:(e[c],got.get(c)) for c in e if e[c]!=got.get(c)}
    if dif: bad.append((k,x['celebration'],dif))
    if not x.get('officialLeafletApplied'): bad.append((k,'folheto não aplicado',x.get('officialVerifiedParts')))
for b in bad: print(b)
sys.exit(1 if bad else 0)
