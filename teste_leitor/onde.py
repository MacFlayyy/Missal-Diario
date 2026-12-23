import sys,re
from pathlib import Path
sys.path.insert(0,"scripts"); sys.path.insert(0,"teste_leitor")
import update_folheto as U
for f in sorted(Path("textos").glob("*2025*07_12*.txt"))+sorted(Path("textos").glob("*07_12*.txt")):
    t=f.read_text(encoding="utf-8"); p=t.translate(U._ACCENT_MAP).lower()
    for m in re.finditer(r"mist.rio\s*da\s*fe|vinde,? senhor jesus|proclamamos a vossa",p): print("ONDE",f.name[8:50],m.start(),repr(t[max(0,m.start()-22):m.end()+45]))
