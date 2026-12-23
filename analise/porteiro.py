"""O porteiro da publicação barra dado estragado? Estraga um campo de um dia por vez e roda as mesmas conferências do robô.
Cada estrago tem de ser recusado (nada vai ao ar), consertado ou refeito pelo Missal (a fita, o campo ou o dia). Uso: porteiro.py REPOSITÓRIO [quantos] [semente]"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

copia, quantos = Path(sys.argv[1]).resolve(), int(sys.argv[2]) if len(sys.argv) > 2 else 60
sys.path.insert(0, str(copia / "scripts"))
import auto_fix  # noqa: E402
random.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 23)
HOJE = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
# As mesmas conferências de scripts/daily_pipeline.sh, das mais rápidas para as mais demoradas (do check_quality, só a parte dos dados).
RAPIDO = "import sys; sys.path.insert(0,'scripts'); import check_quality as q; d=q.load_js_object(q.ROOT/'data.js'); q.check_data(d,q.load_js_object(q.ROOT/'status.js')); q.check_calendar(d); sys.exit(bool(q.problems))"
PASSOS = [["scripts/auto_fix.py"], ["scripts/validate_daily.py"], ["scripts/verify_daily.py"], ["scripts/check_missal_references.py"], ["-c", RAPIDO], ["scripts/test_regressions.py"]]
VALORES = [("sem o campo", None), ("nulo", None), ("vazio", ""), ("número", 7), ("código", "<img src=x onerror=alert(1)>"),
           ("lista vazia", []), ("objeto", {}), ("texto trocado", "Outra coisa qualquer"), ("página que não existe", "1999"),
           *[("valor de outro dia", None)] * 6]        # o mais difícil de perceber: também existe no Missal
INOFENSIVOS = {"autoReview", "source", "label", "quick", "officialVerifiedParts", "officialLeafletApplied", "ritesPendingOfficial"}   # a página não lê, ou o robô recalcula
texto = (copia / "data.js").read_text(encoding="utf-8")
inicio, fim = texto.index("{"), texto.rindex("}") + 1
dados = json.loads(texto[inicio:fim])


def caminhos(o, pre=()):
    if isinstance(o, (dict, list)):
        for k, v in (o.items() if isinstance(o, dict) else enumerate(o)):
            yield (*pre, k)
            yield from caminhos(v, (*pre, k))


def publicar(d):
    """Roda as conferências com esses dados: (nome da que recusou ou None, dados que iriam ao ar)."""
    with tempfile.TemporaryDirectory() as t:
        pasta = Path(t) / "site"
        shutil.copytree(copia, pasta, ignore=shutil.ignore_patterns(".git", "node_modules", "analise"))
        (pasta / "data.js").write_text(texto[:inicio] + json.dumps(d, ensure_ascii=False, **FORMATO) + texto[fim:], encoding="utf-8")
        for p in PASSOS:
            r = subprocess.run([sys.executable, *p], cwd=pasta, capture_output=True, text=True)
            if r.returncode:
                return (p[0] if p[0] != "-c" else "check_quality") + ": " + (r.stdout + r.stderr).strip().split("\n")[-1][:160], None
        final = (pasta / "data.js").read_text(encoding="utf-8")
        return None, json.loads(final[final.index("{"):final.rindex("}") + 1])


def pelo_missal(d, dia):
    """O que não ficou como estava ficou exatamente como o calendário do Missal monta (a fita, o campo ou o dia inteiro)?"""
    missal, certo = auto_fix.fresh_entry(date.fromisoformat(dia)), bons[dia]
    if d.get("quick") != auto_fix.quick_from_tapes(d["tapes"]) or len(d["tapes"]) != 5:
        return False
    return all(d.get(k) in (certo.get(k), missal.get(k)) for k in set(d) | set(certo) if k not in ("tapes", "quick", "autoReview", "officialVerifiedParts", "officialLeafletApplied")) \
        and all(t in (certo["tapes"][i], missal["tapes"][i]) for i, t in enumerate(d["tapes"]))


# Primeiro sem estrago nenhum: se as conferências já recusassem os dados bons, o teste não provaria nada.
FORMATO = {"indent": 2} if "\n" in texto[inicio:inicio + 4] else {"separators": (",", ":")}
recusa, bons = publicar(dados)
if recusa:
    print("A CONFERÊNCIA NÃO VALE: os dados sem estrago foram recusados por", recusa)
    sys.exit()
# Sorteia primeiro todos os estragos (sempre os mesmos, para poder repetir) e confere vários ao mesmo tempo.
dias, estragos = [k for k in sorted(dados) if k >= HOJE], []   # os dias que já passaram o robô nunca reescreve
com_folheto = [k for k in dias if auto_fix.has_leaflet(dados[k])]
while len(estragos) < quantos:
    d = json.loads(texto[inicio:fim])
    dia = random.choice(com_folheto if com_folheto and len(estragos) % 2 else dias)      # metade nos dias com folheto, em que o calendário não manda em tudo
    alvo = random.choice([c for c in caminhos(d[dia]) if c[0] not in INOFENSIVOS])
    nome, valor = random.choice(VALORES)
    o = d[dia]
    for k in alvo[:-1]:
        o = o[k]
    antes = o[alvo[-1]]
    if nome == "sem o campo" and alvo[-1] == "verifiedByFolheto":
        continue   # a etiqueta só fica mais modesta ("Sugestão" em vez de "Conferido no folheto")
    if nome == "valor de outro dia":
        try:
            valor = json.loads(texto[inicio:fim])[random.choice(sorted(dados))]
            for k in alvo:
                valor = valor[k]
        except (KeyError, IndexError, TypeError):
            continue
        if alvo[-1] in ("verifiedByFolheto", "suggestion", "fromMissal"):
            continue   # só a etiqueta
    if nome == "sem o campo":
        del o[alvo[-1]]
    elif antes == valor:
        continue
    else:
        o[alvo[-1]] = valor
    onde = ".".join("#" if isinstance(k, int) else str(k) for k in alvo)
    estragos.append((d, dia, f"{dia} {onde} = {nome} (era {json.dumps(antes, ensure_ascii=False)[:90]})"))
passou, barrado, consertado, refeito, livre, motivos = [], 0, 0, 0, 0, Counter()
with ThreadPoolExecutor(os.cpu_count() or 2) as equipe:
    for i, ((d, dia, texto_do_estrago), (recusa, final)) in enumerate(zip(estragos, equipe.map(lambda e: publicar(e[0]), estragos)), 1):
        if i % 25 == 0:
            print(f"  … {i} de {quantos}", flush=True)
        if recusa:
            barrado += 1
            motivos[recusa.split(":")[0]] += 1
        elif final[dia] == bons[dia]:
            consertado += 1
        elif pelo_missal(final[dia], dia):
            refeito += 1
        elif re.search(r"= (texto trocado|valor de outro dia)", texto_do_estrago) and re.search(r"details|\.?note =| note =|folheto\w*Url|tapes\.# = |tapes = ", texto_do_estrago):
            livre += 1     # limite conhecido: num dia com folheto, um texto comum no lugar de outro só um leitor percebe
        else:
            passou.append(texto_do_estrago)
            print("PROBLEMA: o porteiro deixou passar:", texto_do_estrago, flush=True)
print("quem barrou:", dict(motivos))
print(f"FIM porteiro: {len(passou)} problema(s) — {quantos} estragos: {barrado} barrados, {consertado} consertados sozinhos, {refeito} refeitos pelo Missal, {livre} só um leitor perceberia (texto comum trocado por outro)")
