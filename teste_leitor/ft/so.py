"""Extrai do behavior-audit só uma das partes. Uso: so.py COPIA funcao SAIDA"""
import re,sys
cp,fn,out=sys.argv[1:4]
s=open('/home/claude/missal-diario/scripts/behavior-audit.cjs',encoding='utf-8').read()
i=s.index("  const engines = onlyChromium"); j=s.index("  console.log(`COMPORTAMENTO_FIM")
s=s[:i]+f"  await {fn}({'chromium, \"Chromium\"' if fn in ('phoneZoom','tools') else ''});\n"+s[j:]
open(f'{cp}/scripts/{out}','w',encoding='utf-8').write(s)
