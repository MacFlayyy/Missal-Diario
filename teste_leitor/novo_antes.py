"""Leitor novo × leitor que está no ar, nos folhetos reais: só as decisões que mudaram."""
import importlib.util, sys, json
from pathlib import Path
sys.path.insert(0, "analise"); sys.path.insert(0, "scripts"); sys.path.insert(0, "teste_leitor")
import folhetos_reais as fr, update_folheto as novo
from ruido import when
spec = importlib.util.spec_from_file_location("uf_antes", "scripts/uf_antes.py"); antes = importlib.util.module_from_spec(spec); spec.loader.exec_module(antes)
n = ig = 0
for f in sorted(Path("textos").glob("*.txt")):
    nome = f.name[:-4]
    try: dia = when(nome)
    except Exception: continue
    t = f.read_text(encoding="utf-8"); url = "https://arqbrasilia.com.br/wp-content/uploads/%s/%s/%s" % (nome[:4], nome[5:7], nome[8:]); n += 1
    fr.uf = antes; a = fr.decisoes(fr.aplicar(dia, t, url)); fr.uf = novo; b = fr.decisoes(fr.aplicar(dia, t, url))
    if a == b: ig += 1
    else: print("MUDOU", dia, nome[8:55], {k: (a.get(k), b.get(k)) for k in set(a) | set(b) if a.get(k) != b.get(k)})
print("RESUMO novo × antes:", n, "folhetos,", ig, "iguais")
