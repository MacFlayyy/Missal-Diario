"""Roda update_folheto.main() com folhetos inventados para TODO domingo e dia especial, a partir de FOLHETOS_DESDE.
O conteúdo de cada folheto é sorteado (sempre igual para a mesma data) e, no fim, robo_no_futuro.py compara o que foi
para o site com o que o 'folheto' dizia. Roda dentro de uma cópia do repositório, nunca no site."""
import json,os,random,sys
from datetime import date,timedelta,datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,os.path.join(os.getcwd(),'scripts'))
import update_folheto as uf, liturgical_calendar as lc, ritos_texts as rt
UP=uf.BASE+"/wp-content/uploads/"
hoje=datetime.now(ZoneInfo("America/Sao_Paulo")).date()
PREF=[(t,i['page'],i.get('subtitle','')) for t,i in uf._verified_prefaces().items()]
ACL=["Mistério da fé!","Mistério da fé e do amor!","Mistério da fé para a salvação do mundo!"]
ABC=[k for k in uf.LEAFLET_OPENINGS if k!='H']            # H = "O Senhor esteja convosco": aparece em qualquer parte
FRASE={'523':'Na véspera de sua paixão, ele tomou o pão','536':'Estando para ser entregue e abraçando livremente a paixão','545':'Na noite em que ia ser entregue, Jesus tomou o pão','554':'chegou a hora em que por vós','564':'ceando com seus Apóstolos','602':'Jesus quis celebrar a Páscoa com seus discípulos','608':'Antes de dar a vida para nos libertar','639':'na noite antes de sua morte na cruz','645':'na noite antes de sua morte na cruz','651':'Na noite antes de morrer por nós'}; FRASE.update({x:'na noite da última Ceia' for x in ('614','620','626','632')})
CORPO={'Primeira':'Confessemos os nossos pecados: Confesso a Deus todo-poderoso','Segunda':'Tende compaixão de nós, Senhor.\nPorque somos pecadores.','Terceira':'Senhor, que viestes salvar, tende piedade de nós.'}
def especial(d):
    e=lc.build_entry(d)
    return d.weekday()==6 or (d.month,d.day) in((12,24),(12,25),(1,1),(12,8),(10,12),(11,2)) or e['grade'] in('Solenidade','Quarta-feira de Cinzas','Tríduo Pascal')
def folheto(d,versao=1):
    """(nome do arquivo, texto, esperado)"""
    r=random.Random(f"{d}-{versao}"); e=lc.build_entry(d); t={x['n']:x for x in e['tapes']}
    dec24=(d.month,d.day)==(12,24); noite=dec24 and d.weekday()!=6
    esp={}
    linhas=[]
    pag=[int(x) for x in t[2]['page'].replace(' ','').split('/')]
    if noite: pg=128
    elif (d.month,d.day)==(12,25): pg=132
    else: pg=pag[0]
    mostra_pag=r.random()<.85
    if mostra_pag: linhas.append(f"Ano Litúrgico — Cor litúrgica: branco — Formulário de Missa — Missal Romano, p.{pg}-{pg+1}")
    linhas+=["RITOS INICIAIS","SAUDAÇÃO INICIAL","P.: Em nome do Pai e do Filho e do Espírito Santo.","T.: Amém."]
    if 1 not in {n for n,x in t.items() if rt.absent_part(x)}:
        s=r.choice(ABC); linhas.append("P.: "+uf.LEAFLET_OPENINGS[s]); esp['saud']='Saudação '+s
        cinzas=e['grade']=='Quarta-feira de Cinzas'
        linhas.append("ATO PENITENCIAL")
        if cinzas: linhas.append("Omite-se o Ato Penitencial."); esp['ato']=lc.ATO_OMITIDO_CINZAS
        else:
            a=r.choice(list(uf.LEAFLET_ATO_OPENINGS)); linhas+=["P.: "+uf.LEAFLET_ATO_OPENINGS[a],CORPO[a.split()[0]]]; esp['ato']="Ato Penitencial — "+a
    linhas+=["HINO DO GLÓRIA","COLETA","LITURGIA DA PALAVRA"]
    if not rt.absent_part(t[4]):
        oe=r.choice([p for p in uf.OE_BY_PAGE if p!='537']); _n=uf.OE_BY_PAGE[oe].split(' — '); nome=_n[0].upper()+(' - '+_n[1] if len(_n)>1 else '')
        esp['oe']=oe
        l=f"{nome} - MR., p.{oe}"
        if oe not in uf.OE_OWN_PREFACE:
            if str(t[3]['title']).startswith('Prefácio próprio'): p=(t[3]['title'],t[3]['page'],None)
            elif noite: p=[x for x in PREF if x[1]=='455'][0]
            else: p=r.choice(PREF)
            sub=p[0].split('—',1)[1].strip() if p[2] is None else p[2]
            tit='Prefácio próprio' if p[2] is None else p[0]
            if p[2] is None: l+=f"\nPrefácio próprio: {sub} - MR., p.{p[1]}"
            else: l+=f" — {tit} - {sub} - MR., p.{p[1]}"
            esp['pref']=str(p[1])
        else: esp['pref']=oe
        linhas.append(l); linhas.append(FRASE[oe])
        if oe=='564': linhas+=["Tudo isto é mistério da fé!",uf.response_for_acclamation("Tudo isto é mistério da fé!")]; esp['acl']="Tudo isto é mistério da fé!"
        else: a=r.choice(ACL); linhas+=[a,uf.response_for_acclamation(a)]; esp['acl']=a
    if not rt.absent_part(t[5]):
        k=r.random()
        if noite: linhas+=["BÊNÇÃO FINAL - MR., p.129","O Senhor esteja convosco.","O Deus de infinita bondade, que, pela encarnação"]
        elif k<.4: b=r.choice(['578','579','580','581','583','585','587']); linhas+=[f"BÊNÇÃO FINAL - MR., p.{b}","O Senhor esteja convosco.",next(w for p,_,w in uf.BLESSING_OPENINGS if p==b)]; esp['ben']=b
        else: linhas.append("BÊNÇÃO FINAL\nO Senhor esteja convosco.")
    esp['pag']="124 / 128" if noite else t[2]['page']
    if dec24:
        esp['pref']=("453 / "+esp['pref']) if noite else esp['pref']+" / 455"
        esp['ben']="578 / 129" if noite else "578 / 579"
    mes=(d-timedelta(days=7)); nome=("NATAL-Noite" if noite else "NATAL-Dia" if (d.month,d.day)==(12,25) else "DOMINGO")
    suf="" if versao==1 else f"-{versao}"
    return f"{UP}{mes.year}/{mes.month:02d}/33-Povo-Deus-62-{d.day:02d}_{d.month:02d}_{nome}-Prova-Final{suf}.pdf","\n".join(linhas),esp
textos={}; esperado={}
for off in range(-14,36):
    d=hoje+timedelta(days=off)
    if d<date.fromisoformat(os.environ.get('FOLHETOS_DESDE','2027-01-02')) or not especial(d): continue
    r=random.Random(f"pub-{d}"); sai=d-timedelta(days=r.choice([4,6,8,12]))
    if hoje<sai: continue
    corr=r.random()<.25; cs=d-timedelta(days=2)
    u,t,e=folheto(d); textos[u]=t; esperado[d.isoformat()]=(u,e)
    if corr and hoje>=cs: u,t,e=folheto(d,2); textos[u]=t; esperado[d.isoformat()]=(u,e)
    m=u.replace('Prova-Final','Versao-Celular').replace('-2.pdf','.pdf'); textos[m]="SAUDAÇÃO INICIAL\nilegível"
    # outros folhetos da mesma data, que não podem entrar (na noite de 24/12 não há: com o nome igual, o falso cobriria o verdadeiro)
    for chance,domingo,natal,versao in ((.2,'VIGILIA-de-Festa','VIGILIA-Festa',9),(.1,'Esplanada','NATAL-Esplanada',8)):
        nome=u.replace('DOMINGO',domingo).replace('NATAL-Dia',natal)
        if r.random()<chance and nome!=u: textos[nome]=folheto(d,versao)[1]
uf.list_pdfs=lambda y,m:[u for u in textos if f"/{y}/{m:02d}/" in u]
uf.discover_recent_media=lambda:list(textos)
uf.pdf_text=lambda url,allow_ocr=False:textos[url]
import io,contextlib
buf=io.StringIO()
with contextlib.redirect_stdout(buf): uf.main()
log=buf.getvalue(); open(os.environ.get('FOLHETOS_ENCONTRADOS','/tmp/folhetos_falsos.txt'),'w').write("\n".join(sorted({l.split()[1]+' '+l.split()[3] for l in log.splitlines() if l.startswith('[folheto] 20') and l.split()[2].startswith('(')})))
for l in log.splitlines():
    if 'Falha' in l or 'não foi processado' in l: print('LEITOR:',l)
json.dump({k:v[1] for k,v in esperado.items()},open('esperado.json','w'),ensure_ascii=False)
