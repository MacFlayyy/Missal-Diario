# Análise completa

Tudo o que dá para conferir no site, além do que os robôs já conferem sozinhos todo dia. É o que rodar quando o dono pedir
"analise tudo", "procure erros" ou "teste mais fundo". **Tudo, e não só a parte que parece suspeita.** Nada aqui publica nem muda o site.

## Como rodar

- **No GitHub (o jeito normal, cerca de 2 horas):** Actions → *Análise completa (a pedido)* → *Run workflow*. O resultado de todas as partes
  fica no trabalho "resultado", no resumo da execução. Ela termina verde mesmo quando acha problema, para não mandar aviso ao celular do dono.
- **Um grupo só, aqui ou lá:** `bash analise/rodar.sh GRUPO [parte/total]` (`SEM_INSTALAR=1` não instala nada; `MOTORES=chromium` para quando só ele existe; `ORIGEM=http://…/` para outro endereço).

Cada análise escreve linhas `PROBLEMA: …` ou `PONTO CEGO: …` e termina com `FIM nome: n problema(s)`.
**Se faltar o `FIM`, ela não terminou, e isso também precisa ser dito.**

## Como ler

1. Cada `PROBLEMA` é investigado até o fim: é defeito do site, do teste ou do navegador de teste? Na dúvida, repetir numa página de dez linhas.
2. O que for do site: consertar, criar um teste que reprove sem o conserto, rodar o robô inteiro numa cópia, publicar e conferir no ar.
3. O que for do teste: consertar o teste, para o próximo resultado sair limpo.
4. No fim, contar o que foi conferido, o que **não** foi, e os próprios erros. Nunca dizer que "não tem mais erro".

## Os grupos

| Grupo | Pergunta que responde |
|---|---|
| `codigo` | Algum pacote com falha de segurança conhecida, senha no histórico, robô mal escrito? Domínio, HTTPS e redirecionamentos certos? O calendário, refeito do zero (2026 a 2066) e comparado com a liturgia diária de fora, é o mesmo? |
| `regras` | Acessibilidade em todas as telas, contraste medido na foto da tela, HTML válido, nada que falte em celular antigo, notas do Google |
| `textos` | Português de tudo o que se lê; toda celebração possível em toda largura de tela e na imagem |
| `navegadores` | Chrome, Firefox e Safari, nas versões mais novas, mostram o mesmo? Temas e cores? E com o servidor fora do ar? |
| `auditorias` | O retrato e as cinco auditorias do dia a dia, nos motores mais novos (as diárias usam uma versão fixa) |
| `uso` | Outros fusos e idiomas, horas de uso, dados estragados, armazenamento cheio, relógio errado, botões sem internet |
| `toques` | Milhares de toques, teclas, voltar, girar a tela e recarregar, ao acaso |
| `antigas` | Quem tem salva qualquer versão já publicada recebe a de hoje? |
| `porteiro` | Dado estragado de propósito consegue ser publicado? E o contrário: tudo o que o leitor pode aceitar num folheto passa, ou algum folheto certo ficaria de fora? |
| `folhetos` | Todos os folhetos reais do último ano, lidos de novo; milhares de leituras ruins ao acaso; e cada nome, subtítulo, aclamação e saudação do Missal cortado em cada palavra: alguma parte errada sai como "Conferido no folheto"? |
| `futuro` | O robô e a página, um dia depois do outro, nos próximos doze meses, com folhetos inventados; a meia-noite no meio da execução; e alguns dias de anos distantes (2028 a 2100). **Rodar sempre que mudar um teste dos robôs:** teste que depende do dia para as publicações quando o dia chega (aconteceu em 23/12/2026, antes de publicar) |
| `robos` | Estragar o código dos robôs, um ponto de cada vez (mais de 3 mil): os testes percebem? |
| `mutacao` | Estragar o JavaScript da página, um ponto de cada vez (mais de 5 mil): o retrato e as auditorias percebem? |

Só à mão, porque é para olhar: `node analise/folha_de_fotos.cjs /tmp/fotos 41 inicio` (cada um dos próximos dias) e
`node analise/antes_e_depois.cjs PASTA_ANTES PASTA_DEPOIS` (tudo o que mudou na tela entre duas versões; usar em todo conserto de página).

## O retrato

`scripts/retrato-audit.cjs` usa o site com dias de exemplo, sempre os mesmos, e anota tudo: cada palavra, cor e botão da tela, o que o
leitor de tela lê, o texto copiado, os avisos e quanto tempo ficam, os links, a recarga automática e cada traço da imagem. Compara com
`scripts/retrato/esperado.txt`, que foi lido e conferido. As outras auditorias dizem se algo está errado; o retrato diz se **qualquer coisa mudou**.
Roda sozinho quando a página muda. Não pode depender da velocidade da máquina: o relógio da página é de mentira e as esperas são por algo que acontece, nunca por um tempo certo.
Para conferir isso depois de mexer nele, rodar seis de uma vez. Mudança de propósito: `node scripts/retrato-audit.cjs --gravar` e **ler a diferença** (`git diff scripts/retrato`):
só pode ter mudado o que era para mudar.

Os robôs têm o deles, `scripts/retrato_robos.py`: folhetos inventados (completos, pela metade, mal lidos, com página errada), um site da arquidiocese de mentira
(aberto, fechado, fora do ar, com arquivo trocado), devoções, consertos e status, com o relógio parado, comparados com `scripts/retrato/robos_esperado.txt`. Roda junto com os testes. Mudança de propósito: `--gravar` e ler a diferença.

A cópia salva no aparelho (`sw.js`) tem um teste só dela, `scripts/test_sw.cjs`, sem navegador e com o relógio na mão: roda em menos de um segundo, em toda publicação.

## O que já se sabe (não é defeito)

- **5/6/2027 e outros anos:** Imaculado Coração de Maria no mesmo dia de outra memória obrigatória: as duas ficam facultativas. **17/7:** o Beato Inácio de Azevedo é memória facultativa no Missal (p. 84 e 751).
- **24/6/2038:** São João Batista em Corpus Christi; o site passa para 23/6, como a Igreja fez em 2022.
- **`PONTO CEGO`** pode ser trecho que não faz diferença (nome de fonte, tempo de animação, proteção dupla). O que importa é o que mudaria a tela, uma página ou um aviso:
  esse ganha um teste. O que foi lido e não faz diferença entra em `pontos_conhecidos.txt` (o código entre colchetes no fim da linha) e não sai de novo; assim, cada
  análise só mostra os pontos **novos**.
- **WebKit do Linux:** cai ao recarregar com uma janela aberta e quando o servidor corta a conexão, até numa página de dez linhas. Safari de verdade não foi testado: tudo aqui é simulado.
- **Chave Pix e código da Cloudflare** aparecem como "senha" no histórico; os dois são públicos.
- **O desenho antigo**, que ninguém vê, ainda está no `index.html`. Ele fica de fora do grupo `mutacao` (os trechos estão em `DESENHO_ANTIGO`, em `mutantes_pagina.cjs`); quando for apagado, a lista sai junto.

## O que depende do livro

O PDF do Missal tem direitos autorais e não vem para cá. As conferências contra o texto (página, título, saudações, bênçãos) são feitas à parte, com o arquivo do dono.
