#!/usr/bin/env python3
"""Textos dos Ritos Iniciais e regras do que conta como conferido no folheto."""
# Textos do Missal Romano 2023 (p. 431 a 435), inteiros: usados na sugestão do
# calendário e no que o leitor reconhece nos folhetos.
SAUDACOES = {
    "A": "A graça de nosso Senhor Jesus Cristo, o amor do Pai e a comunhão do Espírito Santo estejam convosco.",
    "B": "A graça e a paz de Deus, nosso Pai, e de Jesus Cristo, nosso Senhor, estejam convosco.",
    "C": "O Senhor, que encaminha os nossos corações para o amor de Deus e a constância de Cristo, esteja convosco.",
    "D": "O Deus da esperança, que nos cumula de toda alegria e paz em nossa fé, pela ação do Espírito Santo, esteja convosco.",
    "E": "A vós, irmãos, paz e fé da parte de Deus, o Pai, e do Senhor Jesus Cristo.",
    "F": "Irmãos eleitos segundo a presciência de Deus Pai, pela santificação do Espírito para obedecer a Jesus Cristo e participar da bênção da aspersão do seu sangue, graça e paz vos sejam concedidas abundantemente.",
    "G": "A graça e a paz daquele que é, que era e que vem, estejam convosco.",
    "H": "O Senhor esteja convosco.",
}
_INTRO_1 = "Irmãos e irmãs, reconheçamos os nossos pecados, para celebrarmos dignamente os santos mistérios."
ATO_PENITENCIAL = {
    "Primeira fórmula, 1ª opção": _INTRO_1,
    "Primeira fórmula, 2ª opção": "O Senhor Jesus, que nos convida à mesa da Palavra e da Eucaristia, nos chama a segui-lo fielmente. Reconheçamos ser pecadores e invoquemos com confiança a misericórdia do Pai.",
    "Primeira fórmula, 3ª opção": "No dia em que celebramos a vitória de Cristo sobre o pecado e a morte, também nós somos convidados a morrer para o pecado e ressurgir para uma vida nova. Reconheçamo-nos necessitados da misericórdia do Pai.",
    "Segunda fórmula, 1ª opção": _INTRO_1,
    "Segunda fórmula, 2ª opção": "No início desta celebração eucarística, peçamos a conversão do coração, fonte de reconciliação e comunhão com Deus e com os irmãos e irmãs.",
    "Segunda fórmula, 3ª opção": "De coração contrito e humilde, aproximemo-nos do Deus justo e santo, para que tenha piedade de nós, pecadores.",
    "Terceira fórmula, 1ª opção": _INTRO_1,
    "Terceira fórmula, 2ª opção": "Em Jesus Cristo, o Justo, que intercede por nós e nos reconcilia com o Pai, abramos o nosso espírito ao arrependimento para sermos dignos de nos aproximar da mesa do Senhor.",
    "Terceira fórmula, 3ª opção": "O Senhor disse: “Quem dentre vós estiver sem pecado, atire a primeira pedra”. Reconheçamo-nos todos pecadores e perdoemo-nos mutuamente do fundo do coração.",
}

# O que o sacerdote diz depois da consagração e a resposta do povo (p. 530 a 532; a última é só da Oração Eucarística V, p. 566).
ACLAMACOES = {
    "Mistério da fé!": "Anunciamos, Senhor, a vossa morte e proclamamos a vossa ressurreição. Vinde, Senhor Jesus!",
    "Mistério da fé e do amor!": "Todas as vezes que comemos deste pão e bebemos deste cálice, anunciamos, Senhor, a vossa morte, enquanto esperamos a vossa vinda!",
    "Mistério da fé para a salvação do mundo!": "Salvador do mundo, salvai-nos, vós que nos libertastes pela cruz e ressurreição.",
    "Tudo isto é mistério da fé!": "Toda vez que comemos deste Pão, toda vez que bebemos deste Vinho, recordamos a paixão de Jesus Cristo e ficamos esperando sua vinda.",
}


# Partes que NÃO existem em alguns dias (Quinta-feira Santa: bênção; Sexta-feira
# Santa: ritos, prefácio, Oração Eucarística e bênção; Vigília Pascal: ritos).
# O calendário as marca com "não há neste dia"; nenhum folheto entra nelas.
ABSENT_MARK = "não há neste dia"


def absent_part(tape):
    return bool(tape.get("notIndicated")) and ABSENT_MARK in str(tape.get("title", ""))


def leaflet_required_parts(entry):
    """Partes que o folheto precisa confirmar para o dia estar completo:
    Ritos Iniciais, Prefácio e Oração Eucarística — menos as que o dia não tem."""
    return {1, 3, 4} - {t.get("n") for t in entry.get("tapes", []) if absent_part(t)}


def has_leaflet(entry):
    return any(entry.get(k) for k in ("folhetoDesktopUrl", "folhetoUrl", "folhetoMobileUrl"))


def leaflet_verified_parts(entry):
    """Partes conferidas no folheto (valem mesmo se outra parte não foi lida)."""
    if not has_leaflet(entry):
        return set()
    marked = {t.get("n") for t in entry.get("tapes", []) if t.get("verifiedByFolheto")}
    return marked & set(entry.get("officialVerifiedParts") or [])


def leaflet_complete(entry):
    return bool(entry.get("officialLeafletApplied")) and \
        leaflet_required_parts(entry) <= set(entry.get("officialVerifiedParts") or [])

def fill_folheto_gaps(entry):
    """Não preencher lacunas de um folheto oficial com escolhas genéricas.

    Para dias com PDF oficial vinculado, só as partes marcadas como
    verifiedByFolheto podem ser apresentadas como oficiais. Partes já
    verificadas nunca são alteradas; o processamento repetido deve ser
    idempotente. O que o leitor automático não reconhecer fica pendente de
    conferência, sem página/texto inventado. Dias sem folheto continuam usando
    as sugestões existentes no cadastro-base, fora desta função.
    """
    if not any(entry.get(field) for field in (
        "folhetoDesktopUrl", "folhetoUrl", "folhetoMobileUrl"
    )):
        return False

    import json
    before = json.dumps(entry, sort_keys=True, ensure_ascii=False)
    tapes = {t.get("n"): t for t in entry.get("tapes", [])}
    verified_parts = entry.get("officialVerifiedParts")
    for number, title, detail in (
        (1, "Ritos Iniciais — a conferir no folheto",
         "Saudação e Ato Penitencial não identificados com segurança no folheto."),
        (3, "Prefácio — a conferir no folheto",
         "Prefácio não identificado com segurança no folheto."),
        (4, "Oração Eucarística — a conferir no folheto",
         "Oração Eucarística/aclamação não identificada com segurança no folheto."),
        (5, "Bênção Solene — conferir folheto",
         "Indicação de bênção solene ainda não confirmada na leitura do folheto."),
    ):
        tape = tapes.get(number)
        if not tape or absent_part(tape):
            continue

        # Uma bênção conferida diretamente no índice do Missal Romano é
        # válida mesmo quando o folheto do dia não a menciona. Não a apagar
        # apenas porque o folheto está incompleto ou não foi possível ler.
        if number == 5 and tape.get("suggestion"):
            try:
                rubric_path = __import__("pathlib").Path(__file__).resolve().parents[1] / "missal-rubrics-verified.json"
                blessings = json.loads(rubric_path.read_text(encoding="utf-8")).get("blessings", {})
                title = str(tape.get("title", "")).strip()
                page = str(tape.get("page", "")).strip()
                if any(
                    str(rule.get("blessing_page", "")).strip() == page
                    and str(rule.get("blessing_title", "")).strip() == title
                    for rule in blessings.values()
                ):
                    continue
            except (OSError, ValueError, TypeError):
                pass

        # Quando há uma lista explícita de partes verificadas, ela prevalece
        # sobre flags antigas que possam ter ficado na fita após trocar de PDF.
        tape_verified = bool(tape.get("verifiedByFolheto"))
        if isinstance(verified_parts, list):
            tape_verified = tape_verified and number in verified_parts
        if tape_verified:
            continue
        tape.pop("verifiedByFolheto", None)

        # A ausência de indicação no folheto não elimina a fita de Bênção Solene.
        # Quando há uma sugestão litúrgica, preservar página/título e deixar
        # explícito que a sugestão não veio do folheto. Isso também mantém
        # páginas específicas previamente conferidas no índice do Missal.
        if number == 5 and tape.get("suggestion"):
            continue

        # Sem sugestão cadastrada, manter a ausência do folheto como pendência.
        if number == 5 and (tape.get("notIndicated") or "não indicada no folheto" in str(tape.get("title", "")).lower()):
            tape["title"] = "Bênção Solene — não indicada no folheto"
            tape["page"] = "—"
            tape["details"] = [[
                "Indicação",
                "O folheto não apresenta uma bênção solene específica."
            ]]
        elif (number in (1, 3, 4)
              and str(tape.get("page", "")).strip() not in ("", "—", "?")
              and "a conferir" not in str(tape.get("title", "")).lower()):
            # Regra do usuário: se o folheto não indicar (ou o leitor não
            # reconhecer) uma parte, mostrar sugestão em vez de apagar a página.
            tape["suggestion"] = True
            if number == 1:
                for row in tape.get("details", []):
                    if (isinstance(row, list) and row
                            and str(row[0]).startswith(("Saudação", "Ato Penitencial"))
                            and " • sugestão" not in str(row[0])):
                        row[0] = str(row[0]) + " • sugestão"
            continue
        else:
            tape["title"] = title
            tape["page"] = "—"
            tape["details"] = [["Conferência", detail]]
        tape.pop("suggestion", None)
        tape.pop("pageSuggestion", None)
        tape.pop("notIndicated", None)

    # A página da Missa pode estar confirmada no índice do Missal mesmo se
    # o PDF não a reproduzir; não alterar essa fita.
    entry["quick"] = quick_from_tapes(entry.get("tapes", []))
    entry["note"] = (
        "Folheto oficial vinculado. Partes conferidas no folheto seguem o "
        "folheto; partes que o folheto não indica aparecem como sugestão."
    )
    return json.dumps(entry, sort_keys=True, ensure_ascii=False) != before


def quick_from_tapes(tapes):
    """Separação rápida: uma página por fita, na ordem, sem repetir páginas
    seguidas iguais (pedido do usuário) e sem posições vazias ('—')."""
    pages = []
    for tape in sorted(tapes or [], key=lambda t: t.get("n", 99)):
        page = "?" if tape.get("pageUnverified") else str(tape.get("page", "")).strip()
        if page in ("", "—"):
            continue
        if pages and pages[-1] == page:
            continue
        pages.append(page)
    return " → ".join(pages)
