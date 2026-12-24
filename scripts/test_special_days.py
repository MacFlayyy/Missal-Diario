#!/usr/bin/env python3
"""Testes dos dias especiais, do leitor de folhetos e dos dias futuros.

Chamado por test_regressions.py em toda publicação. Quase todos nasceram de um
erro real achado na revisão de 22/12/2026, para que ele nunca volte. O mais
grave: as verificações só rodavam nos dias já cadastrados, e uma delas recusava
a Sexta-feira Santa; o robô pararia sozinho em 14/02/2027, quando esse dia
entrasse na janela de 40 dias. Por isso o primeiro teste passa TODAS as regras
em dez anos inteiros, antes de cada dia chegar.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import auto_fix  # noqa: E402
import build_devotions  # noqa: E402
import calendar_snapshot  # noqa: E402
import check_domain  # noqa: E402
import check_folheto_completo as cfc  # noqa: E402
import check_missal_references as cmr  # noqa: E402
import check_quality as cq  # noqa: E402
import generate_daily  # noqa: E402
import liturgical_calendar as lc  # noqa: E402
import ritos_texts as rt  # noqa: E402
import update_folheto as uf  # noqa: E402
import validate_daily as vd  # noqa: E402
import votive_devotions as votive  # noqa: E402
from generate_daily import new_entry  # noqa: E402

UPLOADS = "https://arqbrasilia.com.br/wp-content/uploads/"


def tapes_of(entry):
    return {t["n"]: t for t in entry["tapes"]}


def run_node(program):
    """Roda no Node um trecho do JavaScript da página; erro lá reprova aqui."""
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as fh:
        fh.write(program)
        fh.flush()
        run = subprocess.run(["node", fh.name], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1200:]


def leaflet(header="", rites="", ato="", body="", blessing=""):
    """Folheto de teste, só com os títulos e as primeiras palavras de cada parte."""
    return "\n".join(x for x in (
        header, "SAUDAÇÃO INICIAL", rites or "A graça e a paz de Deus, nosso Pai",
        "ATO PENITENCIAL", ato or "Em Jesus Cristo, o justo, que intercede por nós", "HINO DO GLÓRIA",
        body or "ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio Comum I - MR., p.509\nMistério da fé!", blessing) if x)


def apply(day, text, name=""):
    """O dia montado pelo Missal, com o folheto aplicado como o robô faz."""
    entry, name = new_entry(day), name or f"{day:%Y/%m}/{day:%d_%m}-Prova-Final.pdf"
    entry["folhetoDesktopUrl"] = UPLOADS + name
    uf.update_entry(entry, text, UPLOADS + name)
    entry["quick"] = rt.quick_from_tapes(entry["tapes"])
    return entry


def problems_of(key, entry):
    """Tudo o que as verificações da publicação reclamariam deste dia."""
    import test_regressions as tr
    tr.assert_day_integrity(key, entry)
    tr.assert_rites_texts(key, entry)
    vd.repair_entry(copy.deepcopy(entry))
    cq.problems.clear()
    cq.check_data({key: entry}, {"availableThrough": key})
    cq.check_calendar({key: entry})
    found = list(cq.problems) + cmr.check_perpetual_day(key, entry)
    cq.problems.clear()
    return found


def check_future_days():
    """Dez anos: cada dia passa em todas as regras que poderiam parar o robô."""
    day, total = date(2027, 1, 1), 0
    while day < date(2037, 1, 1):
        key = day.isoformat()
        entry = new_entry(day)
        found = problems_of(key, entry)
        assert not found, (key, found)
        assert not auto_fix.fix_entry(key, entry), (key, "o robô corretor mexeria num dia recém-criado")
        total += 1
        day += timedelta(days=1)
    print(f"PASSOU dias futuros: {total} dias (2027 a 2036) aceitos por todas as verificações da publicação")


def check_special_days():
    """Dias em que o Missal muda os ritos ou traz mais de uma Missa."""
    def build(*ymd):
        entry = new_entry(date(*ymd))
        return entry, tapes_of(entry), {t["n"] for t in entry["tapes"] if rt.absent_part(t)}

    labels = lambda tape: [r[0] for r in tape["details"]]
    # Quarta-feira de Cinzas: sem Ato Penitencial (p. 163), imposição das cinzas.
    _, t, _ = build(2027, 2, 10)
    assert labels(t[1])[1] == lc.ATO_OMITIDO_CINZAS and "Cinzas" in labels(t[2]), t[1]
    # Ramos: bênção dos ramos (216–224) e Missa (225); com procissão, sem Ritos Iniciais.
    _, t, _ = build(2027, 3, 21)
    assert "Com procissão ou entrada solene" in labels(t[1]) and "225" in str(t[2]["details"]), t[2]
    # 2/2: bênção das velas.
    _, t, _ = build(2027, 2, 2)
    assert "Com a bênção das velas" in labels(t[1]) and "671" in str(t[2]["details"]), t[2]
    # Tríduo Pascal: o que não existe no dia fica marcado, e o folheto não exige.
    for ymd, absent, required in (((2027, 3, 25), {5}, {1, 3, 4}), ((2027, 3, 26), {1, 3, 4, 5}, set()),
                                  ((2027, 3, 27), {1}, {3, 4}), ((2027, 3, 28), set(), {1, 3, 4})):
        entry, _, missing = build(*ymd)
        assert missing == absent and rt.leaflet_required_parts(entry) == required, (ymd, missing)
    # 24/12 no domingo: manhã do 4º Domingo do Advento e Vigília do Natal.
    entry, t, _ = build(2028, 12, 24)
    assert t[2]["page"] == "116 / 126" and entry["celebration"] == "4º Domingo do Advento / Vigília do Natal", entry["celebration"]
    assert entry["cycle"] == "Ano A" and entry["color"] == "Roxa de manhã / Branca à tarde"
    # Imaculada Conceição: no Brasil sempre em 8/12, mesmo no domingo (Missal, p. 872).
    for year in (2030, 2041, 2047):
        entry, t, _ = build(year, 12, 8)
        assert date(year, 12, 8).weekday() == 6 and t[2]["page"] == "872" and entry["grade"] == "Solenidade", year
        assert "Imaculada" not in build(year, 12, 9)[0]["celebration"], year
    # São João Batista: Missa do dia na p. 734 (a 733 é a da Vigília).
    _, t, _ = build(2027, 6, 24)
    assert t[2]["page"] == "734" and "733" in str(t[2]["details"]), t[2]
    print("PASSOU dias especiais: Cinzas, Ramos, velas, Tríduo, 24/12 no domingo, Imaculada e São João Batista")


def check_leaflet_files():
    """Qual arquivo vale: data, Missa a que pertence e versão mais nova."""
    day = lambda key: date.fromisoformat(key)
    kinds = {
        ("05-Povo-Deus-62-24_12_NATAL-Noite-Prova-Final.pdf", "2026-12-24"): "natal",
        ("33-1-Povo-Deus-61-23_05_Vigilia-de-PENTECOSTES-Prova-Final.pdf", "2027-05-15"): "vigilia",
        ("35-1-Povo-Deus-61-04_06_CORPUS-CHRISTI-Esplanada-Prova-Final.pdf", "2027-05-27"): "esplanada",
        ("20-Povo-Deus-62-25_03_Missa-do-CRISMA-Prova-Final.pdf", "2027-03-25"): "crisma",
        ("22-Povo-Deus-62-27_03_VIGILIA-PASCAL-Prova-Final.pdf", "2027-03-27"): "dia",
        ("08-Povo-Deus-62-01_01_MARIA-MAE-DE-DEUS-Prova-Final.pdf", "2027-01-01"): "dia",
    }
    for (name, key), want in kinds.items():
        assert uf.leaflet_kind(UPLOADS + "2027/01/" + name, day(key)) == want, name
    # Folheto corrigido e reenviado (-2, -3): vale o último; celular vem depois do de impressão.
    base = UPLOADS + "2026/12/04-Povo-Deus-62-20_12_4o-Domingo-ADVENTO-"
    files = [base + x for x in ("Versao-Celular.pdf", "Prova-Final.pdf", "Prova-Final-3.pdf", "Prova-Final-2.pdf")]
    assert uf.newest_leaflets(files) == [base + "Prova-Final-3.pdf", base + "Versao-Celular.pdf"]
    # A data é "DD_MM"; o número do folheto no começo do nome não conta.
    assert uf.leaflet_date_from_filename(UPLOADS + "2026/12/06-1-Povo-Deus-62-25_12_NATAL-Dia.pdf") == "2026-12-25"
    print("PASSOU arquivos de folheto: Missa do dia separada de Vigília, Crisma e Esplanada; vale a versão mais nova")


def check_leaflet_reading():
    """Indicações reais dos folhetos de 2026 que o leitor não entendia."""
    # Orações Eucarísticas menos usadas (Brasília usou a V e a Reconciliação II em 2026).
    for text, oe, preface in (
        ("ORAÇÃO EUCARÍSTICA V - MR.,\np.564\nTudo isto é mistério da fé!", "564", "564"),
        ("ORAÇÃO EUCARÍSTICA SOBRE A RECONCILIAÇÃO II - MR., p.608", "608", "608"),
        ("ORAÇÃO EUCARÍSTICA PARA MISSAS COM CRIANÇAS I - MR., p.639", "639", "639"),
        # página ausente ou impressa errada: decide o texto da Oração ou o número do título
        ("ORAÇÃO EUCARÍSTICA II - MR., p.535\nEstando para ser entregue e abraçando", "536", None),
        ("ORAÇÃO EUCARÍSTICA |\nNa véspera de sua paixão, ele tomou o pão", "523", None),
        ("ORAÇÃO EUCARÍSTICA SOBRE A RECONCILIAÇÃO I\nJesus quis celebrar a Páscoa com seus discípulos", "602", "602"),
        # folheto real de 30/08/2026: o OCR leu "II", mas a página e o texto são da III
        ("ORAÇÃO EUCARÍSTICA II - MR, p.545\nNa noite em que ia ser entregue, Jesus tomou o pão", "545", None),
        ("ORAÇÃO EUCARÍSTICA IV - MR., p.564\nNa noite em que ia ser entregue, ceando com seus Apóstolos", "564", "564"),
        # travessão no fim da linha não é palavra quebrada
        ("ORAÇÃO EUCARÍSTICA III - MR., p.545\nPrefácio da Quaresma I - A tentação do Senhor -\nMR., p.459", "545", "459"),
    ):
        pref, got = uf.leaflet_oe_prefacio(text)
        assert got and got[1] == oe, (text, got)
        assert (pref[1] if pref else None) == preface, (text, pref)
        assert oe in vd.OE_PAGES and oe in uf.OE_BY_PAGE, oe
    assert set(uf.OE_BY_PAGE) == vd.OE_PAGES, "leitor e revisor conhecem as mesmas Orações Eucarísticas"
    assert "Toda vez que comemos deste Pão" in uf.response_for_acclamation("Tudo isto é mistério da fé!")
    # O prefácio tem o mesmo nome no calendário e no folheto (o da p. 474 saía "povo de oeus").
    names = {str(i["page"]): (title, i["subtitle"]) for title, i in uf._verified_prefaces().items()}
    assert set(names) == {str(n) for n in range(451, 523)} and all(sub.strip() for _, sub in names.values())
    assert names["474"][1] == "O mistério pascal e o povo de Deus"
    different = [(page, tuple(n), names[page]) for page, n in lc.PREFACE_NAMES.items() if tuple(n) != names[page]]
    assert not different, different
    # Página da Missa no cabeçalho.
    for text, want in (("Cor litúrgica: roxo — Formulário de Missa — Missal Romano, p.170-171", (170, 171)),
                       ("Cor litúrgica: verde — Formulário de Missa — Missal Romano, p.408", (408, 408)),
                       ("sem cabeçalho", None)):
        assert uf.leaflet_mass_pages(text) == want, text
    # Bênção: página impressa, texto sem página, palavra quebrada, e a simples (que não conta).
    for text, page, name in (("BÊNÇÃO FINAL - MR., p.578", "578", None),
                             ("BÊNÇÃO SOLENE\nInclinai-vos para receber a bênção.\nO Deus onipotente e misericordioso vos santifique", None, "Advento"),
                             ("BÊN-\nÇÃO FINAL - MR., p.139", "139", None),
                             ("ORAÇÃO SOBRE O POVO - MR., p.166", "166", None)):
        got = uf.read_blessing(text)
        assert got and got["page"] == page and (got["text"] or (None, None))[1] == name, (text, got)
    assert uf.read_blessing("BÊNÇÃO FINAL\nO Senhor esteja convosco.") is None, "bênção simples não é bênção solene"
    # Título certo da bênção: a p. 579 é "Início do ano" em 1º/1 e "Natal" nos outros dias.
    assert "Natal" in lc.blessing_title("579", date(2027, 1, 3)) and "Início do ano" in lc.blessing_title("579", date(2027, 1, 1))
    print("PASSOU leitura do folheto: todas as Orações Eucarísticas, página da Missa, bênçãos e erros de impressão")


def printed_leaflet(day, rng):
    """Folheto de teste completo, com as duas pistas de cada parte (nome e página, frase e resposta…)."""
    cal = tapes_of(new_entry(day))
    letter = rng.choice([k for k in uf.LEAFLET_OPENINGS if k != "H"])
    act = rng.choice(list(uf.LEAFLET_ATO_OPENINGS))
    after = {"Primeira": "Confessemos os nossos pecados: Confesso a Deus todo-poderoso e a vós, irmãos e irmãs",
             "Segunda": "Tende compaixão de nós, Senhor.\nPorque somos pecadores.\nManifestai, Senhor, a vossa misericórdia.",
             "Terceira": "Senhor, que viestes salvar os corações arrependidos, tende piedade de nós.\nSenhor, tende piedade de nós."}
    page = rng.choice(["523", "536", "545", "554", "564", "614", "626"])
    number = {"523": "I", "536": "II", "545": "III", "554": "IV", "564": "V"}.get(page)
    title = f"ORAÇÃO EUCARÍSTICA {number}" if number else \
        "ORAÇÃO EUCARÍSTICA PARA DIVERSAS CIRCUNSTÂNCIAS " + {"614": "I - A Igreja a caminho da unidade", "626": "III - Jesus, caminho para o Pai"}[page]
    phrase = {"523": "Na véspera de sua paixão, ele tomou o pão em suas santas e veneráveis mãos",
              "536": "Estando para ser entregue e abraçando livremente a paixão", "545": "Na noite em que ia ser entregue, Jesus tomou o pão",
              "554": "Quando, pois, chegou a hora em que por vós, ó Pai", "564": "Na noite em que ia ser entregue, ceando com seus Apóstolos"
              }.get(page, "Na véspera de sua paixão, na noite da última Ceia")
    lines = [f"Cor litúrgica: branco — Formulário de Missa — Missal Romano, p.{cal[2]['page'].split(' / ')[0]}", "SAUDAÇÃO INICIAL",
             "Em nome do Pai e do Filho e do Espírito Santo. AMÉM.", uf.LEAFLET_OPENINGS[letter], "ATO PENITENCIAL",
             uf.LEAFLET_ATO_OPENINGS[act], after[act.split()[0]], "HINO DO GLÓRIA", "COLETA"]
    line, preface = f"{title} - MR., p.{page}", page
    if page not in uf.OE_OWN_PREFACE:
        name, info = rng.choice(sorted(uf._verified_prefaces().items()))
        preface = str(info["page"])
        line += f" — {name}: {info['subtitle']} - MR., p.{preface}"
    said, _, _ = rng.choice([x for x in uf.ACCLAMATIONS if x[0] != "Tudo isto é mistério da fé!"]) if page != "564" else uf.ACCLAMATIONS[2]
    lines += [line, phrase, "FAZEI ISTO EM MEMÓRIA DE MIM", said, uf.response_for_acclamation(said), "LEITURAS DA SEMANA"]
    blessing = {"Advento": ("578", "O Deus onipotente e misericordioso vos santifique"), "Páscoa": ("581", "pela ressurreição do seu Filho único, vos deu"),
                }.get(cal[1] and new_entry(day)["season"], ("585", "vos abençoe com toda bênção celeste"))
    lines[-1:-1] = [f"BÊNÇÃO FINAL - MR., p.{blessing[0]}", "O Senhor esteja convosco.", blessing[1]]
    return "\n".join(lines), {"saudação": "Saudação " + letter, "ato": "Ato Penitencial — " + act, "prefácio": preface,
                              "oração": page, "aclamação": said, "bênção": blessing[0]}


def read_parts(day, text):
    """Só o que saiu marcado como conferido no folheto."""
    t = tapes_of(apply(day, text))
    out = {}
    if t[1].get("verifiedByFolheto"):
        out["saudação"], out["ato"] = t[1]["details"][0][0], t[1]["details"][1][0]
    if t[3].get("verifiedByFolheto"):
        out["prefácio"] = t[3]["page"]
    if t[4].get("verifiedByFolheto"):
        out["oração"] = t[4]["page"].replace("537", "536")      # a Oração II também se abre na 537
        said = dict((r[0], r[1]) for r in t[4]["details"])["Aclamação"]
        if "sugestão" not in said:
            out["aclamação"] = said
    if t[5].get("verifiedByFolheto"):
        out["bênção"] = t[5]["page"]
    return out


def check_damaged_leaflets():
    """Folheto mal impresso ou mal lido nunca sai marcado como "conferido" com a página errada.

    Antes de 22/12/2026, um algarismo trocado virava outra Oração, prefácio ou bênção. A mesma
    prova, com 38 mil versões estragadas dos 87 folhetos reais, foi feita no GitHub."""
    def digit(x, r):          # um algarismo errado em um número de página
        at = r.choice([m.start(1) + k for m in re.finditer(r"p\.(\d{3})", x) for k in range(3)])
        return x[:at] + str((int(x[at]) + r.randrange(1, 10)) % 10) + x[at + 1:]

    def letters(x, r):
        return "".join(r.choice("abcdefgilmnoprstuv") if c.isalpha() and r.random() < .03 else c for c in x)

    def lines(x, r):
        return "\n".join(y for y in x.split("\n") if r.random() > .12)

    def columns(x, r):        # duas colunas lidas como uma
        y = x.split("\n")
        half = len(y) // 2
        return "\n".join(z for pair in zip(y[:half], y[half:]) for z in pair)

    def cut(x, r):
        return x[:int(len(x) * r.uniform(.3, .97))]

    def roman(x, r):          # "III" lido como "II", "I" como "|"
        return re.sub(r"\bIII\b", "II", x) if r.random() < .5 else re.sub(r"\bI\b", "|", x)

    rng, wrong, kept, total = random.Random(22), [], 0, 0
    days = [date(2027, 6, 6) + timedelta(days=7 * n) for n in range(12)] + [date(2027, 4, 11), date(2027, 4, 18), date(2027, 11, 28), date(2027, 12, 5)]
    for day in days:
        for _ in range(2):
            text, right = printed_leaflet(day, rng)
            clean = read_parts(day, text)
            assert clean == right, (day, {k: (right[k], clean.get(k)) for k in right if right[k] != clean.get(k)})
            for damage in (digit, digit, digit, letters, letters, lines, columns, cut, roman):
                got = read_parts(day, damage(text, rng))
                total += len(right)
                kept += sum(got.get(k) == v for k, v in right.items())
                wrong += [(str(day), damage.__name__, k, right[k], v) for k, v in got.items() if v != right[k]]
    assert not wrong, wrong[:5]
    assert kept > total * .6, f"leitor desconfiado demais: só {kept} de {total} partes reconhecidas"
    print(f"PASSOU folheto estragado: {total} partes lidas em textos com erros, nenhuma conferida errada ({kept} reconhecidas)")


def check_leaflet_notices():
    """Página errada no próprio folheto, bênção sem número e bênção ausente: o que o site escreve."""
    day = date(2027, 11, 2)
    entry = apply(day, leaflet("Formulário de Missa — Missal Romano, p.848",
                  body="ORAÇÃO EUCARÍSTICA II - MR., p.535 - Prefácio dos Defuntos IV - Da vida terrena à glória do céu - MR., p.518\n"
                       "Estando para ser entregue\nMistério da fé!", blessing="BÊNÇÃO FINAL - MR., p.578\nNa ressurreição do seu Filho deu aos que creem"))
    t = tapes_of(entry)
    assert [x["page"] for x in entry["tapes"]][2:] == ["521", "536", "588"], entry["quick"]
    for n, wrong, right in ((3, "518", "521"), (4, "535", "536"), (5, "578", "588")):
        notice = dict((r[0], r[1]) for r in t[n]["details"]).get("Atenção", "")
        assert f"O folheto indica p. {wrong};" in notice and f"está na p. {right}." in notice, (n, t[n]["details"])
    # Bênção com o texto e sem o número; bênção de outra celebração; folheto sem bênção solene.
    for text, page, words in (("BÊNÇÃO SOLENE\nO Senhor esteja convosco.\nvos abençoe com toda bênção celeste", "585", "não imprime o número; esta é a página do Missal"),
                              ("BÊNÇÃO SOLENE\nO Senhor esteja convosco.\npelo Filho da Virgem Maria, quis salvar", "585", "não imprime o número")):
        x = tapes_of(apply(date(2027, 6, 6), leaflet(blessing=text)))[5]
        assert x["page"] == page and x["verifiedByFolheto"] and words in str(x["details"]) and not x.get("suggestion"), x
    plain = tapes_of(apply(date(2027, 5, 9), leaflet(blessing="BÊNÇÃO FINAL\nO Senhor esteja convosco.")))[5]
    assert plain["page"] == "359" and plain["suggestion"] and "indicada pelo próprio Missal" in str(plain["details"]) \
        and "verifiedByFolheto" not in plain, plain
    # Sem Ato Penitencial: Ramos (bênção dos ramos) e aspersão da água; e a aspersão só como opção.
    for day, ato, label in ((date(2027, 3, 21), "BÊNÇÃO DOS RAMOS\nIrmãos e irmãs, desde o início da Quaresma", "substituído pela bênção dos ramos"),
                            (date(2027, 4, 11), "RITO DA ASPERSÃO DA ÁGUA\nInvoquemos o Senhor", "substituído pela aspersão da água")):
        x = tapes_of(apply(day, leaflet(ato=ato)))[1]
        assert x["verifiedByFolheto"] and x["details"][1][0] == "Ato Penitencial — " + label, x["details"]
    x = tapes_of(apply(date(2027, 4, 11), leaflet(ato="Em Jesus Cristo, o justo, que intercede por nós\n"
                                                  "O Ato Penitencial pode ser substituído pelo rito da aspersão.")))[1]
    assert x["details"][1][0] == "Ato Penitencial — Terceira fórmula, 2ª opção" and "Se houver aspersão" in str(x["details"]), x["details"]
    # "O Senhor esteja convosco" só é a saudação logo depois do sinal da cruz (senão é outra, que não deu para ler).
    for rites, want in (("Em nome do Pai e do Filho e do Espírito Santo.\nAmém.\nO Senhor esteja convosco.", "Saudação H"),
                        ("Em nome do Pai e do Filho e do Espírito Santo. Amém.\nA paz xxxxx yyyyy zzzzz. O Senhor esteja convosco.", None)):
        x = tapes_of(apply(date(2027, 6, 6), leaflet(rites=rites)))[1]
        assert (x["details"][0][0] == want) if want else x["suggestion"], x
    # Mês escrito errado ou folheto sem data: não derruba o robô.
    assert uf.parse_date("Brasília, 6 de xunho de 2027") is None and uf.parse_date("sem data") is None
    assert uf.parse_date("Brasília, 06 de junho de 2027") == "2027-06-06"
    # Uma pista só nunca basta para "Conferido no folheto". Casos achados em 23/12/2026, estragando de propósito os
    # folhetos reais: bênção citada sem número nem texto legíveis; Oração só com a página (564 lido 554); prefácio com o
    # subtítulo contra o número e a página; e a aclamação cortada no meio, denunciada pela resposta do povo.
    lost = tapes_of(apply(date(2027, 6, 6), leaflet(blessing="BÊNÇÃO FINAL - Tempo Comum,\nIII - MR., p.S83\nilegível")))[5]
    assert lost.get("suggestion") and "verifiedByFolheto" not in lost, lost
    assert uf.leaflet_oe_prefacio("ORAÇÃO EUCARÍSTICA - MR., p.554")[1] is None
    natal = "Oração Eucarística I - MR., p.523 — Prefácio do Natal do Senhor ll - Intercâmbio no mistério da Encarnação do Verbo - MR., p."
    assert uf.leaflet_oe_prefacio(natal + "457")[0][1] == "457" and uf.leaflet_oe_prefacio(natal + "456")[0] is None
    # Subtítulo cortado logo no começo: "O mistério…" serve a doze prefácios, e "Cristo…" a seis. Sozinho não decide; com o nome e o número, sim.
    for written, printed, want in (("O mistério", None, None), ("Cristo, luz", None, None), ("do Senhor", "458", None), ("da Ascensão do Senhor", None, None), ("da Bem-aventurada Virgem", None, None),
                                   ("dos Domingos do Tempo Comum I - O mistério", None, "474"), ("da Epifania do Senhor - Cristo, luz", None, "458"), ("do Natal do Senhor I - Cristo", None, "455"), ("Cristo, luz dos povos", None, "458"),
                                   ("O mistério pascal e o povo de Deus", None, "474"), ("dos Domingos do Tempo Comum I - O mistério pascal e o povo de Deus", None, "474")):
        got = uf._choose_preface(written, printed)
        assert (got and got[1]) == want, (written, printed, got)
    # Folheto real de 21/6/2026: o título dizia "IV", mas a página (564) e o texto eram da V. Com a página lida 554, título e página combinam no erro.
    for page, want in (("554", None), ("564", "564")):
        got = uf.leaflet_oe_prefacio(f"ORAÇÃO EUCARÍSTICA IV - MR.; p. {page}\nÉ justo e nos faz todos ser mais santos")[1]
        assert (got and got[1]) == want, (page, got)
    for text, want in (("Mistério da fé\nAnuncia, Senhor", None), ("Mistério da fé\n\nPR.: Celebrando", None), ("Mistério da fé\nT.: vezes que comemos deste pão e bebemos deste cálice", None), ("Mistério da fé\nT.: Salvador do mundo, sal", None),
                       ("Mistério da fé!\nPR.: Celebrando, pois, a memória da morte e ressurreição do vosso Filho", "Mistério da fé!")):
        assert uf.detect_acclamation(text) == want, text
    # Com o número ilegível, quem decide é o texto: no domingo de Páscoa, a do Tempo Pascal (p. 581) não é a do formulário (p. 314).
    for day, blessing, want in ((date(2027, 3, 28), "BÊNÇÃO SOLENE\nDeus, que pela ressurreição do seu Filho único, vos deu a graça", "581"), (date(2027, 3, 28), "BÊNÇÃO FINAL - MR., p.S14\nDeus todo-poderoso vos abençoe nesta solenidade pascal", "314"),
                                (date(2027, 4, 4), "BÊNÇÃO SOLENE\nDeus todo-poderoso vos abençoe nesta solenidade pascal", "322"), (date(2027, 5, 9), "BÊNÇÃO SOLENE\nAbençoe-vos o Deus todo-poderoso, cujo Filho Unigênito hoje subiu", "359"),
                                (date(2027, 3, 28), "BÊNÇÃO FINAL - MR., p.081\nilegível", None), (date(2027, 1, 1), "BÊNÇÃO FINAL - MR., p.139", "139"), (date(2027, 12, 25), "BÊNÇÃO FINAL - MR., p.133", "133")):
        read = tapes_of(apply(day, leaflet(blessing=blessing)))[5]
        assert (read["page"] if read.get("verifiedByFolheto") else None) == want, (day, blessing, read)
    # 24/12: um algarismo mal lido no cabeçalho não troca a Missa da Noite pela da Vigília, nem a da manhã pela do Natal.
    for name, mass, blessing, want in (("24_12_NATAL-Noite", "128-129", "129", "124 / 128"), ("24_12_NATAL-Noite", "126-129", "129", "124 / 128"), ("24_12_NATAL-Noite", "126", "", "124 / 128"), ("24_12_NATAL", "126-127", "127", "124 / 126"),
                                       ("24_12_NATAL", "128-127", "127", "124 / 126"), ("24_12_NATAL", "", "", "124 / 128"), ("24_12_ADVENTO", "126", "578", "124 / 126"), ("24_12_ADVENTO", "124", "578", "124 / 126"), ("24_12_Missa", "128-129", "129", "124 / 128"),
                                       ("24_12_Missa", "124", "129", "124 / 128"), ("24_12_Missa", "", "129", "124 / 128"), ("24_12_Missa", "124", "127", "124 / 126"), ("24_12_Missa", "128", "578", "124 / 126"),
                                       ("24_12_Missa", "", "127", "124 / 126"), ("24_12_Missa", "128-129", "", "124 / 128"), ("24_12_Missa", "126-127", "", "124 / 126")):
        eve = apply(date(2027, 12, 24), leaflet(f"Formulário de Missa — Missal Romano, p.{mass}" if mass else "", blessing=f"BÊNÇÃO FINAL - MR., p.{blessing}" if blessing else ""), f"2027/12/05-Povo-Deus-63-{name}-Prova-Final.pdf")
        assert tapes_of(eve)[2]["page"] == want and ("Noite de Natal" in eve["celebration"]) is want.endswith("128"), (name, mass, blessing, eve["quick"], eve["celebration"])
        # (e a bênção que o folheto indica fica escrita ao lado da Missa dele, não da outra)
        said = [r[0] for r in tapes_of(eve)[5]["details"] if "o folheto indica" in r[1]]
        assert said == (["Manhã" if blessing == "578" else "Noite de Natal" if want.endswith("128") else "Vigília do Natal"] if blessing else []), (name, mass, blessing, said)
    # Bênção que ficou como sugestão: a frase não diz mais do que se leu.
    for blessing, note in (("BÊNÇÃO FINAL\nO Senhor esteja convosco.", "O folheto não indica bênção solene específica."), ("BÊN-\nÇÃO FINAL\nAbençoe-vos Deus", "O folheto não indica bênção solene específica."),
                           ("BÊNÇÃO FINAL - MR., p.S8\nilegível", "O folheto cita uma bênção, mas não deu para ler qual é."), ("BÊNÇÃO SOLENE\nilegível", "O folheto cita uma bênção, mas não deu para ler qual é."),
                           ("BÊNÇÃO FINAL - MR., p.586", "O folheto parece indicar a bênção da p. 586, mas a leitura não deu certeza. Conferir no folheto."), ("", "Nenhuma bênção solene foi encontrada na leitura do folheto.")):
        doubt = tapes_of(apply(date(2027, 6, 6), leaflet("Formulário de Missa — Missal Romano, p.392", blessing=blessing)))[5]
        assert doubt["page"] == "585" and doubt.get("suggestion") and doubt["details"][0] == ["Indicação", note], (blessing, doubt)
    print("PASSOU avisos do folheto: página errada, bênção sem número e bênção ausente")


def check_robot_run():
    """O robô dos folhetos do começo ao fim, com um site da arquidiocese de mentira: acha os
    arquivos, escolhe o certo de cada data, lê, aplica, guarda os links e aguenta PDF quebrado."""
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 6, 2, 10, 0, tzinfo=tz)

    rng, sunday = random.Random(4), date(2027, 6, 6)
    first, _ = printed_leaflet(sunday, rng)
    fixed, right = printed_leaflet(sunday, rng)
    base = UPLOADS + "2027/05/40-Povo-Deus-62-"
    # (No arquivo certo o leitor leu "8 de junho": no mesmo mês, vale a data do nome do arquivo.)
    texts = {base + "06_06_10o-Domingo-TC-Prova-Final.pdf": first,
             base + "06_06_10o-Domingo-TC-Prova-Final-2.pdf": "Brasília, 08 de junho de 2027\n" + fixed,
             base + "06_06_10o-Domingo-TC-Versao-Celular.pdf": "ilegível", base + "06_06_VIGILIA-de-Festa-Prova-Final.pdf": first,
             base + "13_06_11o-Domingo-TC-Prova-Final.pdf": None,           # PDF que não abre
             base + "20_06_12o-Domingo-TC-Prova-Final.pdf": "Brasília, 26 de setembro de 2027\n" + first,      # conteúdo de outro mês
             base + "26_09_26o-Domingo-TC-Prova-Final.pdf": first}         # longe demais: ainda não se lê
    page = "".join(f'<a href="{u.rsplit("/", 1)[1]}">x</a>' for u in texts) + '<a href="outro.pdf">y</a><a href="Povo-de-Deus.jpg">z</a>'
    read = []

    class Answer:
        def __init__(self, text="", data=None):
            self.text, self.data, self.status_code, self.ok = text, data, 200, True

        def json(self):
            return self.data

    def get(url, **options):
        if url.endswith("/2027/05/"):
            return Answer(page)
        if url.endswith("/wp/v2/media"):
            return Answer(data=[{"source_url": u} for u in texts] + [{"source_url": UPLOADS + "2027/05/foto-do-povo.jpg"}])
        raise OSError("fora do ar")               # as outras pastas falham: o robô segue com o que achou

    def pdf_text(url, allow_ocr=False):
        read.append(url.rsplit("62-", 1)[1])
        if texts[url] is None:
            raise ValueError("PDF quebrado")
        return texts[url]

    def run():
        with contextlib.redirect_stdout(io.StringIO()) as out:
            uf.main()
        return out.getvalue()

    keep = {name: getattr(uf, name) for name in ("DATA_FILE", "STATUS_FILE", "datetime", "pdf_text")}
    get_before = uf.requests.get
    with tempfile.TemporaryDirectory() as tmp:
        try:
            uf.DATA_FILE, uf.STATUS_FILE, uf.datetime, uf.pdf_text, uf.requests.get = Path(tmp) / "data.js", Path(tmp) / "status.js", Clock, pdf_text, get
            uf.save_data({(date(2027, 5, 20) + timedelta(days=n)).isoformat(): new_entry(date(2027, 5, 20) + timedelta(days=n)) for n in range(150)})
            uf.STATUS_FILE.write_text('window.MISSAL_STATUS = {"availableThrough": "2027-06-03"};\n', encoding="utf-8")
            log = run()
            data, status, saved = uf.load_data(), uf.load_status(), uf.DATA_FILE.read_bytes()
            again = run()
            assert uf.DATA_FILE.read_bytes() == saved, "a segunda passada não pode mudar nada"
            # Site da arquidiocese fora do ar e um dia lido pela metade: relê pelo link que já tinha.
            half = new_entry(sunday)
            half.update(folhetoDesktopUrl=base + "06_06_10o-Domingo-TC-Prova-Final-2.pdf", ritesPendingOfficial=True)
            uf.save_data(dict(data, **{"2027-06-06": half}))
            uf.requests.get = lambda url, **options: get("fora do ar")
            run()
            reread = uf.load_data()["2027-06-06"]
        finally:
            uf.requests.get = get_before
            for name, value in keep.items():
                setattr(uf, name, value)
    day = data["2027-06-06"]
    assert day["folhetoDesktopUrl"] == base + "06_06_10o-Domingo-TC-Prova-Final-2.pdf" and rt.leaflet_complete(day), day["officialVerifiedParts"]
    assert day["folhetoMobileUrl"].endswith("Versao-Celular.pdf") and tapes_of(day)[4]["page"] == right["oração"], day["quick"]
    assert reread["tapes"] == day["tapes"] and rt.leaflet_complete(reread), reread["quick"]
    assert day["quick"] == rt.quick_from_tapes(day["tapes"]) and str(right["prefácio"]) == tapes_of(day)[3]["page"]
    for other in ("2027-06-13", "2027-06-20", "2027-09-26"):
        assert not rt.has_leaflet(data[other]) and data[other] == new_entry(date.fromisoformat(other)), other
    assert sorted(set(read)) == ["06_06_10o-Domingo-TC-Prova-Final-2.pdf", "13_06_11o-Domingo-TC-Prova-Final.pdf",
                                 "20_06_12o-Domingo-TC-Prova-Final.pdf"], sorted(set(read))
    assert status["availableThrough"] == "2027-06-03" and status["sundayLeafletDate"] == "2027-06-06"
    assert status["sundayLeafletDesktopUrl"] == day["folhetoDesktopUrl"] and status["sundayLeafletUrl"] == day["folhetoMobileUrl"]
    for line in ("[folheto] 2027-06-06 (desktop): ", "[folheto] 2027-06-13 (desktop): "):       # o pipeline procura estas linhas
        assert "\n" + line in "\n" + log and "\n" + line in "\n" + again, line
    assert "\n[folheto] 2027-06-20 " not in log, "folheto com conteúdo de outro mês não conta como publicado"
    print("PASSOU robô dos folhetos do começo ao fim: arquivo certo, link, PDF quebrado, outro mês e segunda passada igual")


def check_leaflet_on_special_days():
    """O folheto de um dia especial entra inteiro e passa em todas as verificações."""
    # 1º/1/2027: era lido e descartado em silêncio em toda atualização.
    text = leaflet("Cor litúrgica: branco — Formulário de Missa — Missal Romano, p.138-139",
                   "Irmãos eleitos segundo a presciência de Deus Pai", "O Senhor Jesus, que nos convida à mesa",
                   "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Bem-aventurada Virgem Maria I - MR., p.493\n"
                   "Mistério da fé e do amor!", "BÊNÇÃO FINAL - MR., p.139")
    entry = apply(date(2027, 1, 1), text, "2026/12/08-Povo-Deus-62-01_01_MARIA-MAE-DE-DEUS-Prova-Final.pdf")
    t = tapes_of(entry)
    assert entry["officialLeafletApplied"] and entry["officialVerifiedParts"] == [1, 2, 3, 4, 5], entry["officialVerifiedParts"]
    assert [x["page"] for x in entry["tapes"]] == ["430", "138", "493", "523", "139"], entry["quick"]
    assert t[1]["details"][0][0] == "Saudação F" and "Primeira fórmula, 2ª opção" in t[1]["details"][1][0]
    kept = copy.deepcopy(entry)
    assert not auto_fix.fix_entry("2027-01-01", entry) and not problems_of("2027-01-01", entry), "folheto seria descartado"
    assert entry == kept and rt.leaflet_complete(entry)

    # Cinzas: o folheto não traz Ato Penitencial porque o Missal o omite.
    ash = leaflet("Formulário de Missa — Missal Romano, p.163-166", ato="Neste dia omite-se.",
                  body="ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio da Quaresma IV - MR., p.462\nMistério da fé!",
                  blessing="ORAÇÃO SOBRE O POVO - MR., p.166")
    entry = apply(date(2027, 2, 10), ash)
    assert rt.leaflet_complete(entry) and not problems_of("2027-02-10", entry), entry["officialVerifiedParts"]
    assert tapes_of(entry)[1]["details"][1][0] == lc.ATO_OMITIDO_CINZAS and "Cinzas" in str(tapes_of(entry)[2]["details"])

    # Tríduo: o folheto da Sexta-feira Santa não preenche partes que o dia não tem.
    friday = apply(date(2027, 3, 26), leaflet("Formulário de Missa — Missal Romano, p.257-273", blessing="ORAÇÃO SOBRE O POVO - MR., p.273"))
    assert [x["page"] for x in friday["tapes"]] == ["—", "257", "—", "—", "—"], friday["quick"]
    assert rt.leaflet_complete(friday) and not problems_of("2027-03-26", friday)
    for day in (date(2027, 3, 21), date(2027, 3, 25), date(2027, 3, 27), date(2027, 3, 28)):
        entry = apply(day, leaflet())
        assert rt.leaflet_complete(entry) and not problems_of(day.isoformat(), entry), day
        assert {n for n, x in tapes_of(entry).items() if rt.absent_part(x)} == \
            {x["n"] for x in new_entry(day)["tapes"] if rt.absent_part(x)}, day

    # Folheto lido só em parte: o que foi reconhecido vale; o resto continua sugestão do Missal.
    partial = apply(date(2027, 6, 6), "SAUDAÇÃO INICIAL\n...\nORAÇÃO EUCARÍSTICA IV - MR., p.554\nMistério da fé!")
    t = tapes_of(partial)
    assert t[4]["page"] == "554" and t[4].get("verifiedByFolheto") and not partial["officialLeafletApplied"]
    assert t[1].get("suggestion") and t[2]["page"] == "392" and not problems_of("2027-06-06", partial), partial["quick"]
    # Oração sem a aclamação impressa: a Oração é oficial; só a aclamação é sugestão.
    silent = apply(date(2027, 6, 6), leaflet("Formulário de Missa — Missal Romano, p.392", body="ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio Comum I - MR., p.509"))
    assert rt.leaflet_complete(silent) and tapes_of(silent)[4]["details"][0] == ["Aclamação", "Mistério da fé! • sugestão"]
    assert not problems_of("2027-06-06", silent)
    # Folheto e calendário com páginas diferentes: mostra o aviso, não troca em silêncio.
    wrong = apply(date(2027, 6, 6), leaflet("Formulário de Missa — Missal Romano, p.170"))
    assert tapes_of(wrong)[2]["page"] == "392" and tapes_of(wrong)[2]["folhetoPageMismatch"] == "170"
    # Nem uma página de diferença passa: foi essa tolerância que escondeu o erro de 22/12/2026.
    for printed, span in (("393", "393"), ("391-393", "391 a 393"), ("391", "391")):
        near = tapes_of(apply(date(2027, 6, 6), leaflet(f"Formulário de Missa — Missal Romano, p.{printed}")))[2]
        assert near.get("folhetoPageMismatch") == span and not near.get("verifiedByFolheto"), (printed, near)
    # 2/2 no domingo: a fita fica na bênção das velas (671); o folheto pode imprimir só a Missa (673).
    for printed in ("671-675", "673-675"):
        candles = tapes_of(apply(date(2031, 2, 2), leaflet(f"Formulário de Missa — Missal Romano, p.{printed}")))[2]
        assert candles["page"] == "671" and candles.get("verifiedByFolheto") and "folhetoPageMismatch" not in candles, candles
    print("PASSOU folheto em dias especiais: 1º/1, Cinzas, Tríduo, Ramos, Páscoa, leitura parcial e página divergente")


# Primeira página da Missa impressa nos folhetos "O Povo de Deus" (nov/2025 a jan/2027).
PRINTED_FIRST_PAGE = {
    "2025-11-23": 425, "2025-11-30": 96, "2025-12-07": 103, "2025-12-14": 110, "2025-12-21": 116, "2025-12-25": 132,
    "2025-12-28": 134, "2026-01-01": 138, "2026-01-04": 144, "2026-01-11": 158, "2026-01-18": 384, "2026-01-25": 385,
    "2026-02-01": 386, "2026-02-08": 387, "2026-02-15": 388, "2026-02-18": 163, "2026-02-22": 170, "2026-03-01": 178,
    "2026-03-08": 186, "2026-03-15": 195, "2026-03-22": 204, "2026-03-29": 216, "2026-04-02": 246, "2026-04-03": 257,
    "2026-04-04": 275, "2026-04-05": 313, "2026-04-12": 321, "2026-04-19": 330, "2026-04-26": 337, "2026-05-03": 344,
    "2026-05-10": 351, "2026-05-17": 358, "2026-05-24": 378, "2026-05-31": 417, "2026-06-04": 420, "2026-06-07": 392,
    "2026-06-14": 393, "2026-06-21": 394, "2026-06-28": 740, "2026-07-05": 396, "2026-07-12": 397, "2026-07-19": 398,
    "2026-07-26": 399, "2026-08-02": 400, "2026-08-09": 401, "2026-08-16": 780, "2026-08-23": 403, "2026-08-30": 404,
    "2026-09-06": 405, "2026-09-13": 406, "2026-09-20": 407, "2026-09-27": 408, "2026-10-04": 409, "2026-10-11": 410,
    "2026-10-12": 827, "2026-10-18": 411, "2026-10-25": 412, "2026-11-01": 842, "2026-11-02": 848, "2026-11-08": 414,
    "2026-11-15": 415, "2026-11-22": 425, "2026-11-29": 96, "2026-12-06": 103, "2026-12-13": 110, "2026-12-20": 116,
    "2026-12-25": 132, "2026-12-27": 134, "2027-01-01": 138,
}
# Santos cujo título fica no pé de uma página e as orações, no alto da seguinte: a fita
# vai na das ORAÇÕES. O índice impresso do Missal traz a do título; usá-lo foi o erro de
# 22/12/2026. (MM-DD, primeira palavra marcante do nome, página das orações)
PRAYERS_ON_NEXT_PAGE = """
01-13 Hilário 662; 01-20 Sebastião 664; 01-22 Vicente 665; 01-28 Aquino 669; 02-02 Apresentação 671; 02-03 Oscar 676;
02-06 Miki 677; 02-08 Bakhita 678; 03-19 José 689; 03-25 Anunciação 693; 04-28 Montfort 703; 04-30 Pio 705;
06-05 Bonifácio 727; 06-08 Efrém 728; 06-19 Romualdo 731; 06-22 Fisher 733; 06-28 Irineu 737; 07-05 Zaccaria 745;
07-11 Bento 748; 07-20 Apolinário 753; 07-24 Charbel 757; 08-02 Eymard 765; 08-06 Transfiguração 768; 08-10 Lourenço 773;
08-14 Kolbe 777; 08-19 Eudes 783; 08-21 Pio 785; 08-23 Rosa 787; 08-25 Calazans 790; 09-09 Claver 798; 09-28 Ruiz 812;
10-12 Aparecida 827; 11-01 Todos 842; 11-15 Alberto 857; 11-16 Gertrudes 858; 11-23 Columbano 863; 12-06 Nicolau 869;
12-08 Imaculada 872; 12-10 Loreto 875; 12-12 Guadalupe 876; 12-21 Canísio 879; 12-26 Estêvão 880
"""


def check_safety_nets():
    """Proteções que só agem quando algo dá errado: em 23/12/2026 os robôs foram estragados de
    propósito, e nenhum teste passava por estas."""
    # Algarismo mal lido (786 por 386) só vale na centena ou na dezena; 827 e 826 são páginas diferentes.
    for printed, page, same in (("786", "386", True), ("336", "386", True), ("827", "826", False), ("386", "386", False),
                                ("736", "386", False), ("86", "386", False)):
        assert uf.misread_page(printed, page) is same, (printed, page)
    blurred = tapes_of(apply(date(2027, 6, 6), leaflet("Formulário de Missa — Missal Romano, p.792")))[2]      # a certa é a 392
    assert blurred["page"] == "392" and blurred.get("verifiedByFolheto") and "folhetoPageMismatch" not in blurred, blurred
    # Parte que o folheto não indica: fica a do Missal, como sugestão; sem página ou sem texto, não vira sugestão.
    rites = {"n": 1, "page": "430", "title": "Ritos Iniciais", "verifiedByFolheto": True, "notIndicated": True,
             "details": [["Saudação C", "Um"], ["Ato Penitencial — Primeira fórmula, 1ª opção • sugestão", "Dois"]]}
    assert uf._keep_as_suggestion(rites) and rites == {"n": 1, "page": "430", "title": "Ritos Iniciais", "suggestion": True, "details": [
        ["Saudação C • sugestão", "Um"], ["Ato Penitencial — Primeira fórmula, 1ª opção • sugestão", "Dois"]]}, rites
    preface = {"n": 3, "page": "509", "title": "Prefácio Comum I", "verifiedByFolheto": True}
    assert uf._keep_as_suggestion(preface) and preface == {"n": 3, "page": "509", "title": "Prefácio Comum I", "suggestion": True}
    for tape in ({"n": 1, "page": "430", "details": [["Saudação C", "Um"]]}, {"n": 1, "page": "430", "details": [["Saudação C", "Um"], ["Ato Penitencial", " "]]},
                 {"n": 3, "page": "—", "title": "Prefácio"}, {"n": 3, "page": "509", "title": "Prefácio a conferir"}, {"n": 4, "page": "?", "title": "Oração Eucarística"}):
        before = copy.deepcopy(tape)
        assert not uf._keep_as_suggestion(tape) and tape == before, tape
    # A página da Missa "confirmada no índice do Missal" é a da celebração, inteira (as três de Finados, por exemplo).
    for day, page, known in ((date(2027, 11, 2), "846 / 847 / 848", True), (date(2027, 11, 2), "846", False), (date(2027, 6, 6), "392", True),
                             (date(2027, 6, 6), "393", False), (date(2027, 6, 6), "—", False), (date(2027, 6, 6), "392 a", False)):
        assert uf.formulary_page_confirmed_in_missal(new_entry(day), page) is known, (day, page)
    # A Oração Eucarística V só tem uma aclamação (p. 566), mesmo que o folheto traga outra.
    fifth = tapes_of(apply(date(2027, 6, 6), leaflet("Formulário de Missa — Missal Romano, p.392", body="ORAÇÃO EUCARÍSTICA V - MR., p.564\nMistério da fé!")))[4]
    assert fifth["page"] == "564" and fifth["details"][0] == ["Aclamação", "Tudo isto é mistério da fé!"] and "Toda vez" in fifth["details"][1][1], fifth
    # Dia com folheto que continua com problema depois de corrigido: é refeito pelo Missal, guarda os links e avisa. Os outros ficam.
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 6, 5, 10, 0, tzinfo=tz)

    links = {"folhetoDesktopUrl": UPLOADS + "06_06-Prova-Final.pdf", "folhetoMobileUrl": UPLOADS + "06_06-Versao-Celular.pdf"}
    good = apply(date(2027, 6, 13), leaflet("Formulário de Missa — Missal Romano, p.393"))
    broken = dict(apply(date(2027, 6, 6), leaflet("Formulário de Missa — Missal Romano, p.392")), **links)
    tapes_of(broken)[4].update(page="999", title="Oração Eucarística que não existe")
    old = dict(copy.deepcopy(broken), label="Um dia que já passou")
    data = {"2027-06-04": old, "2027-06-06": broken, "2027-06-13": good}
    before, saved = copy.deepcopy(data), []
    keep = {name: getattr(auto_fix, name) for name in ("datetime", "load_js_object", "save_data")}
    try:
        auto_fix.datetime, auto_fix.load_js_object, auto_fix.save_data = Clock, lambda *a: data, saved.append
        with contextlib.redirect_stdout(io.StringIO()) as out:
            assert auto_fix.main() == 0
    finally:
        for name, value in keep.items():
            setattr(auto_fix, name, value)
    assert saved == [data] and data["2027-06-06"] == dict(auto_fix.fresh_entry(date(2027, 6, 6)), **links), data["2027-06-06"]["quick"]
    assert data["2027-06-04"] == before["2027-06-04"] and data["2027-06-13"] == before["2027-06-13"], "só o dia com problema muda"
    assert "::warning title=Folheto de 2027-06-06 descartado::" in out.getvalue() and "descartado" not in out.getvalue().replace("2027-06-06", "", 1).split("\n", 1)[1], out.getvalue()
    print("PASSOU proteções dos robôs: algarismo mal lido, parte que o folheto não indica, Oração V e dia refeito pelo Missal")


def check_leaflet_day_gate():
    """Dia com folheto: valor trocado por outro que também existe no Missal não vai ao ar, e o corretor o conserta.
    (Até 23/12/2026, com o folheto aplicado, o porteiro só conferia a cor, o tempo e a linha do título.)"""
    def refused(key, entry):
        cq.problems.clear()
        cq.check_calendar({key: entry})
        found = [x for x in cq.problems if key in x]
        cq.problems.clear()
        return found
    class Before(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 1, 1, 10, 0, tzinfo=tz)
    night = leaflet("Formulário de Missa — Missal Romano, p.128-129", body="ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio do Natal do Senhor I - MR., p.455\nMistério da fé!", blessing="BÊNÇÃO FINAL - MR., p.129")
    rng, days = random.Random(8), {}
    for day in (date(2027, 6, 6), date(2027, 1, 24), date(2027, 5, 9), date(2027, 6, 29), date(2027, 12, 25), date(2027, 11, 2)):
        days[day.isoformat()] = apply(day, printed_leaflet(day, rng)[0])
    days["2027-12-24"] = apply(date(2027, 12, 24), night, "2027/12/04-Povo-Deus-63-24_12_NATAL-Noite-Prova-Final.pdf")
    days["2028-12-24"] = apply(date(2028, 12, 24), leaflet("Formulário de Missa — Missal Romano, p.116", body="ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio do Advento II - MR., p.453\nMistério da fé!", blessing="BÊNÇÃO FINAL - MR., p.578"),
                              "2028/12/04-Povo-Deus-64-24_12_4o-Domingo-ADVENTO-Prova-Final.pdf")
    clock = cq.datetime
    try:
        cq.datetime = Before
        for key, good in days.items():
            assert not refused(key, good), refused(key, good)
            fixed = copy.deepcopy(good)
            assert not auto_fix.fix_entry(key, fixed) and fixed == good, key
            other = new_entry(date(2027, 8, 15))               # valores de outro dia, todos verdadeiros
            for field in ("celebration", "grade", "saint", "liturgicalNote"):
                if good[field] == other[field]:
                    continue
                wrong = dict(copy.deepcopy(good), **{field: other[field]})
                assert refused(key, wrong), (key, field)
                assert auto_fix.fix_entry(key, wrong) and wrong == good, (key, field, wrong[field])
            for change in ({"page": "999"}, {"title": "Ritos da Comunhão"}, {"page": "—", "notIndicated": True}):       # Ritos Iniciais: a página e o título são sempre os mesmos
                wrong = copy.deepcopy(good)
                wrong["tapes"][0].update(change)
                wrong["quick"] = rt.quick_from_tapes(wrong["tapes"])
                assert refused(key, wrong) and auto_fix.fix_entry(key, wrong) and wrong == good, (key, change)
            for change in ({"page": "781"}, {"title": other["tapes"][1]["title"]}, {"page": "781", "title": other["tapes"][1]["title"]}):
                wrong = copy.deepcopy(good)
                wrong["tapes"][1].update(change)
                wrong["quick"] = rt.quick_from_tapes(wrong["tapes"])
                assert refused(key, wrong), (key, change)
                assert auto_fix.fix_entry(key, wrong) and not refused(key, wrong), (key, change, refused(key, wrong))
                assert [t["page"] for t in wrong["tapes"]][2:4] == [t["page"] for t in good["tapes"]][2:4], "o que o folheto trouxe nas outras fitas fica"
            for n, page in ((3, "475"), (4, "632"), (5, "583"), (3, "999"), (4, "999"), (5, "999")):      # a página de outro, com o título deste
                wrong = copy.deepcopy(good)
                if wrong["tapes"][n - 1]["page"] == page or rt.absent_part(wrong["tapes"][n - 1]):
                    continue
                wrong["tapes"][n - 1]["page"] = page
                wrong["quick"] = rt.quick_from_tapes(wrong["tapes"])
                assert refused(key, wrong), (key, n, page, wrong["tapes"][n - 1]["title"])
    finally:
        cq.datetime = clock
    # Todo par que o leitor sabe escrever o porteiro aceita (senão um folheto certo seria recusado).
    plain, own = date(2027, 6, 6), new_entry(date(2027, 6, 6))["tapes"]
    for title, page, subtitle, _ in uf._preface_rows():
        assert cq.known_pair(3, page, title + (f" — {subtitle}" if subtitle else ""), plain, own[2]), (title, page)
    for page, title in rt.OE_BY_PAGE.items():
        assert cq.known_pair(4, page, title, plain, own[3]), page
        if page in uf.OE_OWN_PREFACE:
            assert cq.known_pair(3, page, uf.leaflet_oe_prefacio(f"{title.split(' — ')[0].upper()} - {title.partition(' — ')[2]} - MR., p.{page}\n" + " ".join(x for pages, phrases in uf.OE_PHRASES if page in pages for x in phrases))[0][0], plain, own[2]), page
    for page, name, _ in rt.BLESSING_OPENINGS:
        assert cq.known_pair(5, page, "Bênção Solene — " + name, plain, own[4]) and not cq.known_pair(5, "999", "Bênção Solene — " + name, plain, own[4]), name
    # O botão "Folheto" nunca abre o folheto de outro dia.
    for name in ("2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Prova-Final-2.pdf", "2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Versao-celular.pdf", "2027/06/Povo%20de%20Deus%2006_06.pdf",
                 "2027/05/OPD-06-06.pdf", "2027/05/40-1-06_06-Povo-Deus.pdf", "2027/06/33-1-Povo-Deus-6_6.pdf"):
        assert rt.link_of_day(UPLOADS + name, date(2027, 6, 6)) and not rt.link_of_day(UPLOADS + name, date(2027, 6, 13)), name
    good, other = days["2027-06-06"], UPLOADS + "2027/06/41-Povo-Deus-62-13_06_11o-Domingo-TC-Prova-Final.pdf"
    for field in ("folhetoUrl", "folhetoDesktopUrl", "folhetoMobileUrl"):
        wrong = dict(copy.deepcopy(good), **{field: other})
        cq.problems.clear()
        cq.check_data({"2027-06-06": wrong}, {"availableThrough": "2027-06-06"})
        assert any("folheto de outro dia" in x for x in cq.problems), (field, cq.problems)
        assert auto_fix.drop_wrong_links("2027-06-06", wrong) and field not in wrong and not auto_fix.drop_wrong_links("2027-06-06", wrong), field
    for status, ok in (({"sundayLeafletDate": "2027-06-06", "sundayLeafletUrl": good["folhetoUrl"]}, True), ({"sundayLeafletDate": "2027-06-06", "sundayLeafletMobileUrl": other}, False),
                       ({"sundayLeafletDate": "2027-06-05", "sundayLeafletUrl": UPLOADS + "2027/06/05_06.pdf"}, False)):
        cq.problems.clear()
        cq.check_data({"2027-06-06": good}, dict(status, availableThrough="2027-06-06"))
        assert (not cq.problems) is ok, (status, cq.problems)
    cq.problems.clear()
    print(f"PASSOU porteiro nos dias com folheto: {len(days)} dias, nome, grau, santo, observação, Missa, pares de página e título, e o link do próprio dia")


def check_reader_and_gate():
    """Tudo o que o leitor pode aceitar num folheto, em qualquer dia, o porteiro aceita: senão, o folheto inteiro ficaria de fora.
    (A bênção do Natal pela página da Missa da Aurora, p. 131, no folheto de 25/12.)"""
    import check_quality as cq
    texts = [None] + [(page, name) for page, name, _ in rt.BLESSING_OPENINGS]
    pages = [None, *map(str, range(578, 594)), *rt.OWN_BLESSINGS]
    first, tried = date(2027, 12, 1), 0
    for day in (first + timedelta(days=n) for n in range(366)):
        own = tapes_of(lc.build_entry(day))
        readings = [{"page": page, "text": text, "wrong": None} for page in pages for text in texts]
        pairs = {(5, page, uf.blessing_title(b, page, day)) for b in readings for page in [uf.blessing_page(b, own[5])] if page}
        if day == first:
            pairs |= {(4, page, title) for page, title in rt.OE_BY_PAGE.items()}
            pairs |= {(3, page, f"{title} — {subtitle}" if subtitle else title) for title, page, subtitle, *_ in uf._preface_rows()}
        refused = sorted(x for x in pairs if not cq.known_pair(x[0], x[1], x[2], day, own[x[0]]))
        assert not refused, f"{day}: o leitor aceita e o porteiro recusa {refused[:4]}"
        tried += len(pairs)
    print(f"PASSOU leitor e porteiro de acordo: {tried} pares de página e título que um folheto pode trazer, em cada dia de um ano")


def check_robot_portrait():
    """Tudo o que os robôs escrevem em situações sempre iguais, palavra por palavra (o que ninguém pensou em testar)."""
    import retrato_robos
    changed = retrato_robos.differences()
    assert not changed, "\n".join(changed[:6]) + "\nMudou de propósito? python scripts/retrato_robos.py --gravar, e ler a diferença no Git."
    print("PASSOU retrato dos robôs: folhetos, bênçãos, devoções, consertos e status como foram conferidos")


def check_saved_copy():
    """A cópia salva no aparelho (sw.js): rede, sinal fraco, servidor com erro, sem espaço, sem internet."""
    run = subprocess.run(["node", str(ROOT / "scripts" / "test_sw.cjs")], capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "AUDIT_ORIGIN"})
    assert run.returncode == 0, "\n".join(x for x in (run.stdout + run.stderr).splitlines() if not x.startswith("OK "))[:1500]
    print(run.stdout.strip().splitlines()[-1])


def check_prayer_pages():
    """A fita da Missa vai na página onde começam as orações, a mesma que o folheto imprime."""
    for key, first in PRINTED_FIRST_PAGE.items():
        page = tapes_of(new_entry(date.fromisoformat(key)))[2]["page"]
        assert str(first) in page.split(" / "), f"{key}: folheto imprime {first} e o calendário traz {page}"
    saints = json.loads((ROOT / "scripts" / "santos_paginas_missal.json").read_text(encoding="utf-8"))
    index = json.loads((ROOT / "missal-calendar-index.json").read_text(encoding="utf-8"))["sanctoral"]
    listed = [item.split() for item in PRAYERS_ON_NEXT_PAGE.replace("\n", " ").split(";")]
    assert len(listed) == 42
    for day, word, page in listed:
        found = {k: v for k, v in saints.items() if k.startswith(day + "|") and word in k}
        assert list(found.values()) == [page], (day, word, page, found)
        for x in index.get(day, []):
            if word in x["name"] and x.get("page"):
                assert x["page"] == page, (day, x)
    print(f"PASSOU página das orações: {len(PRINTED_FIRST_PAGE)} folhetos reais e {len(listed)} santos com o título na página anterior")


def check_rite_texts():
    """Saudação, Ato Penitencial e aclamação guardados: o texto inteiro do Missal, nunca um pedaço."""
    raw = (ROOT / "data.js").read_text(encoding="utf-8")
    stored = json.JSONDecoder().raw_decode(raw[raw.index("{"):])[0]
    assert all(uf.response_for_acclamation(said) == answer and "“" not in answer for said, answer in rt.ACLAMACOES.items())

    def problems_with(changed):
        cq.problems.clear()
        cq.check_data(changed, {"availableThrough": min(changed)})
        found = list(cq.problems)
        cq.problems.clear()
        return found
    assert not problems_with(stored), problems_with(stored)[:5]
    # Texto trocado ou código perdido no meio de um dia não vai ao ar.
    key = next(k for k in stored if stored[k]["tapes"][3].get("details", [["", ""]])[0][0].startswith("Aclamação"))
    for n, row, text in ((0, 0, "Outra coisa"), (0, 1, "Outra coisa"), (3, 0, "Outra coisa"), (3, 1, "Outra coisa"), (2, 0, "Prefácio <img src=x>"), (2, 0, "1999"), (1, 0, "—")):
        wrong = {key: copy.deepcopy(stored[key])}
        wrong[key]["tapes"][n]["details"][row][1] = text
        assert problems_with(wrong), (key, n, row, text)
    wrong = {key: copy.deepcopy(stored[key])}
    wrong[key]["tapes"][2]["details"] = []
    assert problems_with(wrong), "fita sem explicação"
    for n, row in ((0, 0), (0, 1), (3, 0), (3, 1)):         # Saudação, Ato Penitencial, aclamação e resposta não podem sumir da explicação
        wrong = {key: copy.deepcopy(stored[key])}
        del wrong[key]["tapes"][n]["details"][row]
        assert problems_with(wrong), (key, n, row, "linha perdida")
    print(f"PASSOU textos dos ritos: {len(stored)} dias iguais ao Missal, sem trecho cortado")


def check_calendar_portrait():
    """Nenhum dia de 2027 a 2030 muda sem que a mudança apareça, dia por dia, no commit."""
    changed = calendar_snapshot.differences()
    assert not changed, (f"{len(changed)} dia(s) diferente(s) do calendário conferido; se a mudança for de propósito, confira "
                         "cada dia e rode: python scripts/calendar_snapshot.py --gravar. Primeiros: ", changed[:4])
    print("PASSOU retrato do calendário: 4 anos iguais aos conferidos, dia por dia")


def check_data_size():
    """O data.js não cresce para sempre: fica o último ano, mais os dias usados nos testes."""
    today = date(2029, 7, 10)
    data = {(date(2026, 9, 30) + timedelta(days=n)).isoformat(): {} for n in range((today - date(2026, 9, 30)).days + 41)}
    dropped = generate_daily.drop_old_dates(data, today)
    kept = sorted(data)
    assert dropped[0] == "2027-01-01" and dropped[-1] == "2028-06-04" and kept[93] == "2028-06-05", (dropped[0], dropped[-1], kept[93])
    assert len(data) == 93 + 400 + 41 and generate_daily.drop_old_dates(data, today) == [], len(data)
    assert not generate_daily.drop_old_dates({k: {} for k in kept if k >= "2028-06-05"}, today)
    print("PASSOU tamanho dos dados: no máximo um ano para trás, em qualquer ano")


def check_votive_days():
    """Quando a Missa votiva pode (Instrução Geral do Missal, n. 374 a 376), dia por dia."""
    for day, want in ((date(2027, 1, 1), "nao"), (date(2027, 1, 4), "pastoral"), (date(2026, 12, 30), "nao"),
                      (date(2026, 12, 15), "pastoral"), (date(2026, 12, 18), "nao"), (date(2027, 2, 10), "nao"),
                      (date(2027, 2, 15), "nao"), (date(2027, 3, 22), "nao"), (date(2027, 3, 26), "nao"),
                      (date(2027, 3, 30), "nao"), (date(2027, 4, 6), "pastoral"), (date(2027, 6, 7), "sim"),
                      (date(2027, 8, 4), "pastoral"), (date(2027, 8, 6), "nao"), (date(2027, 8, 8), "nao"),
                      (date(2027, 11, 2), "nao"), (date(2027, 1, 20), "sim")):
        got, reason = votive.votive_allowed(day, new_entry(day))
        assert got == want and bool(reason) == (want != "sim"), (day, got, reason)
    today = date(2027, 6, 26)
    for md, want in (((6, 26), today), ((6, 27), date(2027, 6, 27)), ((6, 25), date(2028, 6, 25)), (None, today)):
        assert votive.next_occurrence(md, today) == want, md
    # Cada tipo de devoção com a página do seu Comum; Nossa Senhora e mártires mudam com o tempo.
    pages = {kind: votive.page_for(kind, "Tempo Comum")[0] for kind in votive.KINDS}
    assert pages == {"nsra": "892", "trindade": "1131", "martir": "911", "virgem_martir": "919", "abade": "949", "monge": "950",
                     "misericordia": "954", "misericordia_religiosa": "954", "santa_mulher": "957", "pastor": "927", "doutor": "936"}, pages
    assert [votive.page_for("nsra", s)[0] for s in ("Advento", "Natal", "Páscoa")] == ["900", "902", "903"]
    assert votive.page_for("martir", "Páscoa")[0] == "916"
    # Santos do Martirológio (n. 355b): no Advento até 16/12 e no Tempo Pascal pode-se escolher a Missa deles.
    # Santo Expedito não está no Martirológio atual; em 11/8 é memória obrigatória (Santa Clara).
    now = votive.compute(date(2027, 1, 1))
    assert [now[k]["allowed"] for k in ("barbara", "gianna", "onofre", "expedito", "filomena")] == \
        ["sim", "sim", "sim", "pastoral", "pastoral"], now
    assert votive.compute(date(2033, 1, 1))["barbara"]["allowed"] == "nao"          # domingo
    # Comemoração (n. 355a): na Quaresma, de 17 a 24/12 e na Oitava do Natal a Missa é a do dia.
    with contextlib.redirect_stdout(io.StringIO()):
        rows = build_devotions.compute_saints(date(2027, 1, 1))
    only_collect = {x["dm"]: x["allowed"] for x in rows if "só a comemoração" in x["reason"]}
    assert set(only_collect.values()) == {"nao"} and {"23/02", "17/03", "21/12", "29/12"} <= set(only_collect), only_collect
    # Dois santos no mesmo dia: em 5/6/2028 Maria, Mãe da Igreja, tira São Bonifácio (n. 376, só por necessidade).
    with contextlib.redirect_stdout(io.StringIO()):
        other = next(x for x in build_devotions.compute_saints(date(2028, 1, 1)) if x["n"].startswith("São Bonifácio"))
    assert other["allowed"] == "pastoral" and "outra memória" in other["reason"], other
    print("PASSOU Missas votivas: em que dias podem, próxima data e página de cada Comum")


def check_votive_tab_later():
    """Aba Missas votivas com o arquivo do robô de dias atrás (meia-noite ou celular sem internet)."""
    made = date(2026, 12, 11)
    with contextlib.redirect_stdout(io.StringIO()):
        tab = build_devotions.build(made)
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    code = html[html.index("function devotionLine(v,info){"):html.index("var MESES=")]
    want = {}
    for n in range(0, 41):
        day = made + timedelta(days=n)
        now = votive.compute(day)
        want[day.isoformat()] = {k: [now[k][x] for x in ("allowed", "reason", "season", "page", "form")]
                                 for k in ("nazare", "paieterno")}
    program = f"const window={{MISSAL_DEVOCOES:{json.dumps(tab, ensure_ascii=False)}}},WANT={json.dumps(want, ensure_ascii=False)};" + """
let TODAY; const brasiliaTodayKey=()=>TODAY;
""" + code + """
const same=(a,b,x)=>{if(JSON.stringify(a)!==JSON.stringify(b)) throw Error(x+" veio: "+JSON.stringify(a)+" | era: "+JSON.stringify(b));};
const all=window.MISSAL_DEVOCOES;
for(const day of Object.keys(WANT)){
  TODAY=day;
  for(const id of Object.keys(WANT[day])){
    const x=devotionToday(all.devotions[id]); same([x.allowed,x.reason,x.season,x.page,x.form],WANT[day][id],day+" "+id);
    if(!devotionLine(null,x).when.startsWith("Hoje · ")) throw Error(day+" "+id);
  }
}
TODAY="2026-12-14";
const lucia=all.saints.find(x=>x.n.startsWith("Santa Luzia"));
same(devotionLine(null,lucia).when,"Última data: domingo, 13/12/2026 · Advento","Santa Luzia no dia seguinte");
same(devotionLine(null,all.devotions.barbara).when,"Próxima data: sábado, 04/12/2027 · Advento","Santa Bárbara");
TODAY="2027-03-01";
same(devotionLine(null,devotionToday(all.devotions.nazare)).when,"Conferido em: sexta-feira, 11/12/2026 · Advento","meses sem internet");
"""
    run_node(program)
    print("PASSOU aba Missas votivas: fala do dia de hoje também com o arquivo de ontem ou sem internet")


def check_new_memorials():
    """Memórias inscritas depois da impressão do Missal de 2023: no dia, na aba e uma vez só."""
    for day, name, ident in ((date(2028, 9, 5), "Santa Teresa de Calcutá", "calcuta"),
                             (date(2028, 10, 9), "São João Henrique Newman", "newman")):
        entry = new_entry(day)
        assert name in entry["saint"].split("; ") and entry["grade"] == "Memória facultativa", entry["saint"]
        assert next(d for d in votive.DEVOTIONS if d[0] == ident)[1].startswith(name + ",")
    with contextlib.redirect_stdout(io.StringIO()):
        tab = build_devotions.build(date(2028, 1, 1))
    twice = {lc.short_name(d["name"]) for d in tab["devotions"].values()} & {lc.short_name(x["n"]) for x in tab["saints"]}
    assert not twice, twice
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    code = html[html.index("function saintLineText(d){"):html.index("function formatDetailValue(value){")]
    program = """const nodes={v3Saint:{},v3SaintName:{}};const document={getElementById:k=>nodes[k]};const window={MISSAL_DEVOCOES:TAB};
""" + code + """
const line=(k,d)=>{renderSaintLine(d,k);const t=nodes.v3SaintName.textContent;if(!saintDisplayName(d,k).includes(t)) throw Error("copiado: "+saintDisplayName(d,k)+" | na tela: "+t);return t;};
const same=(a,b)=>{if(a!==b) throw Error("veio: "+a+" | era: "+b);};
same(line("2028-09-05",A),"Santa Teresa de Calcutá");
same(line("2028-10-09",B),B.saint);
same(line("2028-11-27",{celebration:"x",saint:"—"}),"Nossa Senhora das Graças (Medalha Milagrosa)");
same(line("2028-12-04",{celebration:"x",saint:"São João Damasceno"}),"São João Damasceno; Santa Bárbara, virgem e mártir");
same(saintDisplayName({celebration:"x",saint:"—"},"2028-11-28"),"Sem memória litúrgica própria neste dia");
"""
    data = "".join(f"const {n}={json.dumps(v, ensure_ascii=False)};" for n, v in
                   (("TAB", tab), ("A", new_entry(date(2028, 9, 5))), ("B", new_entry(date(2028, 10, 9)))))
    run_node(data + program)
    print("PASSOU memórias novas: Santa Teresa de Calcutá e São João Henrique Newman no dia certo, sem nome repetido")


def check_refresh():
    """Correção no calendário chega também aos dias que já estavam prontos."""
    fresh = auto_fix.fresh_entry(date(2027, 2, 2))
    old = copy.deepcopy(fresh)
    old["tapes"][4]["page"], old["tapes"][1]["details"], old["autoReview"] = "999", [], {"reviewed": True}
    new, changed = auto_fix.refresh_day("2027-02-02", old)
    assert changed and new["tapes"] == fresh["tapes"] and new["autoReview"] == {"reviewed": True}, changed
    assert auto_fix.refresh_day("2027-02-02", new) == (new, []), "deve ser idempotente"
    print("PASSOU dias já prontos: seguem o calendário atual do Missal")


def check_christmas_leaflets():
    """24 e 25/12: o folheto entra sem apagar as páginas das outras Missas."""
    night = leaflet("Formulário de Missa — Missal Romano, p.128-129",
                    "A graça de nosso Senhor Jesus Cristo, o amor do Pai", "",
                    "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio do Natal do Senhor I - MR., p.455\nMistério da fé!",
                    "BÊNÇÃO FINAL - MR., p.129")
    name = "2026/12/05-Povo-Deus-62-24_12_NATAL-Noite-Prova-Final.pdf"
    entry = apply(date(2026, 12, 24), night, name)
    t = tapes_of(entry)
    # O folheto é o da Missa da Noite (pág. 128, bênção na 129), não o da Vigília (126).
    assert (t[2]["page"], t[3]["page"], t[5]["page"]) == ("124 / 128", "453 / 455", "578 / 129"), entry["quick"]
    assert {"Manhã", "Noite de Natal", "Vigília do Natal"} == {r[0] for r in t[2]["details"]}, t[2]["details"]
    assert "579" in str(t[5]["details"]) and "Manhã" in str(t[4]["details"]) and 2 in entry["officialVerifiedParts"]
    # Título, observação e página falam da mesma Missa.
    assert entry["celebration"] == "24 de dezembro — Féria privilegiada do Advento / Noite de Natal", entry["celebration"]
    assert "Missa da Noite de Natal" in entry["liturgicalNote"] and "pág. 126" in entry["liturgicalNote"], entry["liturgicalNote"]
    assert not problems_of("2026-12-24", entry) and not auto_fix.fix_entry("2026-12-24", copy.deepcopy(entry))
    vigil = apply(date(2026, 12, 24), leaflet("Formulário de Missa — Missal Romano, p.126-127",
                  body="ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio do Natal do Senhor I - MR., p.455\nMistério da fé!"),
                  "2026/12/05-Povo-Deus-62-24_12_NATAL-Vigilia-Prova-Final.pdf")
    t = tapes_of(vigil)
    assert (t[2]["page"], t[3]["page"], t[5]["page"]) == ("124 / 126", "453 / 455", "578 / 579"), vigil["quick"]
    assert t[2].get("verifiedByFolheto") and not problems_of("2026-12-24", vigil)
    assert vigil["celebration"].endswith("/ Vigília do Natal") and "Vigília de Natal" in vigil["liturgicalNote"], vigil["celebration"]
    again = copy.deepcopy(entry)
    uf.update_entry(again, night, UPLOADS + name)
    assert again == entry, "reler o mesmo folheto não pode mudar o dia"
    # 24/12 no domingo (2028): o folheto é o do 4º Domingo do Advento.
    sunday = apply(date(2028, 12, 24), leaflet("Formulário de Missa — Missal Romano, p.116",
                   body="ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio do Advento II - MR., p.453\nMistério da fé!",
                   blessing="BÊNÇÃO FINAL - MR., p.578"), "2028/12/04-Povo-Deus-64-24_12_4o-Domingo-ADVENTO-Prova-Final.pdf")
    t = tapes_of(sunday)
    assert (t[2]["page"], t[3]["page"], t[5]["page"]) == ("116 / 126", "453 / 455", "578 / 579"), sunday["quick"]
    assert rt.leaflet_complete(sunday) and not problems_of("2028-12-24", sunday)
    # 25/12: continua dizendo qual página é de qual Missa.
    day = apply(date(2026, 12, 25), leaflet("Formulário de Missa — Missal Romano, p.132-133",
                body="ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio do Natal do Senhor III - MR., p.457\nMistério da fé e do amor!",
                blessing="BÊNÇÃO FINAL - MR., p.133"), "2026/12/06-Povo-Deus-62-25_12_NATAL-Dia-Prova-Final-1.pdf")
    t = tapes_of(day)
    assert t[2]["page"] == "128 / 130 / 132" and "Missa da Aurora" in str(t[2]["details"]), t[2]
    assert t[5]["page"] == "133" and "129 e 131" in str(t[5]["details"]) and not problems_of("2026-12-25", day), t[5]
    print("PASSOU Natal: folhetos de 24 e 25/12 sem apagar as páginas das outras Missas (também quando 24/12 é domingo)")


def check_leaflet_alert():
    """Folheto que saiu e não entrou por completo: o aviso vale para qualquer dia da semana."""
    class Clock(cfc.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 28, 9, 0, tzinfo=tz)

    data = {k: new_entry(date.fromisoformat(k)) for k in ("2026-12-31", "2027-01-01", "2027-01-03")}
    data["2027-01-01"] = apply(date(2027, 1, 1), leaflet("Formulário de Missa — Missal Romano, p.138"))
    status = {"availableThrough": "2026-12-29", "sundayPreview": "2027-01-03"}
    real, load = cfc.datetime, cfc.load
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as found:
        pass
    os.environ["FOLHETOS_ENCONTRADOS"] = found.name

    def run():
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cfc.main()
        return code, out.getvalue()

    try:
        cfc.datetime = Clock
        cfc.load = lambda path: status if path.name == "status.js" else data
        code, out = run()
        assert code == 2 and "2027-01-03" in out, out          # só falta sair o folheto do domingo
        Path(found.name).write_text("2026-12-31 https://example.org/31_12.pdf\n", encoding="utf-8")
        code, out = run()
        assert code == 1 and "2026-12-31" in out, out          # saiu um folheto de quinta-feira e não entrou
        Path(found.name).write_text("", encoding="utf-8")
        data["2027-01-03"] = apply(date(2027, 1, 3), "ORAÇÃO EUCARÍSTICA III - MR., p.545")
        code, out = run()
        assert code == 1 and "Ritos Iniciais" in out, out      # entrou só em parte
        data["2027-01-03"] = apply(date(2027, 1, 3), leaflet("Formulário de Missa — Missal Romano, p.144"))
        code, out = run()
        assert code == 0 and "2027-01-01" in out, out
        data["2027-01-03"] = apply(date(2027, 1, 3), leaflet("Formulário de Missa — Missal Romano, p.158"))
        code, out = run()
        assert code == 1 and "158" in out, out                 # página da Missa diferente da do calendário
        # Véspera do domingo sem folheto: aviso a partir das 8h do sábado; antes, não.
        data["2027-01-03"] = new_entry(date(2027, 1, 3))
        for when, expected in (((2027, 1, 2, 7), 2), ((2027, 1, 2, 8), 3), ((2027, 1, 3, 0), 3)):
            class Eve(cfc.datetime):
                @classmethod
                def now(cls, tz=None, when=when):
                    return cls(*when, 5, tzinfo=tz)
            cfc.datetime = Eve
            code, out = run()
            assert code == expected and (code != 3 or "03/01/2027" in out), (when, code, out)
            cfc.datetime = Clock
    finally:
        cfc.datetime, cfc.load = real, load
        os.environ.pop("FOLHETOS_ENCONTRADOS", None)
        os.unlink(found.name)
    always = [d for d in (date(2027, 1, 1) + timedelta(n) for n in range(365)) if cfc.always_has_leaflet(d) and d.weekday() != 6]
    assert [f"{d:%d/%m}" for d in always] == ["01/01", "10/02", "25/03", "26/03", "27/03", "27/05", "12/10", "02/11", "24/12", "25/12"], always
    print("PASSOU aviso de folheto: dia de semana, domingo, leitura parcial, página divergente e folheto que não saiu")


def check_votive_rules():
    """Aba Missas votivas: regras do Missal e lista da página iguais às do robô."""
    def allowed(*ymd):
        return votive.votive_allowed(date(*ymd), new_entry(date(*ymd)))[0]

    for ymd, want in (((2027, 11, 2), "nao"), ((2027, 11, 3), "sim"), ((2027, 2, 10), "nao"), ((2027, 3, 26), "nao"),
                      ((2027, 6, 24), "nao"), ((2027, 12, 1), "pastoral"), ((2027, 12, 20), "nao"),
                      ((2027, 12, 29), "nao"), ((2027, 1, 5), "pastoral"), ((2027, 4, 14), "pastoral")):
        assert allowed(*ymd) == want, (ymd, allowed(*ymd), want)
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    start = html.index("var VOTIVE=[") + len("var VOTIVE=")
    page = {v["id"]: v for v in json.loads(html[start:html.index("];", start) + 1]) if v.get("id")}
    assert set(page) == {d[0] for d in votive.DEVOTIONS}, set(page) ^ {d[0] for d in votive.DEVOTIONS}
    for ident, name, md, kind in votive.DEVOTIONS:
        color, preface, blessing = votive.KINDS[kind]
        number, form = votive.page_for(kind, "Tempo Comum")
        item = page[ident]
        got = (item["t"], item["c"], item["f"], item["d"], [(t["page"], t["title"]) for t in item["tapes"] if t["n"] in (2, 3, 5)])
        want = (name, color, form, f"{md[1]:02d}/{md[0]:02d}" if md else "",
                [(number, f"{name} — {form}"), (preface[1], preface[0]), blessing])
        assert got == want, (ident, got, want)
    # Santos com prefácio e bênção próprios (estavam trocados na aba até 22/12/2026).
    import build_devotions as bd
    saints = {x["k"]: x for x in bd.compute_saints(date(2027, 1, 1))}
    for key, want in {"05-01": ("706", "707", "581", "Branca"), "06-24": ("734", "735", "587", "Branca"),
                      "08-05": ("766", "493", "585", "Branca"), "09-12": ("798", "493", "585", "Branca"),
                      "11-18": ("858", "498", "586", "Branca")}.items():
        row = saints[key]
        assert (row["p"], row["pf"]["page"], row["b"]["page"], row["c"]) == want, (key, row)
    print(f"PASSOU Missas votivas: regras do Missal e {len(page)} devoções iguais na página e no robô")


def check_domain_alert():
    """Aviso de renovação do domínio: lê a validade e só reclama a partir de 45 dias."""
    answer = {"events": [{"eventAction": "registration", "eventDate": "2026-11-10T00:00:00Z"},
                         {"eventAction": "expiration", "eventDate": "2027-11-10T00:00:00Z"}]}
    expires = check_domain.expiration(answer)
    assert check_domain.DOMAIN == "missaldiario.com.br" and expires == date(2027, 11, 10), (check_domain.DOMAIN, expires)
    assert check_domain.expiration({}) is None
    for today, code, text in ((date(2027, 9, 25), 0, "em dia até 10/11/2027"), (date(2027, 9, 26), 1, "vence em 45 dia(s)"),
                              (date(2027, 11, 11), 1, "venceu em 10/11/2027")):
        got = check_domain.message(expires, today)
        assert got[0] == code and text in got[1], got
    print("PASSOU aviso de renovação do domínio: 45 dias antes e depois de vencido")


def check_page_choices():
    """A página, nos dias especiais: 24/12 (também no domingo) e partes que não existem."""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    start = html.index("function getDisplayEntry(dateKey){")
    code = html[start:html.index('document.getElementById("dec24MassChoice")?.addEventListener', start)]
    ready = html[html.index("function sundayLeafletReady(item){"):html.index("function getSundayPreview(){")]
    ready += html[html.index("  function noMass(d){"):html.index("  function kindOf(t,d){")]
    natal = "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio do Natal do Senhor I - MR., p.455\nMistério da fé!"
    night = apply(date(2026, 12, 24), leaflet("Formulário de Missa — Missal Romano, p.128", body=natal, blessing="BÊNÇÃO FINAL - MR., p.129"),
                  "2026/12/05-Povo-Deus-62-24_12_NATAL-Noite-Prova-Final.pdf")
    sunday = apply(date(2034, 12, 24), leaflet("Formulário de Missa — Missal Romano, p.116", blessing="BÊNÇÃO FINAL - MR., p.578",
                   body="ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio do Advento II - MR., p.453\nMistério da fé!"),
                   "2034/12/04-Povo-Deus-70-24_12_4o-Domingo-ADVENTO-Prova-Final.pdf")
    data = {"2026-12-24": night, "2027-12-24": new_entry(date(2027, 12, 24)), "2028-12-24": new_entry(date(2028, 12, 24)),
            "2034-12-24": sunday,
            "2027-03-26": apply(date(2027, 3, 26), leaflet("Formulário de Missa — Missal Romano, p.257")),
            "2027-03-27": apply(date(2027, 3, 27), leaflet()),
            "2027-06-06": apply(date(2027, 6, 6), "ORAÇÃO EUCARÍSTICA IV - MR., p.554")}
    checks = r"""
const quick=(k,c)=>{december24Choice=c;const d=getDisplayEntry(k);if(!d.tapes.every(t=>t.details.length>0)) throw Error(k+" fita sem detalhe");
  return [d.celebration,d.color,d.quick,"folheto "+d.tapes.filter(t=>t.verifiedByFolheto).map(t=>t.n).join("")].join(" | ");};
const want={
 "2026-12-24 null":data["2026-12-24"].celebration+" | Roxa de manhã / Branca à tarde | 430 → 124 / 128 → 453 / 455 → 523 → 578 / 129 | folheto 12345",
 "2026-12-24 morning":"24 de dezembro — Missa da manhã | Roxa | 430 → 124 → 453 → 545 → 578 | folheto ",
 "2026-12-24 vigil":"Natal do Senhor — Missa da Noite | Branca | 430 → 128 → 455 → 523 → 129 | folheto 12345",
 "2027-12-24 morning":"24 de dezembro — Missa da manhã | Roxa | 430 → 124 → 453 → 545 → 578 | folheto ",
 "2027-12-24 vigil":"Vigília do Natal do Senhor | Branca | 430 → 126 → 455 → 545 → 579 | folheto ",
 "2028-12-24 morning":"4º Domingo do Advento | Roxa | 430 → 116 → 453 → 545 → 578 | folheto ",
 "2028-12-24 vigil":"Vigília do Natal do Senhor | Branca | 430 → 126 → 455 → 545 → 579 | folheto ",
 "2034-12-24 morning":"4º Domingo do Advento | Roxa | 430 → 116 → 453 → 523 → 578 | folheto 12345",
 "2034-12-24 vigil":"Vigília do Natal do Senhor | Branca | 430 → 126 → 455 → 545 → 579 | folheto "};
for(const k in want){const [day,choice]=k.split(" ");const got=quick(day,choice==="null"?null:choice);if(got!==want[k]) throw Error(k+"\n  veio: "+got+"\n  era:  "+want[k]);}
if(!sundayLeafletReady(data["2027-03-26"])) throw Error("Sexta-feira Santa com folheto não seria liberada antes");
if(!sundayLeafletReady(data["2027-03-27"])) throw Error("Vigília Pascal com folheto não seria liberada antes");
if(sundayLeafletReady(data["2027-06-06"])) throw Error("Folheto incompleto liberado antes da hora");
for(const k in data) if(noMass(data[k])!==(k==="2027-03-26")) throw Error(k+": só a Sexta-feira Santa não tem Missa");
"""
    program = ("const data=" + json.dumps(data, ensure_ascii=False) + ";\nlet december24Choice=null;\n" + code + "\n" + ready + "\n" + checks)
    run_node(program)
    # Python e página concordam sobre quando o folheto está completo.
    for key in ("2027-03-26", "2027-03-27"):
        assert rt.leaflet_complete(data[key]), key
    print("PASSOU página: escolhas de 24/12 em dia de semana e no domingo; Tríduo com folheto liberado antes")


def run():
    check_future_days()
    check_special_days()
    check_leaflet_files()
    check_leaflet_reading()
    check_damaged_leaflets()
    check_leaflet_notices()
    check_robot_run()
    check_leaflet_on_special_days()
    check_safety_nets()
    check_leaflet_day_gate()
    check_reader_and_gate()
    check_robot_portrait()
    check_saved_copy()
    check_prayer_pages()
    check_rite_texts()
    check_calendar_portrait()
    check_data_size()
    check_votive_days()
    check_votive_tab_later()
    check_new_memorials()
    check_refresh()
    check_christmas_leaflets()
    check_leaflet_alert()
    check_votive_rules()
    check_domain_alert()
    check_page_choices()


if __name__ == "__main__":
    run()
