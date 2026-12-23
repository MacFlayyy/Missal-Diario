#!/usr/bin/env bash
# Endereço do site visto de fora: DNS, HTTPS, redirecionamentos, compressão e página não encontrada.
D=missaldiario.com.br
echo "== DNS"; for t in A AAAA NS CAA MX TXT; do echo "$t: $(dig +short $D $t | tr '\n' ' ')"; done; echo "www: $(dig +short www.$D CNAME) $(dig +short www.$D A | tr '\n' ' ')"; echo "DNSSEC: $(dig +dnssec +short $D A | grep -c RRSIG) assinatura(s)"
echo "== caminhos"; for u in http://$D/ http://www.$D/ https://www.$D/ https://$D/ https://$D/index.html https://macflayyy.github.io/Missal-Diario/ https://$D/pagina-que-nao-existe https://$D/robots.txt https://$D/sitemap.xml https://$D/manifest.webmanifest https://$D/status.js; do
  printf '%-52s %s\n' "$u" "$(curl -s -o /dev/null -m 25 -w '%{http_code} HTTP/%{http_version} → %{redirect_url} %{content_type} %{time_total}s' "$u")"; done
echo "== certificado"; for h in $D www.$D; do echo | openssl s_client -servername $h -connect $h:443 2>/dev/null | openssl x509 -noout -subject -issuer -enddate -ext subjectAltName 2>/dev/null | tr '\n' ' '; echo; done
echo "== versões de segurança aceitas"; for v in tls1 tls1_1 tls1_2 tls1_3; do echo "$v: $(echo | timeout 10 openssl s_client -$v -servername $D -connect $D:443 2>/dev/null | grep -m1 -E 'Protocol|New, ' || echo recusada)"; done
echo "== cabeçalhos"; curl -sI -m 25 https://$D/ | tr -d '\r'; echo "== tamanho (normal / compactado)"; for f in "" data.js devocoes.js sw.js; do echo "/$f $(curl -s -m 40 https://$D/$f | wc -c) / $(curl -s -m 40 -H 'Accept-Encoding: gzip' https://$D/$f | wc -c)"; done
echo "FIM domínio"
