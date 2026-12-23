"""Que site brasileiro de liturgia diária dá para ler dia a dia? Mostra só título, cor e o tamanho da resposta."""
import html, json, re, urllib.request
def pega(u):
    q = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140 Safari/537.36", "Accept-Language": "pt-BR"})
    with urllib.request.urlopen(q, timeout=40) as r: return r.status, r.geturl(), r.read().decode("utf-8", "replace")
for u in ["https://liturgia.cancaonova.com/pb/", "https://liturgia.cancaonova.com/pb/liturgia/?sDia=7&sMes=01&sAno=2027", "https://liturgia.cancaonova.com/pb/liturgia/natal-do-senhor-solenidade-missa-do-dia/?sDia=25&sMes=12&sAno=2026",
          "https://liturgia.up.railway.app/v2/?dia=07&mes=01&ano=2027", "https://liturgia.up.railway.app/?dia=07&mes=01&ano=2027",
          "https://liturgiadiaria.edicoescnbb.com.br/app/user/user/UserView.php?ano=2027&mes=1&dia=7", "https://www.paulus.com.br/portal/liturgia-diaria/", "https://liturgia.cnbb.org.br/"]:
    try:
        s, f, t = pega(u); print("==", s, u, "→", f, len(t))
        if t.lstrip().startswith("{"): d = json.loads(t); print("   ", {k: d[k] for k in ("data", "liturgia", "cor") if k in d}); continue
        for m in list(re.finditer(r"<(h1|h2|h3)[^>]*>(.*?)</\1>", t, re.S))[:8]: print("   ", m.group(1), re.search(r"<[^>]*>", m.group(0)).group(0)[:80], "|", " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m.group(2))).split())[:110])
        for m in list(re.finditer(r"(?i)cor(?:\s|&nbsp;)+lit|class=\"[^\"]*cor-|>\s*cor\s*:", t))[:3]: print("    cor:", " ".join(re.sub(r"<[^>]+>", " ", html.unescape(t[m.start():m.start() + 260])).split())[:120])
    except Exception as e: print("==", u, "ERRO", str(e)[:120])
