"""A página como se fosse cada dia: roda o robô naquele dia (com folhetos inventados) e a auditoria do site às 9h da manhã, no celular e no computador.
Uso: python analise/pagina_no_futuro.py INÍCIO FIM [passo em dias] [auditoria]      (precisa do Playwright)"""
import http.server
import os
import re
import shutil
import subprocess
import sys
import threading
from datetime import date, timedelta
from functools import partial

import robo_no_futuro as rf

inicio, fim = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2])
passo, qual = int(sys.argv[3]) if len(sys.argv) > 3 else 1, sys.argv[4] if len(sys.argv) > 4 else "full-site-audit"


class Calado(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


pasta = rf.copia_para_teste()
servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Calado, directory=str(pasta)))
threading.Thread(target=servidor.serve_forever, daemon=True).start()
origem = f"http://127.0.0.1:{servidor.server_address[1]}/"
texto = (pasta / "scripts" / f"{qual}.cjs").read_text(encoding="utf-8").replace("http://127.0.0.1:8765/", origem)
if qual == "full-site-audit":   # um celular e um computador bastam: o que muda de um dia para o outro é o conteúdo
    texto = texto.replace("for(const c of scenarios)await run(c);", "for(const c of scenarios.filter(c=>['android-360','desktop-1440'].includes(c.name)))await run(c);")
    texto = re.sub(r" const pwa=\{name:'pwa-offline'.*?(?= if\(!skipPublic\)\{)", "", texto, flags=re.S)
(pasta / "scripts" / "auditoria-do-dia.cjs").write_text(texto, encoding="utf-8")
reais = [k for k, v in rf.ler(pasta).items() if v.get("officialLeafletApplied")]
desde = (date.fromisoformat(max(reais)) + timedelta(days=1)).isoformat() if reais else inicio.isoformat()
dia, dias, ruins = inicio, 0, 0
while dia <= fim:
    achados = rf.um_dia(pasta, f"{dia}T06:00:00", desde)
    # (A cópia fica em outra pasta: sem o NODE_PATH, o Node não acha o Playwright instalado aqui.)
    env = dict(os.environ, NODE_PATH=os.environ.get("NODE_PATH") or str(rf.AQUI.parent / "node_modules"), FAKE_ISO=f"{dia}T09:00:00-03:00", NODE_OPTIONS=f"--require {rf.AQUI / 'relogio' / 'navegador.cjs'}", AUDIT_CHROMIUM_ONLY="1", AUDIT_SKIP_PUBLIC="1", AUDIT_SKIP_PDF="1", AUDIT_ORIGIN=origem)
    r = subprocess.run(["node", "scripts/auditoria-do-dia.cjs"], cwd=pasta, env=env, capture_output=True, text=True, timeout=1500)
    achados += [x[:260] for x in r.stdout.splitlines() if re.match(r"FAIL|FALHA", x)] or ([f"a auditoria parou: {next((x for x in r.stderr.splitlines() if 'Error' in x), r.stderr[-300:])}"] if r.returncode else [])
    for a in achados[:5]:
        print(f"PROBLEMA: {dia}: {a}", flush=True)
    ruins, dias, dia = ruins + len(achados), dias + 1, dia + timedelta(days=passo)
servidor.shutdown()
shutil.rmtree(pasta.parent, ignore_errors=True)
print(f"FIM página no futuro: {ruins} problema(s) — {dias} dias, de {inicio} a {fim}, {qual}")
