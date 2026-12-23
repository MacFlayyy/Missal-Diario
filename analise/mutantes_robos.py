"""Os testes dos robôs percebem um defeito? Estraga o código Python de propósito, um ponto por vez, e roda os testes. O que ninguém percebe é PONTO CEGO:
ou o trecho não faz diferença, ou falta um teste. Uso: mutantes_robos.py arquivo.py[:quantos] … [SEMENTE=n] [FUNCOES=uma,outra]   ex.: liturgical_calendar.py:60 update_folheto.py:60"""
import ast,os,random,shutil,subprocess,sys,tempfile,threading,queue,time
from pathlib import Path
repo=Path(__file__).resolve().parents[1]; alvos=[a for a in sys.argv[1:] if '=' not in a] or ['liturgical_calendar.py:40','update_folheto.py:40','ritos_texts.py:20','votive_devotions.py:20','build_devotions.py:20','validate_daily.py:20','auto_fix.py:20']
random.seed(int(next((a[8:] for a in sys.argv if a.startswith('SEMENTE=')),'7'))); funcoes=set(filter(None,next((a[8:] for a in sys.argv if a.startswith('FUNCOES=')),'').split(',')))
CMP={ast.Eq:ast.NotEq,ast.NotEq:ast.Eq,ast.Lt:ast.LtE,ast.LtE:ast.Lt,ast.Gt:ast.GtE,ast.GtE:ast.Gt,ast.In:ast.NotIn,ast.NotIn:ast.In,ast.Is:ast.IsNot,ast.IsNot:ast.Is}
def pontos(tree):
    """(caminho do nó, tipo, descrição)"""
    out=[]
    funcs=[n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,))]
    vistos=set()
    for f in funcs:
        for n in ast.walk(f):
            if id(n) in vistos: continue
            vistos.add(id(n))
            if isinstance(n,ast.Compare) and len(n.ops)>=1:
                for i,o in enumerate(n.ops):
                    if type(o) in CMP: out.append((n,('cmp',i),f.name))
            elif isinstance(n,ast.BoolOp): out.append((n,('bool',),f.name))
            elif isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not): out.append((n,('not',),f.name))
            elif isinstance(n,(ast.If,ast.IfExp)): out.append((n,('se-sempre',),f.name)); out.append((n,('se-nunca',),f.name))
            elif isinstance(n,ast.Constant) and isinstance(n.value,int) and not isinstance(n.value,bool) and n.value<5000: out.append((n,('num',),f.name))
            elif isinstance(n,ast.Constant) and isinstance(n.value,bool): out.append((n,('booleano',),f.name))
            elif isinstance(n,ast.Return) and n.value is not None and not(isinstance(n.value,ast.Constant) and n.value.value is None): out.append((n,('ret',),f.name))
            elif isinstance(n,ast.Expr) and isinstance(n.value,ast.Call): out.append((n,('apaga',),f.name))
            elif isinstance(n,(ast.Continue,ast.Break)): out.append((n,('apaga',),f.name))
    return out
def muta(n,t):
    """aplica no lugar e devolve função que desfaz + descrição"""
    k=t[0]
    if k=='cmp': i=t[1]; o=n.ops[i]; n.ops[i]=CMP[type(o)](); return lambda:n.ops.__setitem__(i,o)
    if k=='bool': o=n.op; n.op=ast.Or() if isinstance(o,ast.And) else ast.And(); return lambda:setattr(n,'op',o)
    if k=='not': v=n.operand; n.operand=ast.UnaryOp(ast.Not(),v); return lambda:setattr(n,'operand',v)
    if k in('se-sempre','se-nunca'): v=n.test; n.test=ast.Constant(k=='se-sempre'); return lambda:setattr(n,'test',v)
    if k=='num': v=n.value; n.value=v+1; return lambda:setattr(n,'value',v)
    if k=='booleano': v=n.value; n.value=not v; return lambda:setattr(n,'value',v)
    if k=='ret': v=n.value; n.value=ast.Constant(None); return lambda:setattr(n,'value',v)
    if k=='apaga':
        c=n.__class__; d=dict(n.__dict__); n.__class__=ast.Pass; return lambda:(setattr(n,'__class__',c),n.__dict__.update(d))
jobs=[]
for a in alvos:
    nome,_,mx=a.partition(':'); src=(repo/'scripts'/nome).read_text(encoding='utf-8'); tree=ast.parse(src); ps=[x for x in pontos(tree) if not funcoes or x[2] in funcoes]; linhas=src.split('\n')
    esc=list(range(len(ps))); random.shuffle(esc); esc=sorted(esc[:int(mx)] if mx else esc)
    print(nome,len(ps),'pontos;',len(esc),'escolhidos',flush=True)
    for i in esc:
        n,t,f=ps[i]; 
        try: desf=muta(n,t); novo=ast.unparse(tree); desf()
        except Exception: continue
        jobs.append((nome,f,n.lineno,t[0],linhas[n.lineno-1].strip()[:150],novo))
random.shuffle(jobs); fila=queue.Queue(); [fila.put(j) for j in jobs]; print('mutantes',len(jobs),flush=True)
lock=threading.Lock(); cont={'morto':0,'vivo':0}; ini=time.time()
def trabalha(w):
    C=Path(tempfile.mkdtemp(prefix='mut-'))/'site'; shutil.copytree(repo,C,ignore=shutil.ignore_patterns('.git','node_modules')); env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    while True:
        try: nome,f,ln,t,l,novo=fila.get_nowait()
        except queue.Empty: return
        alvo=C/'scripts'/nome; orig=alvo.read_text(encoding='utf-8'); alvo.write_text(novo,encoding='utf-8')
        try:
            r=subprocess.run([sys.executable,'scripts/test_regressions.py'],cwd=C,env=env,capture_output=True,text=True,timeout=120); vivo=r.returncode==0
            if vivo: r=subprocess.run([sys.executable,'scripts/check_missal_references.py'],cwd=C,env=env,capture_output=True,text=True,timeout=120); vivo=r.returncode==0
        except subprocess.TimeoutExpired: vivo=False
        alvo.write_text(orig,encoding='utf-8')
        with lock:
            cont['vivo' if vivo else 'morto']+=1
            if vivo:
                print(f'PONTO CEGO: {nome}:{ln} em {f}(): {t} | {l}',flush=True)
            if (cont['vivo']+cont['morto'])%50==0: print(cont,int(time.time()-ini),'s',flush=True)
ts=[threading.Thread(target=trabalha,args=(w,)) for w in range(os.cpu_count() or 2)]; [t.start() for t in ts]; [t.join() for t in ts]
print(f"FIM mutantes dos robôs: {cont['vivo']+cont['morto']} mudanças, {cont['morto']} percebidas, {cont['vivo']} ponto(s) cego(s); {int(time.time()-ini)} s",flush=True)
