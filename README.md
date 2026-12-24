# Missal Diário — Paróquia São Sebastião

Site preparado para funcionar sem atualização manual.

## O que ele faz

- abre automaticamente na data atual (fuso de Brasília);
- guarda os últimos 400 dias (e de 30/09 a 31/12/2026) e gera novas datas automaticamente, com 40 dias de antecedência;
- usa o Missal Romano CNBB 2023 como base das páginas;
- mantém marcações futuras como **sugestão** quando ainda não há folheto oficial;
- prepara e confere o dia seguinte às 18h, 21h, 22h, 22h20, 22h40, 23h, 23h20 e 23h40, e confere de novo o dia já publicado às 04h, 04h30, 04h50, 05h, 05h10, 05h30 e 06h (horário de Brasília); o GitHub pode atrasar o início real;
- quando encontra um novo PDF de **O Povo de Deus**, tenta identificar Saudação, Ato Penitencial, Prefácio, Oração Eucarística, aclamação e presença de bênção solene; a página do formulário não é declarada confirmada se não tiver correspondência verificável no folheto;
- só grava alterações quando encontrou informação nova.

## Design v3 (novembro de 2026)

- **Tela inicial**: cabeçalho vinho com a semana (o destaque desliza até o dia tocado), fitinha na cor litúrgica do dia, as cinco páginas no topo e uma lista resumida das fitas. A observação litúrgica fica no fim, antes do rodapé com os contatos.
- **Modo Celebração**: é uma aba; mostra todos os textos de cada fita. Só o botão Celebração abre o modo; tocar num dos cinco números do topo leva até a fita na lista.
- **Barra inferior de vidro** (celular): Celebração, Calendário, **Início** (centro), Folheto e Mais. No computador, o cabeçalho vira um painel fixo à esquerda com os mesmos comandos.
- **Etiqueta da Missa do dia**: "Própria do dia", "Missa do domingo da semana" (dias de semana do Tempo Comum sem santo) ou "Conferido no folheto".
- **Modo escuro**: fundo preto, cabeçalho vinho e números brancos em negrito.
- **Imagem gerada** no mesmo visual, com as cinco páginas e o resumo das fitas.
- A "Preparação rápida" foi retirada: a tela inicial já mostra as páginas na ordem da Missa.
- A camada nova (`design-v3` em `index.html`) só desenha a tela: dados, liberação diária à meia-noite, folheto, cópia e calendário perpétuo continuam nas rotinas de antes. As auditorias em `scripts/*.cjs` conferem essa tela; `AUDIT_CHROMIUM_ONLY=1` e `AUDIT_ORIGIN=http://127.0.0.1:8765/` permitem rodá-las localmente antes de publicar.

## Rede de verificação automática (novembro de 2026)

Nada é publicado sem passar por todas estas conferências; as auditorias de navegador também rodam todo dia às 00h20 (com segunda chance às 01h40) e às 06h30.

- **`scripts/check_quality.py`** (toda publicação, diária e de código): dia da semana × data, ordem das fitas, resumo × páginas, cor × código, textos quebrados; de hoje em diante cada dia precisa bater com o calendário litúrgico, salvo partes conferidas no folheto; um único `<main>`, ids únicos e referências ARIA válidas.
- **`scripts/lint/lint_code.py`** (toda publicação de código): ESLint nos scripts da página e no Service Worker, Stylelint no CSS e pyflakes nos scripts Python.
- **`scripts/behavior-audit.cjs`** (Chromium e WebKit): todos os dias abrem sem erro no celular e no computador, a página não pula ao abrir, a primeira visita não recarrega, funciona offline e a virada da meia-noite (inclusive sábado → domingo e página aberta desde a véspera).
- **`scripts/test_special_days.py`** (toda publicação, dentro de `test_regressions.py`): passa todas as regras da publicação em dez anos inteiros (2027 a 2036), nos dias especiais (Cinzas, Ramos, Tríduo, 24/12, 1º/1…) e em folhetos de teste, para que um dia futuro nunca pare o robô.
- **`scripts/test_sw.cjs`** (toda publicação, junto com o de cima): a cópia salva no aparelho (`sw.js`), sem navegador, em cada situação: internet boa, fraca, que cai no meio, servidor com erro, aparelho sem espaço, armazenamento bloqueado e versão antiga guardada.
- **`scripts/check_folheto_completo.py`** (atualização diária): para todo folheto publicado, de domingo ou de dia de semana, confere se entrou por completo e se a página da Missa é a mesma do calendário. Se não, abre um aviso (issue) por dia no GitHub, que se fecha sozinho quando o problema acaba; o site continua no ar.

## Publicação

Este projeto foi preparado para GitHub Pages.

1. Crie um repositório público.
2. Envie todos estes arquivos para a branch `main`.
3. Em **Settings → Pages**, selecione **GitHub Actions** como fonte.
4. O workflow `Publicar site no GitHub Pages` publicará o endereço.
5. O workflow `Atualizar Missal Diário` gera/revisa dados, consulta folhetos e publica o site automaticamente.

Não é necessária chave de API paga.

## Observação

A leitura automática do folheto usa reconhecimento por texto. Quando o layout do PDF mudar muito, algum item pode continuar marcado como sugestão em vez de ser alterado incorretamente.

## Regra de liberação das datas

- Os dias que já passaram continuam disponíveis para consulta.
- O dia seguinte só aparece antes da hora quando já tem folheto conferido (ou, no sábado, o domingo).
- À meia-noite (horário de Brasília), o site passa sozinho para o novo dia.
- A preparação automática do dia seguinte acontece entre 21h e 23h40, e há tentativas na madrugada e de manhã como recuperação.
- A rotina atualiza `status.js` na noite anterior; o navegador só libera o dia a partir da meia-noite.
- **Se o robô atrasar ou o GitHub sair do ar**, o site não para: o dia já está em `data.js`, preparado e conferido com até 40 dias de antecedência, e aparece com um aviso de que a atualização de hoje ainda não chegou. O mesmo vale para o aparelho sem internet.
- A seta para a direita fica desativada quando o usuário já está na data mais recente liberada.

## Revisão automática e tentativas de publicação

A rotina tenta corrigir inconsistências estruturais comuns, mas bloqueia erros que impedem uma publicação responsável e distingue páginas ainda não conferidas.

A ordem é:

1. procura e aplica o folheto oficial quando disponível;
2. revisa os dados litúrgicos cadastrados;
3. corrige automaticamente inconsistências de Saudação, Ato Penitencial, Prefácio, Oração Eucarística, aclamação, bênção e separação rápida;
4. preserva páginas e informações válidas já cadastradas no Missal;
5. quando uma escolha é discricionária, mantém a marcação **sugestão**;
6. atualiza `status.js`, libera o novo dia e publica a versão corrigida.

A automação evita inventar uma página específica da Missa do dia: as páginas da Fita 2 vêm do cadastro de 2026 e, nos outros anos, do índice do Missal em `missal-calendar-index.json`.

## Nomenclatura dos Ritos Iniciais

O site mantém o mesmo padrão usado na separação manual:

- `Saudação A`, `Saudação B`, `Saudação C` etc., sem exibir “Fórmula A”;
- `Ato Penitencial — Primeira fórmula, 1ª/2ª/3ª opção`;
- `Ato Penitencial — Segunda fórmula, 1ª/2ª/3ª opção`;
- `Ato Penitencial — Terceira fórmula, 1ª/2ª/3ª opção`.

As sugestões continuam identificadas como `(sugestão)`.

## Cadastro e liberação diária

O calendário de 2026 permanece guardado como histórico. **Não é necessário cadastrar nenhum ano:** `scripts/liturgical_calendar.py` calcula a liturgia de qualquer dia (calendário litúrgico perpétuo do Brasil) e busca as páginas em `missal-calendar-index.json`.

Execuções na noite anterior preparam os dados e o status, enquanto o navegador impede a liberação do novo dia antes da meia-noite de Brasília. A pontualidade do início dos trabalhos agendados pelo GitHub Actions não é garantida; a preparação antecipada reduz o risco.



## Regra de responsividade

Toda alteração visual, estrutural ou de navegação feita no site deve ser aplicada e conferida também na versão mobile. Nenhuma melhoria deve ser considerada concluída apenas no layout de computador.

Ao alterar o site:
- manter o comportamento e a identidade visual consistentes entre desktop e celular;
- ajustar tamanhos, espaçamentos, quebras de linha, botões, cartões e animações para telas menores;
- verificar se nenhum texto, número, botão ou elemento fica cortado, sobreposto ou fora da tela no mobile;
- preservar boa legibilidade e facilidade de toque no celular.


## Entrega após alterações

Sempre que houver qualquer alteração no site:
- enviar ao usuário o link público do GitHub Pages;
- gerar e enviar também uma cópia HTML atualizada e autossuficiente para abrir diretamente no ChatGPT;
- manter essa cópia coerente com a versão desktop e mobile publicada.


## Regra permanente: site, mobile e app sempre juntos

Toda alteração futura deve ser tratada como uma única entrega para **site + versão desktop + versão mobile + app/PWA instalado**.

Após qualquer modificação:
- publicar a alteração no GitHub Pages;
- conferir a responsividade no mobile;
- garantir que o app/PWA instalado busque a versão mais recente quando estiver online;
- preservar o funcionamento offline usando a última versão válida em cache;
- atualizar o mecanismo de cache/service worker quando necessário;
- só considerar a alteração concluída depois que a versão publicada estiver disponível.

## Ritos Iniciais

As sugestões mostram somente a frase da Saudação Inicial e a introdução do Ato Penitencial, sem diálogos, respostas da assembleia nem o restante do rito. Quando o PDF do folheto permite leitura verificada, guarda apenas as respectivas frases iniciais; caso contrário, mantém a sugestão e o acesso ao folheto.

- A rotina de folhetos busca também anexos oficiais pelo catálogo público do WordPress e tenta reler os PDFs oficiais conhecidos que ainda não tenham os dois ritos transcritos. Somente marca os ritos como confirmados quando ambos foram extraídos com seus limites de seção reconhecidos.

## Fonte oficial x sugestões

- **Havendo folheto**: cada indicação confirmada do PDF *O Povo de Deus* permanece como oficial. Cada parte **omitida ou não identificada** no folheto recebe uma **sugestão identificada**, com referência de página e título para preparar o Missal.
- **Sem folheto**: mantém sugestões claramente identificadas, sem fingir que são escolhas oficiais.
- **Bênção Solene**: quando o folheto não indica, sugerir uma bênção adequada ao tempo/celebração. Nos domingos do Tempo Comum: *Tempo Comum VI*, p.585. Em celebrações marianas: *Bem-aventurada Virgem Maria*, p.585. A seta da separação rápida inclui a página sugerida.
- **Aclamação da Oração Eucarística**: quando o folheto indica a Oração Eucarística, mas não indica a aclamação, somente a aclamação fica como sugestão. A Oração Eucarística continua identificada como escolha oficial.
- O botão extra de abrir PDF dentro dos Ritos Iniciais permanece removido; a função geral **Folheto** continua disponível.

## Auditoria técnica de 14/10/2026

- A rotina diária gera datas sob demanda; não existe exigência de pré-cadastro anual, mas a identificação das **páginas** do Missal continua condicionada a uma referência conferível.
- Nenhuma fonte externa é consultada para a liturgia do dia: celebração, grau, cor e páginas vêm do calendário perpétuo e do índice do Missal.
- Fitas cuja escolha não consta do folheto recebem **sugestão**, nunca rótulo de indicação oficial. A Fita 2 só é confirmada como página oficial se o código encontrar o mesmo número referenciado no PDF; caso contrário, mostra a necessidade de conferência.
- O Service Worker armazena no máximo uma cópia por arquivo essencial, independentemente dos parâmetros usados na URL, e ignora PDFs e outros recursos externos.
- O texto copiado não contém identificadores técnicos internos. O site ganhou foco visível e legendas maiores no menu mobile.
- A publicação do dia à meia-noite depende do agendamento GitHub Actions na noite anterior; atrasos externos não podem ser eliminados por software. Há várias execuções programadas de recuperação.
- As auditorias com Playwright verificam dimensões de tela Android, WebKit (motor do Safari), desktop e tablet; **emulação não substitui testes em aparelhos físicos**.


## Controles adicionais de publicação, responsividade e exportação

- O workflow comum de GitHub Pages recalcula um token de versão baseado no conteúdo, atualiza o Service Worker e gera uma cópia autossuficiente antes do deploy.
- Após o deploy, `scripts/check_publication.py` compara a **data** e o **token de versão** entre os arquivos locais e a página pública. Um HTTP 200 isolado não basta para considerar a publicação concluída.
- A auditoria visual mobile roda após modificações relevantes no site; a auditoria completa percorre também tablet, desktop, calendário, modo celebração, cópia, criação de PNG, folheto direto e comportamento offline do PWA.
- Em larguras de até 950 px, o calendário funciona como painel central com altura limitada e rolagem interna, inclusive com o aparelho deitado.
- A exportação em imagem e a lista de fitas do design v3 distinguem escolha sugerida, página ainda não conferida e página não indicada.
- O status `requires-missal-page-check` significa que a data foi cadastrada, mas uma ou mais páginas do Missal precisam de referência externa. **Não é confirmação litúrgica completa.**
- Nenhuma execução agendada do GitHub Actions tem garantia de começar exatamente no minuto configurado. Preparar o dia na noite anterior, com várias tentativas, reduz o risco de atraso, mas não elimina o risco de falha na plataforma.
- Não há fonte online confiável de correspondência completa de **todas as páginas** da edição CNBB 2023 do Missal para cada celebração futura. Na ausência de correspondência verificada, o site informa **Página a conferir** em vez de inventar uma referência.
- O HTML público autossuficiente é acessível pelo arquivo `Missal-Diario-Standalone.html` no próprio GitHub Pages.


## Referência do Missal Romano 2023 enviada ao ChatGPT

O exemplar integral do **Missal Romano, terceira edição típica em português (CNBB, 1ª impressão 2023)** enviado pelo responsável foi inspecionado nesta auditoria: **1.270 páginas**. Identificação do arquivo por SHA-256: `2ca10b5555dfb02f636cdd7db815ae198539c9a0b506ab9cdfc85670ea951a62`.

- O documento integral **não está anexado a este repositório público**: trata-se de livro protegido por direitos autorais e sua publicação integral não deve ocorrer sem a permissão do titular. O repositório armazena apenas metadados bibliográficos e as referências necessárias no `missal-reference-index.json`.
- O verificador `scripts/check_missal_references.py` roda em toda publicação do GitHub Pages e em cada atualização diária. Compara os números de páginas com o índice verificado e com o tipo de fita; bloqueia números fora do índice, seções incompatíveis e separações rápidas divergentes.
- A conferência do PDF completo pode ser repetida localmente com `MISSAL_ROMANO_PDF=/caminho/para/arquivo.pdf python scripts/check_missal_references.py`. O script confere a integridade criptográfica SHA-256 sem enviar o conteúdo do arquivo para o site.
- **Duas correções decorrentes de exame direto do PDF:** o prefácio próprio da Dedicação da Basílica do Latrão inicia na **p. 852** (não 851); o da Imaculada Conceição inicia na **p. 873** (não 872).
- O índice atual cobre páginas usadas nos dados cadastrados e não substitui identificação litúrgica completa para qualquer data futura. Para páginas novas não identificadas, usar **Página a conferir** em vez de apresentar uma referência sem base confirmada.

## Melhorias de interação (outubro de 2026)

- Os cartões da imagem de compartilhamento calculam a altura do título antes de iniciar as descrições, evitando sobreposição em títulos de duas ou mais linhas.
- No calendário mobile, o foco passa ao comando interno de fechar, com retorno ao seletor de data, controle da tecla Escape e navegação Tab dentro da janela.
- A tela inicial exibe os dados principais sem transição que os deixe invisíveis no primeiro instante do Safari.
- Em páginas com quatro alternativas (como o Natal), a separação rápida mobile apresenta os quatro números organizados em uma grade 2×2, preservando os valores.
- A Missa de **24/12** requer escolha explícita entre manhã, Vigília e visão geral; o sistema não escolhe automaticamente com base no horário das 12h.

## Correções de 15/10/2026 — rastreabilidade, telas e PWA

- **Escolha de 24 de dezembro:** visão geral fica selecionada por padrão, inclusive após 12h; Missa da manhã e Vigília só alteram páginas, título e cor quando o usuário escolhe explicitamente.
- **Ciclo sem indicação:** quando o cadastro apresenta `—`, o site informa "Não se aplica" e rotula o campo de modo neutro.
- **Controles mobile:** botões de navegação, calendário, ações e seleção do Natal ganharam alvos de toque de pelo menos 44 px quando compatível com o espaço.
- **Índice litúrgico por data:** `missal-date-formulary-map.json` associa as 93 datas cadastradas às páginas específicas dos formulários do Missal, usando o exemplar CNBB 2023 conferido. `scripts/check_missal_references.py` impede que páginas sejam trocadas por outra da mesma seção em datas indexadas, e registra alerta para datas futuras sem correspondência conferida.
- **PDF original:** o arquivo completo não foi distribuído no repositório público porque seria necessário verificar autorização de redistribuição. A cópia do responsável continua disponível em sua Biblioteca pessoal do ChatGPT; o identificador SHA-256 presente nos metadados assegura que a referência é a edição verificada. O GitHub Actions não possui acesso automático a arquivos particulares da Biblioteca e não reabre esse PDF a cada publicação.
- **Folhetos novos:** o mesmo workflow passa a consultar também às 11h, 16h e 20h (horário de Brasília). O GitHub pode iniciar o agendamento com atraso.
- **Ícones PWA:** os PNGs 180, 192 e 512 px são gerados do SVG do projeto antes da publicação; o manifesto apresenta opções PNG/SVG e o ícone Apple usa PNG. A verificação do deploy também confirma os três PNGs públicos.
- **Regressões:** `full-site-audit.cjs` inclui simulação dos horários de 24/12, confirmação do botão selecionado, cor e páginas das opções.

Estas verificações aumentam a segurança, mas não garantem acerto litúrgico absoluto: escolhas pontuais do folheto, páginas novas e celebrações alternativas ainda exigem referência oficial independente. Na ausência de página confirmada, a interface deve informar **Página a conferir**, não inventar numeração.

## Correções concluídas após auditoria de 15/10/2026

- **Bênçãos opcionais do Missal Romano 2023, conferidas no PDF original**: 28/10 (Santos Simão e Judas, p. 586 conforme formulário p. 840), 02/11 (Fiéis Defuntos, p. 588 conforme formulários p. 846–848), 30/11 (Santo André, p. 586 conforme formulário p. 866), 12/12 (Nossa Senhora de Guadalupe, p. 585 conforme formulário p. 876). As quatro permanecem sugestões quando não existir folheto oficial. **Prioridade do folheto preservada.**
- **Referência independente**: `missal-rubrics-verified.json` guarda apenas metadados das remissões próprias do livro, sem reproduzir o texto da obra; `scripts/check_missal_references.py` passa a impedir que alterações futuras troquem essas bênçãos por outra página válida, salvo indicação diferente no folheto oficial.
- **Teclado e leitor de telas**: o menu Mais é diálogo semântico, com navegação circular por Tab/Shift+Tab, foco devolvido ao botão original no fechamento e Escape funcionando.
- **Marcação rápida responsiva**: as cinco fitas permanecem centralizadas em cinco colunas, com fonte mínima melhorada e coluna maior em datas com quatro alternativas. O layout é verificado em tamanhos Android e iPhone.
- **Marcos de página e SEO**: `<main>` e `<footer>` semânticos, descrição, canonical e Open Graph. O site está em `https://missaldiario.com.br/`, onde `robots.txt` e `sitemap.xml` ficam na raiz e valem para a busca.
- **Desempenho**: a imagem original da paróquia saiu do HTML principal (menos cerca de 190 KB de código Base64) e agora é `brand-logo.png` com cache separado pelo service worker. O arquivo HTML autossuficiente ainda inclui a logomarca para funcionar localmente e no chat.
- **PWA offline**: logo e ícones PNG de instalação passam a integrar o cache. Os testes verificam carregamento da versão pública e funcionamento offline.
- **Transparência de atualização**: o rodapé identifica o horário exibido como o momento da **preparação inicial do dia**, não como a hora da última verificação ou como garantia de publicação exatamente à meia-noite.

**Limitações remanescentes**: o workflow do GitHub não pode abrir diretamente o PDF privado guardado na Biblioteca do ChatGPT e o GitHub Actions não garante início pontual dos crons. O índice confirmado pelo PDF reduz divergências das datas cobertas, mas a confirmação de novos dias e orientações específicas requer consulta à edição de 2023 ou ao folheto apropriado. O site público não distribui o livro integral por direitos autorais.

## Revisão litúrgica e acessibilidade de 15/10/2026

- **Advento 2026:** o calendário do dia 30/11 (festa de Santo André) mantém o tempo litúrgico Advento e cor própria da festa. O verificador calcula os quatro domingos do Advento para conferir o tempo de todas as datas cadastradas.
- **Natal:** a Missa da Vigília (p. 126) pertence à tarde de 24/12 e foi removida das alternativas da data civil 25/12. No dia 25 permanecem Noite (p. 128), Aurora (p. 130) e Dia (p. 132).
- **Fiéis Defuntos:** a Fita 2 apresenta os três formulários facultativos (p. 846, 847 e 848) conforme o Missal CNBB 2023. A sugestão de bênção própria na p. 588 continua.
- **Conferência editorial:** a associação entre páginas e datas é verificada por regras específicas adicionais; datas futuras ainda podem exigir conferência individual do Missal e folheto. O PDF integral permanece privado e não é distribuído em repositório público.
- **Acessibilidade:** calendário desktop e mobile usam foco inicial e ciclo de Tab, foco restaurado na escolha do dia e anúncio discreto da mudança de celebração via `aria-live`.
- **Desempenho:** verificação de liberação à meia-noite por temporizador de transição + confirmação periódica; imagem da paróquia otimizada como WebP de qualidade 88 com PNG como fallback e versão incorporada no arquivo HTML autossuficiente.
- **CSS:** as 17 camadas contíguas de estilos foram consolidadas em uma só, preservando a ordem da cascata, para evitar diferenças visuais. Regras antigas ainda têm substituições `!important`; remoções indiscriminadas seriam arriscadas.
- **SEO:** índice principal tem `meta robots`, descrição e URL canônica. `robots.txt` e `sitemap.xml` estão na raiz do domínio `missaldiario.com.br`.
- **Visibilidade futura:** o controle no site é de interface. Como o `data.js` é público no GitHub Pages/repositório, não há sigilo técnico sobre dias ainda não liberados; isso exigiria migrar a fonte de dados para hospedagem privada.
- **Status:** `validationDetails` diferencia a conferência estrutural/numérica da consulta integral ao PDF (que não é executada automaticamente no GitHub).


## Atualizações de novembro/2026

- **Publicação sem depender do horário do GitHub:** cada execução prepara e confere HOJE e AMANHÃ; o próprio site só mostra o dia a partir da meia-noite (Brasília). Há execuções à noite (18h, 21h, 22h, 22h20, 22h40, 23h, 23h20, 23h40) além das da madrugada.
- **Rede de segurança (`scripts/daily_pipeline.sh`):** se um folheto mal lido quebrar alguma verificação, o dia é publicado pelo Missal (com todas as verificações) e uma issue avisa qual folheto ficou de fora. Se o leitor de folhetos (OCR) não puder ser instalado, os folhetos já aplicados são mantidos.
- **Leitura de folhetos tolerante a erros de OCR:** Oração Eucarística e prefácio identificados pela página; todos os 72 prefácios do Ordinário (p. 451–522) conferidos no PDF do Missal em `missal-prefaces-verified.json`.
- **Tema:** claro por padrão; escuro e automático em "Mais" / "Mais ações".
- **Calendário litúrgico perpétuo (sem cadastro anual):**
  - `scripts/liturgical_calendar.py` calcula Páscoa, tempos litúrgicos, precedências e transferências (Normas Universais do Ano Litúrgico + calendário próprio do Brasil: Epifania, Ascensão, Pedro e Paulo, Assunção e Todos os Santos no domingo etc.).
  - `missal-calendar-index.json` guarda, para cada formulário do Próprio do Tempo e dos Santos, a página, o prefácio e a bênção indicados no próprio Missal (extraídos uma única vez do PDF; somente metadados).
  - `scripts/generate_daily.py` gera os dias com 40 dias de antecedência; `check_missal_references.py` recalcula cada dia gerado e compara; `test_regressions.py` confere 2026 já revisado, casos de precedência e dez anos completos sem nenhum "?".

## Revisão completa de 22/12/2026

- **O robô pararia em 14/02/2027:** uma verificação recusava a Sexta-feira Santa (que não tem Ritos Iniciais) quando ela entrasse na janela de 40 dias. Agora todas as regras rodam antes em dez anos inteiros, e dois anos (2027 e 2028) foram simulados dia a dia, com folhetos de teste.
- **Folhetos de 2027:** o de 1º de janeiro era lido e descartado em silêncio, porque a página da Missa só era procurada no cadastro de 2026. O leitor foi refeito parte por parte e conferido com os 87 folhetos reais de novembro de 2025 a janeiro de 2027.
- **Arquivo certo:** vale a versão mais nova (`-2`, `-3`…) e só o folheto da Missa do dia (Vigília de Pentecostes, Crisma e Esplanada ficam de fora).
- **24 de dezembro:** com o folheto da Missa da Noite, a segunda opção é a **p. 128** (bênção na 129), e não a da Vigília (126); título e observação do dia dizem "Noite de Natal". Quando 24/12 cai no domingo (2028, 2034), a manhã é a do 4º Domingo do Advento.
- **Rubricas:** Cinzas sem Ato Penitencial (p. 163), Ramos (p. 216 a 225), bênção das velas em 2/2 (p. 671 a 673), Imaculada Conceição sempre em 8/12, mesmo no domingo (p. 872), Missa do dia de São João Batista na **p. 734** (a 733 é a da Vigília).
- **Dias já prontos:** `auto_fix.py` mantém todo dia sem folheto igual ao calendário atual; uma correção vale também para os 40 dias já gerados.
- **Missas votivas (Instrução Geral, n. 355 e 374 a 376):** nenhuma em 2/11, na Quaresma, de 17 a 24/12 nem na Oitava do Natal; santo que cai nesses dias tem só a coleta (comemoração), e a Missa dele não pode. Em memória obrigatória e nos dias de semana do Advento (até 16/12), do Natal (desde 2/1) e da Páscoa, só por necessidade pastoral, menos para santos que estão no Martirológio naquele dia (Santa Bárbara, Santa Gianna): esses podem. São Josemaria na p. 927 e Santo Onofre na p. 950.
- **Aba Missas votivas sempre fala de hoje:** o robô deixa em `devocoes.js` a regra de cada um dos próximos 40 dias. Antes, da meia-noite até a primeira execução da manhã (ou sem internet), "Hoje" era o dia em que o robô tinha rodado.
- **Gerar imagem:** com sinal fraco não espera as letras do site por mais de 3 segundos; se o celular recusar o compartilhamento, a imagem é baixada. `behavior-audit.cjs` toca em todos os botões de verdade e confere o QR code do Pix.
- **Sexta-feira Santa:** a fita 2 aparece como "Celebração do dia" / "Paixão" (nesse dia não há Missa).
- **Página da Missa = onde começam as orações** (antífona ou Coleta), a mesma que o folheto imprime ("p. 827-829" para Aparecida). Em 42 santos o título fica no pé da página anterior, e o índice impresso do Missal traz a do título: **não usar esse índice**. Foi o erro de 22/12/2026, corrigido no mesmo dia. `test_special_days.py` guarda a primeira página de 69 folhetos reais e os 42 santos; e o leitor avisa quando o folheto imprime qualquer página diferente, mesmo por uma só.
- **Textos dos ritos:** Saudação, Ato Penitencial e aclamação são os do Missal 2023 (p. 431 a 437 e 529), inteiros; um teste compara todos os dias.
- **Leitor de folhetos: duas pistas para tudo.** Cada indicação do folheto aparece de dois jeitos (nome e página, título e texto, aclamação e resposta do povo). Só sai como "conferida" quando os dois concordam; na dúvida, fica a sugestão do Missal e abre aviso no GitHub. Prova: os 87 folhetos reais, estragados de propósito de mais de 30 mil jeitos. O leitor antigo marcava 1.319 partes erradas como conferidas; o novo, nenhuma (só alterna entre as páginas em que o Missal imprime a mesma bênção do Natal: 131, 133 e 579). `check_damaged_leaflets` repete a prova, em ponto menor, a cada publicação.
- **Retrato do calendário:** `scripts/calendario_conferido.txt` guarda 2027 a 2030, um dia por linha. Qualquer mudança nas páginas, cores ou precedências reprova nos testes e aparece dia por dia no commit. Para gravar uma mudança conferida: `python scripts/calendar_snapshot.py --gravar`.
- **Memórias novas:** Santa Teresa de Calcutá (5/9) e São João Henrique Newman (9/10), inscritas no Calendário Romano Geral depois da impressão do Missal de 2023, aparecem no dia e na aba Missas votivas, com a página do Comum.
- **Tamanho dos dados:** o `data.js` crescia cerca de 1 MB por ano, para sempre. O robô agora guarda os últimos 400 dias (e outubro a dezembro de 2026, usados nos testes).
- **Main mudou durante uma execução do robô:** ele refaz o dia sobre a versão nova, com todas as verificações, em vez de juntar dados feitos com o código antigo. Mudança em qualquer script ou índice do Missal já dispara o robô.
- **Recarga automática sem perder o lugar:** ao sair versão nova ou mudar o dia, o site volta ao mesmo dia, tela e altura. No modo Celebração em uso, ou com calendário, menu ou folheto aberto, espera. Sem toque por 3 horas, volta para hoje.
- **Quando a página abre, mas as marcações não baixam** (internet falhou no meio): o site diz isso, mostra "Tentar de novo" e, assim que o arquivo volta a responder, reabre sozinho (uma vez só). Antes dizia "Celebração ainda não cadastrada" e que o robô não tinha conferido o dia. Se só o status ou a lista de santos e devoções não baixaram, a página não culpa mais o robô nem diz "Sem memória de santo hoje" sem saber, e se completa sozinha quando eles chegam.
- **Quando o site não consegue abrir** (navegador antigo demais, cópia salva pela metade, JavaScript desligado), aparece uma explicação e o botão "Tentar de novo", que apaga a cópia salva e baixa tudo outra vez.
- **Telas pequenas e zoom do celular:** com zoom de 150% ou 200% (tela de 260 ou 195 px) nada passa da borda; `behavior-audit.cjs` confere isso em toda publicação. Nas Missas votivas, "846 / 847 / 848" passava da borda em celulares de até 359 px.
- **Impressão:** sai sempre com as cores do tema claro, sem fita partida entre duas folhas e sem página em branco no fim.
- **Folheto que não saiu:** na véspera (a partir das 8h) de um domingo ou de um dia que sempre tem folheto (24 e 25/12, 1º/1, Cinzas, Tríduo, Corpus Christi, 12/10, 2/11), se ele não foi encontrado, abre um aviso no GitHub. Serve também para descobrir logo se a arquidiocese mudar o endereço ou o nome dos arquivos.
- **Domínio:** `check_domain.py` consulta a validade no Registro.br e abre um aviso no GitHub 45 dias antes de vencer. É a única parte que só o dono do site pode fazer (renovar).

## Conferências de 23/12/2026 (o que ainda não tinha sido verificado)

- **Calendário contra uma fonte de fora:** 2027 inteiro, dia por dia, e os domingos, solenidades, festas e memórias de 2028 a 2030, com o calendário do Brasil do GCatholic. Só duas diferenças, e nas duas vale o Missal: 17/7, Beato Inácio de Azevedo, é memória facultativa (p. 84 e 751); quando o Imaculado Coração de Maria cai em dia de outra memória obrigatória, as duas ficam facultativas (notificação de 1998).
- **Folhetos pelo conteúdo:** as frases impressas em 87 folhetos reais foram procuradas nas páginas do Missal. Saudação, Ato Penitencial, Missa, prefácio, Oração Eucarística, aclamação, bênção e cor são os que o site mostra.
- **Número impresso:** as 539 páginas citadas pelo site têm no papel o mesmo número. Os endereços de todos os folhetos e do site respondem.
- **Navegador que escurece os sites à força** ("Escurecer sites" no Chrome do Android, modo escuro do Samsung Internet): o branco virava preto, e no Natal a fitinha aparecia preta. O branco litúrgico agora é pintado como desenho (SVG), que esses navegadores não alteram; quem não escolheu tema vê o modo escuro do próprio site, e quem escolheu "Claro" continua no claro.
- **Alto contraste do Windows:** as cores litúrgicas sumiam; agora ficam, e botões e dia escolhido têm contorno.
- **Dentro do Instagram, do Facebook e parecidos:** o navegador embutido costuma recusar downloads e não instala o site. "Gerar imagem" e "Instalar app" agora dizem para abrir no navegador do celular. No iPhone, a explicação de como instalar já fala do botão •••, onde o Safari do iOS 26 escondeu o Compartilhar.
- **"Reduzir movimento" ligado no aparelho:** a página aparecia por partes, de cima para baixo, porque uma regra dava uma transição mínima a tudo. Agora aparece de uma vez.
- **Endereço errado:** `404.html` mostra "Página não encontrada" em português, com o botão para o Missal de hoje. Todos os caminhos dela partem da raiz (`/`).
- **Quem instalou pelo endereço antigo (github.io, até 17/11/2026):** com internet, o ícone abre o site novo. Sem internet, abre a cópia de novembro, e isso não dá para corrigir daqui: é preciso apagar o ícone e instalar de novo pelo `missaldiario.com.br`.
- **Servidor com problema, com o site já salvo no aparelho:** uma página de erro do GitHub (404, 500, 503) tomava o lugar do site, e um celular sem espaço ficava preso na versão antiga. Agora vale a cópia salva, e a versão nova entra mesmo sem espaço para guardar (`sw.js`).
- **Celular deitado:** a barra de baixo escondia o botão "Noite de Natal" em 24/12, e "Celebração" e "Calendário" sumiam sobre o vinho (contraste 2,4). O painel ganhou espaço no fim e, em tela baixa, o vidro da barra é mais cheio.
- **24/12:** na "Visão geral", a etiqueta diz de qual Missa é o folheto ("Conferido no folheto (Missa da Noite)"); na "Missa da manhã", nada manda conferir um folheto que não é o dela, e só aparecem as linhas da Missa escolhida. Em 25/12 e em Finados, a etiqueta traz a página que está no folheto.
- **Instalar app:** se o Android recusa a janela de instalação, aparece a explicação de como fazer pelo menu.
- **Voltar do folheto no iPhone:** em iPhones com iOS 13 a 15, o Safari pode parar de avisar os quadros da tela (`requestAnimationFrame`) quando a pessoa volta de outro site, como o PDF do folheto. O calendário não abria (e o fundo ficava preso), e o dia tocado não aparecia. Agora o site segue sem esse aviso.
- **App instalado no iPhone e no iPad:** o relógio e a bateria, sempre brancos, ficavam por cima dos cartões claros ao rolar a página, e por cima da fitinha nos dias de cor branca. Agora uma faixa vinho fica atrás deles, e a fitinha começa abaixo.
- **iPhone deitado:** o Safari aumentava parte das letras por conta própria; a janela do calendário, medida com a barra do navegador escondida, podia ficar com o X para fora da tela; e a câmera cobria a primeira coluna. Corrigidos. Também não há mais risco de o iPhone transformar números (páginas, chave Pix) em link de telefone.
- **iPhone antigo (iOS 13 a 14.4):** esse Safari não separa com `gap` os itens em linha, e textos, ícones e botões saíam colados. O site percebe isso e usa margens (`.v3-semgap`); tudo fica no mesmo lugar.
- **Impressão:** a folha saía sem a data (a faixa da semana não é impressa), com a fitinha em cima do nome da celebração e uma segunda folha só com o Pix. Agora a data vem por extenso e as marcações do dia cabem em uma folha (duas ou três no modo Celebração).
- **Toques rápidos:** com o celular lento, tocar em "Celebração" e logo em "Início" terminava na Celebração; e fechar uma janela abrindo outra no mesmo instante fazia o "voltar" do celular sair do site com ela aberta.

## Análise completa, a pedido (23/12/2026)

`analise/` guarda tudo o que serve para procurar defeitos além do que os robôs conferem sozinhos todo dia: pacotes e código, domínio, calendário refeito do zero e comparado com a liturgia diária de fora, folhetos reais relidos e estragados de propósito, robô e página nos próximos doze meses, aparelhos antigos, três navegadores, toques ao acaso e "os testes percebem quando algo quebra?". Rodar em **Actions → Análise completa (a pedido) → Run workflow**; o que cada parte faz, e como ler o resultado, está em `analise/LEIA-ME.md`. Não publica nem muda nada.

O que ela achou na primeira vez, e foi consertado:

- **Pacotes dos robôs com falhas de segurança conhecidas** (o que abre os PDFs tinha mais de cem; um PDF estragado podia travar o robô): `requirements.txt` e as auditorias usam as versões novas. Os folhetos reais do último ano, lidos com as antigas e com as novas, dão o mesmo texto, letra por letra.
- **Leitor de folhetos, uma pista só nunca basta:** em leituras muito ruins, quatro casos ainda saíam como "Conferido no folheto" sem certeza (bênção citada sem número nem texto legíveis; Oração Eucarística só com a página; prefácio com o subtítulo contra o número; "Mistério da fé" cortado no meio). Agora ficam como sugestão.
- **Folheto sem internet:** explica, em vez de abrir a tela de erro do navegador; o segundo toque tenta assim mesmo.
- **Textos:** toda observação termina com ponto, e "Própria desta celebração" e "À escolha" começam com maiúscula, como os outros.
- **Conferências novas antes de publicar:** título de cada fita, tipo de cada campo, endereço do folheto e a lista das Missas votivas, conferida no Missal, que não pode mudar sem querer. As cores da imagem gerada são comparadas com as da tela.
- **HTML:** endereços repetidos na lista das votivas, título dentro de `<span>` e estilo fora do `<head>`.
- **Robô atrasado um dia:** o domingo com folheto já aplicado sumia da semana à meia-noite e só voltava quando o robô passava; agora continua, como os outros dias adiantados.
- **Marcações que não baixam:** a página parava de tentar depois de um minuto; agora continua, até uma vez por minuto, e reabre sozinha quando elas respondem.
- **Antes de publicar:** sinal de código (`<`, `>`) no meio de um texto, aclamação que não existe no Missal, resposta que não combina com ela e fita sem explicação nenhuma não passam.
- **Copiar:** o "Dia do Santo(a)" do texto copiado traz também as devoções do dia, como a tela (4/12: São João Damasceno; Santa Bárbara). Antes, quem colava no WhatsApp recebia só o santo do calendário.
- **Barra de baixo:** ao passar por cima do cartão do Pix, os nomes dos botões quase sumiam, no tema claro (vinho atrás) e no escuro (QR code claro atrás). O vidro ficou um pouco mais cheio; no resto da página, a aparência é a mesma. No tema escuro, os dias da semana também ficaram mais claros.
- **Folheto com o título de uma Oração Eucarística e a página de outra** (aconteceu em 21/6/2026: "IV", p. 564, que é a V): a frase própria da V, ao lado do título, também conta. E "Mistério da fé" no fim da linha, sem o ponto, não vale mais sozinho: pode ser "Mistério da fé e do amor!" cortado.
- **24/12 com o folheto só da manhã** (ou com o nome do arquivo sem "Natal"): o dia continua com as duas Missas lado a lado; de qual delas é o folheto, dizem o nome do arquivo, as páginas e o título, juntos (um 128 lido como 126, sozinho, não troca a Noite pela Vigília). No domingo, a da manhã é a do 4º Domingo do Advento.
- **Prefácio com o subtítulo cortado na leitura:** "Tempo Comum I — O mistério…" saía como "Conferido no folheto: Páscoa I — O mistério pascal". Um pedaço que vários prefácios têm agora vale pouco sozinho; com o nome e o número ao lado, o certo ganha. Todos os prefácios, Orações, aclamações e ritos foram cortados em cada palavra, e cada algarismo de 90 folhetos inteiros foi trocado, um por vez (75 mil textos): nenhuma parte sai errada como conferida, e mais textos são reconhecidos do que antes.
- **Dias com folheto (domingos e solenidades), antes de publicar:** a conferência final só olhava a cor, o tempo e a linha do título; uma página de Missa de outro dia, ou o santo de outro dia, passaria. Agora nome, grau, santo, observação e Missa têm de ser os do calendário, e cada página tem de combinar com o título no Missal. O corretor conserta sem jogar o folheto fora, e uma correção no calendário chega também ao dia com folheto já aplicado.
- **Bênção no domingo de Páscoa, na Vigília e no 2º Domingo:** com o número ilegível, a do Tempo Pascal (p. 581) saía como a do formulário (p. 314), que é outra. Agora o texto decide qual é a bênção, e o número, em qual das páginas que a trazem.
- **Bênção que não deu para ler:** o site dizia "O folheto não indica bênção solene específica" mesmo quando o folheto indicava uma e a leitura tinha falhado. Agora diz só o que se sabe ("O folheto cita uma bênção, mas não deu para ler qual é").
- **O leitor e a conferência final têm de combinar:** a conferência nova recusaria o folheto de 25/12 que citasse a bênção pela página da Missa da Aurora (p. 131), que é a mesma. Corrigido antes de ir ao ar; agora, em toda publicação, tudo o que o leitor pode aceitar num folheto, em cada dia de um ano, é passado pela conferência.
- **Fila do GitHub:** com um envio de código perto da hora de um robô, a execução que já esperava a vez era cancelada pela que chegava depois (e o GitHub avisa o dono de execução cancelada). Agora todas esperam a vez (`queue: max`, em `pages.yml` e `update-folheto.yml`).
- **Os testes não percebiam muita coisa:** de 411 pedacinhos do JavaScript estragados de propósito, as cinco auditorias só reclamaram de 140. Um aviso que nunca aparecesse na tela, uma data em inglês ou uma imagem sem o nome das orações passariam. Nasceu daí o **retrato** (`scripts/retrato-audit.cjs`): usa o site com dias de exemplo e anota cada palavra, cor, botão, texto copiado, aviso, link e traço da imagem; qualquer diferença do que foi conferido (`scripts/retrato/esperado.txt`) reprova. Roda sozinho quando a página muda. Mudança de propósito: `node scripts/retrato-audit.cjs --gravar` e ler a diferença antes de publicar. Os robôs também ganharam o deles (`scripts/retrato_robos.py`): folhetos inventados de todo jeito, um site da arquidiocese de mentira (aberto, fechado, fora do ar, com arquivo trocado), devoções, consertos e status, palavra por palavra (`scripts/retrato/robos_esperado.txt`); roda em toda atualização.
