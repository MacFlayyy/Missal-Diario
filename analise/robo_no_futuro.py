"""O robô inteiro como se cada dia fosse hoje, um depois do outro, com folhetos inventados em todo domingo e dia especial:
nada pode falhar, nenhum folheto pode ser descartado, e o site tem de dizer o mesmo que cada folheto. Trabalha numa cópia.
Uso: python analise/robo_no_futuro.py INÍCIO FIM [passo em dias]      ex.: 2027-02-01 2027-04-15"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

AQUI, RAIZ = Path(__file__).resolve().parent, Path(__file__).resolve().parents[1]
# (check_folheto_completo sai com 2 quando o folheto ainda não saiu: é aviso, não falha.)
PASSOS = ["generate_daily", AQUI / "folhetos_falsos.py", "build_devotions", "auto_fix", "validate_daily", "bump_daily_version", "build_standalone",
          "verify_daily", "test_regressions", "check_missal_references", "check_quality", "comparar", "check_folheto_completo"]


def ler(pasta):
    s = (pasta / "data.js").read_text(encoding="utf-8")
    return json.loads(s[s.index("{"):s.rindex("}") + 1])


def copia_para_teste():
    """Cópia do repositório em que as conferências "para sempre" (iguais todo dia, e demoradas) só rodam com SEMPRE=1, e as que têm relógio próprio, com SEMANA=1."""
    pasta = Path(tempfile.mkdtemp(prefix="futuro-")) / "site"
    shutil.copytree(RAIZ, pasta, ignore=shutil.ignore_patterns(".git", "node_modules", "analise"))
    for nome, quando, chamadas in (("check_quality", "SEMPRE", ["check_engine_forever()", "check_cycle_400_years()", "check_devotions_forever()"]),
                                   ("test_special_days", "SEMPRE", ["check_future_days()"]), ("test_special_days", "SEMANA", ["check_robot_portrait()", "check_saved_copy()"])):
        arq = pasta / "scripts" / f"{nome}.py"
        s = arq.read_text(encoding="utf-8")
        for c in chamadas:
            assert f"\n    {c}\n" in s, f"não achei {c} em {nome}.py"
            s = s.replace(f"\n    {c}\n", f"\n    __import__('os').environ.get('{quando}') and {c}\n", 1)
        arq.write_text(s, encoding="utf-8")
    return pasta


def diferencas(pasta):
    """O que foi para o site contra o que cada folheto inventado dizia."""
    d, ruins = ler(pasta), []
    for dia, quer in json.loads((pasta / "esperado.json").read_text(encoding="utf-8")).items():
        x = d[dia]
        t = {f["n"]: f for f in x["tapes"]}
        tem = {"pag": t[2]["page"]}
        if "saud" in quer:
            tem.update(saud=t[1]["details"][0][0], ato=t[1]["details"][1][0])
        if "oe" in quer:
            tem.update(oe=t[4]["page"], pref=t[3]["page"], acl=t[4]["details"][0][1])
        if "ben" in quer:
            tem["ben"] = t[5]["page"]
        dif = {c: (quer[c], tem.get(c)) for c in quer if quer[c] != tem.get(c)}
        if dif or not x.get("officialLeafletApplied"):
            ruins.append(f"{dia} {x['celebration']}: {dif or 'folheto não aplicado'}")
    return ruins


def um_dia(pasta, quando, desde, ate=None):
    """Roda o robô nesse instante; devolve a lista de problemas."""
    env = dict(os.environ, PYTHONPATH=str(AQUI / "relogio"), FAKE_NOW=quando, FOLHETOS_DESDE=desde, FOLHETOS_ENCONTRADOS=str(pasta.parent / "encontrados.txt"))
    if date.fromisoformat(quando[:10]).toordinal() % 7 == 0:
        env["SEMANA"] = "1"   # os retratos têm de dar o mesmo em qualquer dia
    for passo in PASSOS:
        if passo == "comparar":
            ruins = diferencas(pasta)
            if ruins:
                return [f"diferente do folheto: {r}" for r in ruins]
            continue
        r = subprocess.run([sys.executable, str(passo) if isinstance(passo, Path) else f"scripts/{passo}.py"], cwd=pasta, env=env, capture_output=True, text=True)
        saida = (r.stdout + r.stderr).strip()
        if r.returncode and not (passo == "check_folheto_completo" and r.returncode in (2, 3)):
            return [f"{Path(str(passo)).stem} falhou: " + saida[-700:].replace("\n", " | ")]
        if passo == "auto_fix" and ("descartado" in saida or "refeito" in saida):
            return ["folheto descartado: " + saida[:500].replace("\n", " | ")]
        if "LEITOR:" in saida:
            return ["leitor: " + saida[:300]]
    return []


def main():
    inicio, fim, passo = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1
    pasta = copia_para_teste()
    reais = [k for k, v in ler(pasta).items() if v.get("officialLeafletApplied")]
    desde = (date.fromisoformat(max(reais)) + timedelta(days=1)).isoformat() if reais else inicio.isoformat()
    dia, dias, ruins = inicio, 0, 0
    while dia <= fim:
        for p in um_dia(pasta, f"{dia}T{('00:20', '04:10', '22:05')[dias % 3]}:00", desde):
            ruins += 1
            print(f"PROBLEMA: {dia}: {p}", flush=True)
        dias, dia = dias + 1, dia + timedelta(days=passo)
        if dias % 30 == 0:
            print(f"  … até {dia}: {ruins} problema(s)", flush=True)
    shutil.rmtree(pasta.parent, ignore_errors=True)
    print(f"FIM robô no futuro: {ruins} problema(s) — {dias} dias, de {inicio} a {fim}")


if __name__ == "__main__":
    main()
