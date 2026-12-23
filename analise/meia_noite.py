"""A meia-noite passa no meio de uma execução do robô: em cada ponto possível, tudo continua certo? Trabalha numa cópia.
Uso: python analise/meia_noite.py 2027-01-02 2027-03-27 …   (a virada é do dia dado para o seguinte)"""
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import robo_no_futuro as rf

ruins = viradas = 0
base = rf.copia_para_teste()
passos = [p for p in rf.PASSOS if p not in ("comparar", "check_folheto_completo")]
for dia in map(date.fromisoformat, sys.argv[1:] or ["2027-01-02"]):
    for corte in range(1, len(passos)):
        pasta = base.parent / "virada"
        shutil.rmtree(pasta, ignore_errors=True)
        shutil.copytree(base, pasta)
        for i, passo in enumerate(passos):
            quando = f"{dia}T23:59:40" if i < corte else f"{dia + timedelta(days=1)}T00:00:20"
            env = dict(os.environ, PYTHONPATH=str(rf.AQUI / "relogio"), FAKE_NOW=quando)
            r = subprocess.run([sys.executable, str(passo) if isinstance(passo, Path) else f"scripts/{passo}.py"], cwd=pasta, env=env, capture_output=True, text=True)
            if r.returncode:
                ruins += 1
                print(f"PROBLEMA: {dia}, virada antes de {Path(str(passos[corte])).stem}: falhou em {Path(str(passo)).stem}: " + (r.stdout + r.stderr)[-500:].replace("\n", " | "), flush=True)
                break
        viradas += 1
shutil.rmtree(base.parent, ignore_errors=True)
print(f"FIM meia-noite: {ruins} problema(s) — {viradas} viradas")
