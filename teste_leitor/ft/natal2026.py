"""Aplica em data.js (numa cópia) os folhetos de 24, 25 e 27/12/2026 e 1º/1/2027 com as mesmas indicações lidas dos folhetos reais."""
import os,sys,json
sys.path.insert(0,os.path.join(os.getcwd(),'scripts'))
import update_folheto as uf
from ritos_texts import quick_from_tapes
data=uf.load_data()
UP='https://arqbrasilia.com.br/wp-content/uploads/2026/12/'
def f(h,s,a,corpo,ben,ac):
    return "\n".join([f"Formulário de Missa — Missal Romano, p.{h}","SAUDAÇÃO INICIAL",uf.LEAFLET_OPENINGS[s],"ATO PENITENCIAL",uf.LEAFLET_ATO_OPENINGS[a],
      {'P':'Confessemos os nossos pecados','S':'Tende compaixão de nós, Senhor','T':'tende piedade de nós'}[a[0]],"HINO DO GLÓRIA",corpo,ac,ben])
F={
"2026-12-24":("05-Povo-Deus-62-24_12_NATAL-Noite-Prova-Final.pdf",f("128-129","A","Terceira fórmula, 1ª opção","ORAÇÃO EUCARÍSTICA I - MR, p.523 - Prefácio do Natal do Senhor I - O Cristo luz - MR., p.455","BÊNÇÃO SOLENE - MR, p.129","Mistério da fé!")),
"2026-12-25":("06-Povo-Deus-62-25_12_NATAL-Dia-Prova-Final-1.pdf",f("132-133","G","Segunda fórmula, 2ª opção","ORAÇÃO EUCARÍSTICA I - MR, p.523 - Prefácio do Natal do Senhor III - Intercâmbio no mistério da Encarnação do Verbo - MR., p.457","BÊNÇÃO SOLENE - MR, p.133","Mistério da fé e do amor!")),
"2026-12-27":("07-Povo-Deus-62-27_12_SAGRADA-FAMILIA-Prova-Final.pdf",f("134","D","Terceira fórmula, 1ª opção","ORAÇÃO EUCARÍSTICA III - MR, p.545 - Prefácio do Natal II - A restauração universal na Encarnação - MR., p.456","BÊNÇÃO SOLENE - MR, p.579","Mistério da fé para a salvação do mundo!")),
"2027-01-01":("08-Povo-Deus-62-01_01_MARIA-MAE-DE-DEUS-Prova-Final.pdf",f("138-139","F","Primeira fórmula, 2ª opção","ORAÇÃO EUCARÍSTICA I - MR, p.523 - Prefácio da Virgem Maria I - MR, p.493","BÊNÇÃO FINAL - MR, p.139","Mistério da fé e do amor!")),
}
for k,(n,t) in F.items():
    e=data[k]; e['folhetoDesktopUrl']=UP+n; e['folhetoMobileUrl']=UP+n; uf.update_entry(e,t,UP+n); e['quick']=quick_from_tapes(e['tapes']); print(k,e['quick'],e['officialVerifiedParts'])
uf.save_data(data)
