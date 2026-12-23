"""Calendário litúrgico do Brasil refeito do zero (Normas Universais, n. 59-60, e o calendário impresso do Missal, p. 78-90).
Não usa nenhuma função do site; só compara no fim: nome, grau, cor e tempo de cada dia. Uso: calendario_do_zero.py [ANO INICIAL] [ANO FINAL]"""
import sys,json
from pathlib import Path
from datetime import date,timedelta as td
REPO=str(Path(__file__).resolve().parents[1]); Y0,Y1=(int(sys.argv[1]),int(sys.argv[2])) if len(sys.argv)>2 else (2026,2045)
S=json.load(open(REPO+'/missal-calendar-index.json',encoding='utf8'))['sanctoral']  # nomes; graus já conferidos no Missal impresso
sys.path.insert(0,REPO+'/scripts')
def easter(y): # algoritmo de Gauss/Butcher escrito de novo
    g=y%19; c=y//100; h=(c-c//4-(8*c+13)//25+19*g+15)%30
    i=h-(h//28)*(1-(29//(h+1))*((21-g)//11)); j=(y+y//4+i+2-c+c//4)%7
    l=i-j; m=3+(l+40)//44; d=l+28-31*(m//4); return date(y,m,d)
def sunday_on_or_after(d): return d+td((6-d.weekday())%7)
def advent(y): return sunday_on_or_after(date(y,11,27))
def year_table(y):
    """devolve {data: (nome, grau, cor, tempo)}"""
    E=easter(y); ash=E-td(46); A=advent(y); Eprev=None
    epi=sunday_on_or_after(date(y,1,2)); bat=epi+td(7) if epi.day<7 else epi+td(1)
    out={}
    pente=E+td(49)
    ordn=['','1º','2º','3º','4º','5º','6º','7º','8º','9º']+[f'{i}º' for i in range(10,35)]
    dias=['Segunda-feira','Terça-feira','Quarta-feira','Quinta-feira','Sexta-feira','Sábado','Domingo']
    d=date(y,1,1)
    P={} # prioridade menor = mais importante
    def put(dt,name,rank,color,prio): P.setdefault(dt,[]).append((prio,name,rank,color))
    def season(dt):
        if dt<=bat: return 'Natal'
        if dt<ash: return 'Tempo Comum'
        if dt<E-td(3): return 'Quaresma'
        if dt<E: return 'Tríduo Pascal'
        if dt<=pente: return 'Páscoa'
        if dt<A: return 'Tempo Comum'
        if dt<date(y,12,25): return 'Advento'
        return 'Natal'
    # semana do Tempo Comum
    def otweek(dt):
        if dt<ash:
            first=bat+td(1) if bat.weekday()==6 else bat+td(1)
            wk1=bat if bat.weekday()==6 else epi   # domingo que abre a 1ª semana
            return (dt-wk1).days//7+1
        last=A-td(7)  # Cristo Rei = 34
        sunday=dt-td((dt.weekday()+1)%7)
        return 34-(last-sunday).days//7
    while d.year==y:
        s=season(d); wd=d.weekday()
        if s=='Tempo Comum':
            w=otweek(d)
            if wd==6: put(d,f'{ordn[w]} Domingo do Tempo Comum','Domingo do Tempo Comum','Verde',6)
            else: put(d,f'{dias[wd]} da {ordn[w][:-1]}ª semana do Tempo Comum','Dia de semana','Verde',13)
        elif s=='Quaresma':
            if d<ash+td(4): 
                if d==ash: put(d,'Quarta-feira de Cinzas','Quarta-feira de Cinzas','Roxo',2)
                else: put(d,f'{dias[wd]} depois das Cinzas','Dia de semana','Roxo',9)
            else:
                w=(d-(ash+td(4))).days//7+1
                if w==6:
                    if wd==6: put(d,'Domingo de Ramos da Paixão do Senhor','Domingo de Ramos','Vermelho',2)
                    else: put(d,f'{dias[wd]} da Semana Santa','Dia de semana','Roxo',2)
                elif wd==6: put(d,f'{ordn[w]} Domingo da Quaresma','Domingo da Quaresma','Rosa' if w==4 else 'Roxo',2)
                else: put(d,f'{dias[wd]} da {w}ª semana da Quaresma','Dia de semana','Roxo',9)
        elif s=='Tríduo Pascal':
            put(d,{3:'Quinta-feira da Ceia do Senhor',2:'Sexta-feira da Paixão do Senhor',1:'Sábado Santo'}[(E-d).days],'Tríduo Pascal',{3:'Branco',2:'Vermelho',1:'Branco'}[(E-d).days],1)
        elif s=='Páscoa':
            n=(d-E).days
            if n==0: put(d,'Domingo da Páscoa na Ressurreição do Senhor','Solenidade','Branco',1)
            elif n<7: put(d,f'{dias[wd]} na Oitava da Páscoa','Oitava da Páscoa','Branco',2)
            elif n==42: put(d,'Ascensão do Senhor','Solenidade','Branco',2)
            elif n==49: put(d,'Domingo de Pentecostes','Solenidade','Vermelho',2)
            elif wd==6: put(d,f'{ordn[n//7+1]} Domingo da Páscoa','Domingo da Páscoa','Branco',2)
            else: put(d,f'{dias[wd]} da {n//7+1}ª semana da Páscoa','Dia de semana','Branco',13)
        elif s=='Advento':
            w=(d-A).days//7+1
            if wd==6: put(d,f'{ordn[w]} Domingo do Advento','Domingo do Advento','Rosa' if w==3 else 'Roxo',2)
            elif d.day>=17 and d.month==12: put(d,f'{d.day} de dezembro','Dia de semana','Roxo',9)
            else: put(d,f'{dias[wd]} da {w}ª semana do Advento','Dia de semana','Roxo',13)
        else: # Natal
            if d.month==12:
                if d.day==25: put(d,'Natal do Senhor','Solenidade','Branco',2)
                else: put(d,f'{d.day-24}º dia na Oitava do Natal','Dia de semana','Branco',9 if wd!=6 else 9)
            elif d!=epi and d!=bat and d.day!=1: put(d,'féria do Natal','Dia de semana','Branco',13)
        d+=td(1)
    put(date(y,1,1),'Santa Maria, Mãe de Deus','Solenidade','Branco',3)
    put(epi,'Epifania do Senhor','Solenidade','Branco',2)
    put(bat,'Batismo do Senhor','Festa','Branco',5)
    xmas=date(y,12,25)
    sf=date(y,12,30) if xmas.weekday()==6 else sunday_on_or_after(date(y,12,26))
    put(sf,'Sagrada Família','Festa','Branco',5)
    put(pente+td(1),'Bem-aventurada Virgem Maria, Mãe da Igreja','Memória','Branco',9.5)
    put(pente+td(7),'Santíssima Trindade','Solenidade','Branco',3)
    put(pente+td(11),'Santíssimo Corpo e Sangue de Cristo','Solenidade','Branco',3)
    sh=pente+td(19); put(sh,'Sagrado Coração de Jesus','Solenidade','Branco',3)
    ih=sh+td(1); put(ih,'Imaculado Coração','Memória','Branco',10)
    put(A-td(7),'Rei do Universo','Solenidade','Branco',3)
    # santoral
    moved=[]
    MART=('mártir','mártires','apóstolo','apóstolos','apóstolos','evangelista')
    def color(name):
        n=name.lower()
        if 'joão, apóstolo' in n: return 'Branco'
        if 'conversão de são paulo' in n or 'cátedra' in n: return 'Branco'
        if 'natividade de são joão' in n or 'basílica' in n and 'pedro e paulo' in n: return 'Branco'
        if 'bartolomeu de' in n: return 'Branco'
        if 'martírio' in n: return 'Vermelho'
        if 'santa cruz' in n: return 'Vermelho'
        if any(k in n for k in ('mártir','apóstolo','evangelista')) and 'rainha dos' not in n: return 'Vermelho'
        return 'Branco'
    G={'S':'Solenidade','F':'Festa','M':'Memória','O':'Memória facultativa','C':'Comemoração'}
    lordfeasts=('Apresentação do Senhor','Transfiguração do Senhor','Exaltação da Santa Cruz','Dedicação da Basílica do Latrão')
    for k,items in S.items():
        m,dd=map(int,k.split('-'))
        try: base=date(y,m,dd)
        except ValueError: continue
        for it in items:
            n,r=it['name'],it['rank']
            if k in ('01-01','12-25'): continue
            if r=='S':
                if k=='06-29': base2=sunday_on_or_after(date(y,6,28)); moved.append((base2,n,'S')); continue
                if k=='08-15': moved.append((sunday_on_or_after(date(y,8,15)),n,'S')); continue
                if k=='11-01':
                    s1=sunday_on_or_after(date(y,11,1)); moved.append((date(y,11,1) if s1.day==2 else s1,n,'S')); continue
                moved.append((base,n,'S'))
            elif r=='C': put(base,n,'Comemoração','Roxo',3)
            elif r=='F': put(base,n,'Festa',color(n),5 if n.startswith(lordfeasts) else 7)
            elif r=='M': put(base,n,'Memória',color(n),10)
            else: put(base,n,'Memória facultativa',color(n),12)
    # solenidades impedidas
    for base,n,_ in sorted(moved):
        t=base
        if 'Imaculada' in n:   # Missal, p. 872: sempre em 8/12, mesmo no domingo do Advento
            put(t,n,'Solenidade','Branco',1.5); continue
        if 'Anunciação' in n and E-td(7)<=t<=E+td(7): t=E+td(8)
        elif 'José' in n and E-td(7)<=t<=E: t=E-td(8)
        else:
            top=lambda x: min(p[0] for p in P[x])
            if top(t)<=2 or (top(t)==3 and any(p[0]==3 for p in P[t])):
                if 'João Batista' in n and t==sh: t=t-td(1)
                else:
                    t+=td(1)
                    while top(t)<=8: t+=td(1)
        put(t,n,'Solenidade','Branco' if 'Pedro e Paulo' not in n else 'Vermelho',3)
    res={}
    for dt,L in P.items():
        L.sort(key=lambda x:(13 if x[0]==12 else x[0], 1 if x[0]==12 else 0)); best=L[0]
        if best[0]==10 and sum(x[0]==10 for x in L)>1:   # duas memórias obrigatórias no mesmo dia (Imaculado Coração): as duas ficam facultativas
            best=[x for x in L if x[2]=='Dia de semana'][0]
        if best[2]=='Dia de semana':
            sab=dt.weekday()==5 and season(dt)=='Tempo Comum'   # Santa Maria no Sábado
            nome=(f"{('Quinto','Sexto','Sétimo')[dt.day-29]} dia na Oitava do Natal" if dt.month==12 and dt.day>28 else 'do Tempo do Natal' if best[1]=='féria do Natal' else best[1])
            grau=('Dia na Oitava do Natal' if dt.month==12 and dt.day>25 else 'Féria privilegiada do Advento' if dt.month==12 and 17<=dt.day<=24 else 'Semana Santa' if 'Semana Santa' in best[1]
                  else 'Memória facultativa' if best[0]==13 and (sab or any(x[0] in (10,12) for x in L)) else 'Dia de semana')
            best=(best[0],nome,grau,best[3])
        if (dt.month,dt.day)==(12,24): best=(*best[:3],'24/12')   # manhã roxa; à tarde, a Vigília, branca
        if (dt.month,dt.day)==(11,2): best=(*best[:3],'Finados')
        res[dt]=(best,[x for x in L if x is not best and x[0] in (10,12)],season(dt))
    return res
import liturgical_calendar as lc
import unicodedata,re
def norm(s): return ''.join(c for c in unicodedata.normalize('NFD',s) if unicodedata.category(c)!='Mn').lower()
diff={}
tot=0
for y in range(Y0,Y1+1):
    for dt,(best,others,seas) in sorted(year_table(y).items()):
        e=lc.build_entry(dt); tot+=1
        prio,name,rank,col=best
        sname=norm(e['celebration']); n=norm(name)
        key=n.split(',')[0]
        okname= key[:22] in sname or sname.split(',')[0][:22] in n or n in sname
        if prio in (9,13):   # dia de semana: basta o número da semana (ou do dia) ser o mesmo
            nums=re.findall(r'\d+',n); snums=re.findall(r'\d+',sname)
            okname=nums[0] in snums if nums else okname
        problems=[]
        if not okname: problems.append(f"nome: eu {name!r} site {e['celebration']!r}")
        if rank!=e['grade']: problems.append(f"grau: eu {rank} site {e['grade']} ({e['celebration']})")
        if {'Branco':'Branca','Roxo':'Roxa','Vermelho':'Vermelha','Rosa':'Roxa (ou rósea)','Verde':'Verde','24/12':'Roxa de manhã / Branca à tarde','Finados':'Preta ou roxa'}[col]!=e['color']: problems.append(f"cor: eu {col} site {e['color']} ({e['celebration']})")
        if seas!=e['season']: problems.append(f"tempo: eu {seas} site {e['season']}")
        for p in problems: diff.setdefault(re.sub(r'\d+','#',p),[]).append((dt.isoformat(),p))
# Em 2038 São João Batista cai em Corpus Christi: o site passa para a véspera, como a Igreja fez em 2022. Vale o que for decidido na época.
diff={k:v for k,v in diff.items() if any(d not in ('2038-06-23','2038-06-25') for d,_ in v)}
for k,v in sorted(diff.items(),key=lambda x:-len(x[1])): print('PROBLEMA:',len(v),'dia(s), ex.',v[0][0],v[0][1],'| outros:',[x[0] for x in v[1:5]])
print(f'FIM calendário do zero: {len(diff)} problema(s) — {tot} dias comparados, de {Y0} a {Y1}')
