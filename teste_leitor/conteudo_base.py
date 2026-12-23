import re,unicodedata,zlib,json,base64
def palavras(t):
    t=re.sub(r'(?<=[^\W\d_])[-\xad]\s*\n\s*','',t); t=''.join(c for c in unicodedata.normalize('NFD',t) if unicodedata.category(c)!='Mn').lower()
    return re.findall(r'[a-z]+',t)
def dig(t):
    w=palavras(t); return {zlib.crc32(' '.join(w[i:i+4]).encode())&0xFFFFFF for i in range(len(w)-3) if len(''.join(w[i:i+4]))>=12}
D={}
for n,b in json.load(open("teste_leitor/digitais.json")).items():
    r=base64.b85decode(b); D[int(n)]={int.from_bytes(r[i:i+3],'big') for i in range(0,len(r),3)}
nums=lambda s:[int(x) for x in re.findall(r'\d{2,4}',str(s))]
