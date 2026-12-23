"""Como simular.py, mas com folhetos em todo domingo e dia especial. Uso: simular2.py COPIA INICIO FIM [PASSO]"""
import subprocess,sys,os
from datetime import date,timedelta
cp,ini,fim=sys.argv[1],date.fromisoformat(sys.argv[2]),date.fromisoformat(sys.argv[3]); passo=int(sys.argv[4]) if len(sys.argv)>4 else 1
os.chdir(cp)
q=open('scripts/check_quality.py',encoding='utf8').read()
q=q.replace("    check_engine_forever()\n    check_cycle_400_years()\n    check_devotions_forever()\n","    import os\n    if os.environ.get('SEMPRE'):\n        check_engine_forever(); check_cycle_400_years(); check_devotions_forever()\n")
open('scripts/check_quality.py','w',encoding='utf8').write(q)
q=open('scripts/test_special_days.py',encoding='utf8').read()
q=q.replace("def run():\n    check_future_days()\n","def run():\n    if os.environ.get('SEMPRE'): check_future_days()\n"); open('scripts/test_special_days.py','w',encoding='utf8').write(q)
S=lambda n:f'scripts/{n}.py'
steps=[S('generate_daily'),'/home/claude/ft/folhetos_falsos.py',S('build_devotions'),S('auto_fix'),S('validate_daily'),S('bump_daily_version'),S('build_standalone'),S('verify_daily'),S('test_regressions'),S('check_missal_references'),S('check_quality'),'/home/claude/ft/conferir_esperado.py',S('check_folheto_completo')]
d=ini; bad=0; n=0; horas=['00:20','04:10','22:05']
while d<=fim:
    env=dict(os.environ,PYTHONPATH='/home/claude/ft',FAKE_NOW=f'{d}T{horas[n%3]}:00',FOLHETOS_ENCONTRADOS='/tmp/fake_found_'+os.path.basename(cp.rstrip('/'))+'.txt')
    for s in steps:
        r=subprocess.run([sys.executable,s],env=env,capture_output=True,text=True)
        out=(r.stdout+r.stderr).strip()
        if r.returncode and not (s.endswith('check_folheto_completo.py') and r.returncode==2):
            bad+=1; print(f'{d} FALHA em {os.path.basename(s)}:',out[-900:].replace('\n',' | '),flush=True)
            if 'conferir' in s: continue
            break
        if s.endswith('auto_fix.py') and ('descartado' in out or 'refeito' in out): bad+=1; print(f'{d} DESCARTOU:',out[:600].replace('\n',' | '),flush=True)
        if 'LEITOR:' in out: print(d,out[:300],flush=True)
    n+=1; d+=timedelta(passo)
    if n%30==0: print('...',d,'falhas até agora',bad,flush=True)
print('FIM',cp,'dias',n,'falhas',bad,flush=True)
