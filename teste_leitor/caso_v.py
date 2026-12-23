"""Por que a Oração V saiu como IV numa leitura muito ruim? Mostra só pistas, votos e o título (nunca o texto do folheto)."""
import contextlib,io,random,re,sys
from collections import Counter
from pathlib import Path
R=Path(__file__).resolve().parents[1]; sys.path[:0]=[str(R/'analise'),str(R/'scripts')]
sys.argv=['x','1/1','220','220']
import folhetos_reais as fr, update_folheto as uf
fr.VERSOES,fr.DIAS=220,220
def pistas(t):
    flat=uf._flat_leaflet_text(t); plain=uf._plain(flat); comp=uf.leaflet_compact(flat)
    tit=[re.sub(r'\s+',' ',m.group(0))[:75] for m in re.finditer(uf._OE_TITLE+r'.{0,45}',plain)][:3]
    impressa=[m.group(1) for m in re.finditer(uf._OE_TITLE+r'.{0,120}?\bp(?:ag)?\.?\s*(\d{3})\b',plain)][:3]
    frases={p[0]:[x for x in fs if x in comp] for p,fs in uf.OE_PHRASES if any(x in comp for x in fs)}
    return dict(titulos=tit,impressa=impressa,numero=uf._oe_by_numeral(plain),frases=frases,decisao=(uf._read_oe(plain,comp) or (None,None))[1])
cruz=Counter()
for url,dia in fr.lista():
    nome=url.rsplit('/',1)[-1][:70]
    try:
        with contextlib.redirect_stdout(io.StringIO()): texto=uf.pdf_text(url,allow_ocr=True)
    except Exception as e: print('não leu',dia,nome[:40]); continue
    p=pistas(texto)
    for pag,fs in p['frases'].items():
        for f in fs: cruz[(f,'na própria' if pag==str(p['decisao']).replace('537','536') else f"num folheto da p. {p['decisao']}")]+=1
    certo=fr.decisoes(fr.aplicar(dia,texto,url))
    if certo.get('oração')!='564': continue
    print('==',dia,nome[:60],p,flush=True)
    r=random.Random(nome)
    for i in range(220):
        faz=fr.RUINS[i%len(fr.RUINS)]; t=faz(texto,r)
        lido=fr.decisoes(fr.aplicar(dia,t,url))
        if lido.get('oração','564')!='564': print('   ERRADA',i,faz.__name__,lido.get('oração'),pistas(t),flush=True)
for (f,onde),n in sorted(cruz.items()): print('frase',f,'|',onde,'|',n)
print('FIM')
