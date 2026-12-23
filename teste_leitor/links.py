"""Todos os endereços que o site abre ainda respondem? (Só lê; imprime endereço e resposta.)"""
import json,re,requests,time
from pathlib import Path
UA={"User-Agent":"Mozilla/5.0 (MissalDiario/1.0; parish liturgy helper)"}
s=Path("data.js").read_text(encoding="utf-8"); D=json.loads(s[s.index("{"):s.rindex("}")+1])
U={}
for k,e in D.items():
    for c in ("folhetoUrl","folhetoDesktopUrl","folhetoMobileUrl","dailySourceUrl","sourceUrl"):
        if e.get(c): U.setdefault(e[c],[]).append(k+" "+c)
h=Path("index.html").read_text(encoding="utf-8")
for u in set(re.findall(r'(?:href|src)="(https?://[^"]+)"',h))|{"http://missaldiario.com.br/","https://missaldiario.com.br/","https://www.missaldiario.com.br/","http://www.missaldiario.com.br/","https://macflayyy.github.io/Missal-Diario/","https://macflayyy.github.io/Missal-Diario/sw.js","https://macflayyy.github.io/Missal-Diario/data.js","https://missaldiario.com.br/nao-existe","https://missaldiario.com.br/index.html","https://missaldiario.com.br/Missal-Diario-Standalone.html","https://missaldiario.com.br/robots.txt","https://missaldiario.com.br/sitemap.xml","https://missaldiario.com.br/manifest.webmanifest","https://missaldiario.com.br/favicon.ico","https://missaldiario.com.br/README.md","https://missaldiario.com.br/scripts/update_folheto.py"}:
    U.setdefault(u.replace("&amp;","&"),[]).append("página")
ruim=0
for u,onde in sorted(U.items()):
    for t in range(3):
        try:
            r=requests.get(u,headers=UA,timeout=40,stream=True,allow_redirects=True); c=r.status_code; tipo=r.headers.get("Content-Type","")[:40]; fim=r.url; hist=[x.status_code for x in r.history]; r.close(); break
        except Exception as x: c,tipo,fim,hist=type(x).__name__,"","",[]; time.sleep(3)
    ok=c==200 and (not u.lower().endswith(".pdf") or "pdf" in tipo); ruim+=not ok
    print("LINK","ok " if ok else "RUIM",c,tipo,u if len(u)<150 else u[:150],("→ "+fim+" "+str(hist)) if hist else "","|",len(onde),onde[0])
print("FIM_LINKS",len(U),"ruins",ruim)
