#!/usr/bin/env python3
"""Retrato dos robôs: tudo o que eles escrevem, palavra por palavra, em situações sempre iguais.

Folhetos inventados (completos, pela metade, mal lidos, com página errada) aplicados em dias comuns e
especiais; a lista das devoções em datas escolhidas; o status, a geração e os consertos em momentos
escolhidos. O resultado foi lido e conferido (scripts/retrato/robos_esperado.txt); qualquer diferença
reprova antes de publicar. O calendário tem o retrato dele (calendario_conferido.txt), e a página também
(retrato-audit.cjs).

  python scripts/retrato_robos.py            compara (é o que os testes fazem)
  python scripts/retrato_robos.py --gravar   refaz o arquivo; depois, ler a diferença no Git
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import random
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import auto_fix  # noqa: E402
import build_devotions  # noqa: E402
import generate_daily  # noqa: E402
import liturgical_calendar as lc  # noqa: E402
import ritos_texts as rt  # noqa: E402
import update_folheto as uf  # noqa: E402
import validate_daily as vd  # noqa: E402
from generate_daily import new_entry  # noqa: E402
from test_special_days import UPLOADS, leaflet, printed_leaflet  # noqa: E402

FILE = ROOT / "scripts" / "retrato" / "robos_esperado.txt"


class Portrait:
    """Cada foto escreve só as linhas que ainda não apareceram, mais um código da foto inteira."""

    def __init__(self):
        self.lines: list[str] = []
        self.seen: set[str] = set()

    def photo(self, title: str, lines: list[str], shown: list[str] | None = None) -> None:
        """``shown``: o que escrever quando a foto inteira é grande demais (o código vale para tudo)."""
        code = hashlib.sha256("\n".join(lines).encode()).hexdigest()[:8]
        lines = [x.replace("\n", " ⏎ ") for x in lines]
        fresh = [x for x in dict.fromkeys(lines if shown is None else shown) if x not in self.seen]
        self.seen.update(fresh)
        self.lines += [f"== {title}", *fresh, f"({len(lines)} linhas, {code})"]


def show(value) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=lambda x: sorted(x) if isinstance(x, (set, frozenset)) else str(x))


def entry_lines(entry: dict) -> list[str]:
    """O dia inteiro, um campo por linha."""
    out = [f"{k} = {show(v)}" for k, v in sorted(entry.items()) if k != "tapes"]
    for t in entry.get("tapes") or []:
        flags = [f"{k}={show(v)}" for k, v in sorted(t.items()) if k not in ("n", "page", "title", "details")]
        out.append(f"fita {t.get('n')} · {t.get('page')} · {t.get('title')}" + (f" [{', '.join(flags)}]" if flags else ""))
        out += [f"fita {t.get('n')} · – {' | '.join(map(show, row)) if isinstance(row, list) else show(row)}" for row in t.get("details") or []]
    return out


def changed_lines(before: dict, after: dict) -> list[str]:
    """Só o que o folheto mudou no dia montado pelo Missal."""
    was = entry_lines(before)
    now = entry_lines(after)
    return [x for x in now if x not in was] + [f"saiu: {x}" for x in was if x not in now]


def silent(work, *args):
    """(o que devolveu ou o erro, o que escreveu na tela)"""
    with contextlib.redirect_stdout(io.StringIO()) as out:
        try:
            got = work(*args)
        except (Exception, SystemExit) as error:  # noqa: BLE001
            got = f"ERRO {type(error).__name__}: {str(error)[:200]}"
    return got, [x for x in out.getvalue().splitlines() if x.strip()]


def fake_clock(moment: datetime):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return moment.replace(tzinfo=tz)
    return Clock


# ---------- folhetos ----------
MASS = "Formulário de Missa — Missal Romano, p."
OE3 = "ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio Comum I - MR., p.509\nMistério da fé!"


def leaflets_of_a_plain_sunday() -> list[tuple[str, str]]:
    """Maneiras de um folheto vir incompleto, com erro de impressão ou mal lido (10º Domingo do Tempo Comum, p. 392)."""
    oe = "ORAÇÃO EUCARÍSTICA"
    return [
        ("completo", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL - MR., p.585\nO Senhor esteja convosco.\nvos abençoe com toda bênção celeste")),
        ("vazio", ""), ("só a saudação", "SAUDAÇÃO INICIAL\nA graça e a paz de Deus, nosso Pai"),
        ("Missa em outra página", leaflet(MASS + "170-171")), ("Missa com algarismo mal lido", leaflet(MASS + "792")),
        ("Missa com várias páginas", leaflet(MASS + "392-395")), ("página da Missa no jeito antigo", leaflet("Missal Romano, p. 392")),
        ("sem a página da Missa", leaflet("10º DOMINGO DO TEMPO COMUM")),
        ("sem saudação reconhecida", leaflet(MASS + "392", rites="Palavras que o Missal não tem")),
        ("sem ato penitencial reconhecido", leaflet(MASS + "392", ato="Palavras que o Missal não tem")),
        ("rito da aspersão", leaflet(MASS + "392", ato="ASPERSÃO DA ÁGUA BENTA\nIrmãos e irmãs caríssimos, roguemos ao Senhor nosso Deus que se digne abençoar esta água")),
        ("Oração sem prefácio", leaflet(MASS + "392", body=f"{oe} III - MR., p.545\nMistério da fé!")),
        ("Oração sem aclamação", leaflet(MASS + "392", body=f"{oe} III - MR., p.545 - Prefácio Comum I - MR., p.509")),
        ("Oração II na página 537", leaflet(MASS + "392", body=f"{oe} II - MR., p.537 - Prefácio Comum I - MR., p.509\nMistério da fé!")),
        ("Oração com a página errada", leaflet(MASS + "392", body=f"{oe} II - MR., p.535\nEstando para ser entregue e abraçando livremente a paixão\nMistério da fé!")),
        ("Oração só com a página", leaflet(MASS + "392", body=f"{oe} - MR., p.554")), ("Oração só com o número", leaflet(MASS + "392", body=f"{oe} IV\nMistério da fé!")),
        ("Oração V", leaflet(MASS + "392", body=f"{oe} V - MR., p.564\nMistério da fé!")),
        ("Diversas Circunstâncias III", leaflet(MASS + "392", body=f"{oe} PARA DIVERSAS CIRCUNSTÂNCIAS III - Jesus, caminho para o Pai - MR., p.626\nna noite da última Ceia\nMistério da fé para a salvação do mundo!")),
        ("Reconciliação I com outro prefácio", leaflet(MASS + "392", body=f"{oe} SOBRE A RECONCILIAÇÃO I - MR., p.602 - Prefácio da Quaresma I - A tentação do Senhor - MR., p.459\nMistério da fé e do amor!")),
        ("Missas com Crianças II", leaflet(MASS + "392", body=f"{oe} PARA MISSAS COM CRIANÇAS II - MR., p.645\nantes de sua morte na cruz\nMistério da fé!")),
        ("prefácio com a página errada", leaflet(MASS + "392", body=f"{oe} III - MR., p.545 - Prefácio dos Domingos do Tempo Comum I - O mistério pascal e o povo de Deus - MR., p.475\nMistério da fé!")),
        ("prefácio sem página", leaflet(MASS + "392", body=f"{oe} III - MR., p.545 - Prefácio dos Domingos do Tempo Comum I - O mistério pascal e o povo de Deus\nMistério da fé!")),
        ("prefácio que não existe", leaflet(MASS + "392", body=f"{oe} III - MR., p.545 - Prefácio das Palavras Perdidas - MR., p.999\nMistério da fé!")),
        ("aclamação do amor", leaflet(MASS + "392", body=f"{oe} III - MR., p.545 - Prefácio Comum I - MR., p.509\nMistério da fé e do amor!")),
        ("bênção só com o número", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL - MR., p.586")), ("bênção com o número de outra estação", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL - MR., p.578")),
        ("bênção pelo texto, sem número", leaflet(MASS + "392", blessing="BÊNÇÃO SOLENE\nInclinai-vos para receber a bênção.\nO Deus de toda consolação disponha na sua paz os vossos dias")),
        ("bênção com o texto de uma e o número de outra", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL - MR., p.585\nO Deus onipotente e misericordioso vos santifique")),
        ("bênção ilegível", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL - MR., p.S8\nilegível")), ("oração sobre o povo", leaflet(MASS + "392", blessing="ORAÇÃO SOBRE O POVO - MR., p.591")),
        ("bênção simples", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL\nO Senhor esteja convosco.\nAbençoe-vos Deus todo-poderoso")),
    ]


SPECIAL_DAYS = [  # (dia, página impressa da Missa, ato, corpo, bênção)
    (date(2027, 1, 1), "138-139", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Bem-aventurada Virgem Maria I - MR., p.493\nMistério da fé e do amor!", "BÊNÇÃO FINAL - MR., p.139"),
    (date(2027, 1, 1), "138", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523", "BÊNÇÃO SOLENE\nO Deus, fonte e origem de toda bênção"),
    (date(2027, 1, 3), "144", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Epifania do Senhor - Cristo, luz dos povos - MR., p.458\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.580"),
    (date(2027, 2, 10), "163-166", "Neste dia omite-se.", "ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio da Quaresma IV - MR., p.462\nMistério da fé!", "ORAÇÃO SOBRE O POVO - MR., p.166"),
    (date(2027, 2, 14), "170-171", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio da Quaresma I - A tentação do Senhor - MR., p.459\nMistério da fé para a salvação do mundo!", "ORAÇÃO SOBRE O POVO - MR., p.171"),
    (date(2027, 3, 21), "216-223", "BÊNÇÃO DOS RAMOS", "ORAÇÃO EUCARÍSTICA II - MR., p.536\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.580"),
    (date(2027, 3, 21), "223", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536\nMistério da fé!", ""),
    (date(2027, 3, 25), "246", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523\nMistério da fé!", ""),
    (date(2027, 3, 26), "257-273", "", "Não há Oração Eucarística.", "ORAÇÃO SOBRE O POVO - MR., p.273"),
    (date(2027, 3, 27), "275", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Páscoa I - MR., p.464\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.310"),
    (date(2027, 3, 28), "313", "ASPERSÃO DA ÁGUA BENTA", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Páscoa I - O mistério pascal - MR., p.464\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.581"),
    (date(2027, 5, 9), "365", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio da Ascensão do Senhor I - MR., p.469\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.581"),
    (date(2027, 5, 16), "378", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.582"),
    (date(2027, 6, 29), "740", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.586"),
    (date(2027, 10, 12), "827", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.586"),
    (date(2027, 11, 2), "848", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio dos Defuntos IV - MR., p.521\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.588"),
    (date(2027, 11, 28), "96", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio do Advento I - MR., p.451\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.578"),
    (date(2027, 12, 25), "132-133", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio do Natal do Senhor III - MR., p.457\nMistério da fé e do amor!", "BÊNÇÃO FINAL - MR., p.133"),
    (date(2027, 12, 26), "134", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio do Natal do Senhor III - MR., p.457\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.579"),
    (date(2031, 2, 2), "671-675", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.585"),
]

NATAL1 = " - Prefácio do Natal do Senhor I - MR., p.455\nMistério da fé!"
CHRISTMAS_EVES = [  # (título, dia, nome do arquivo, folheto)
    ("Missa da Noite", date(2027, 12, 24), "24_12_NATAL-Noite", leaflet(MASS + "128-129", body="ORAÇÃO EUCARÍSTICA I - MR., p.523" + NATAL1, blessing="BÊNÇÃO FINAL - MR., p.129")),
    ("Missa da Noite, sem prefácio nem bênção", date(2027, 12, 24), "24_12_NATAL-Noite", leaflet(MASS + "128", body="ORAÇÃO EUCARÍSTICA I - MR., p.523")),
    ("Missa da Vigília", date(2027, 12, 24), "24_12_NATAL-Vigilia", leaflet(MASS + "126-127", body="ORAÇÃO EUCARÍSTICA II - MR., p.536" + NATAL1, blessing="BÊNÇÃO FINAL - MR., p.127")),
    ("Missa da manhã", date(2027, 12, 24), "24_12_ADVENTO", leaflet(MASS + "124", body="ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio do Advento II - MR., p.453\nMistério da fé!", blessing="BÊNÇÃO FINAL - MR., p.578")),
    ("Missa da Noite, sem \"Natal\" no nome", date(2027, 12, 24), "24_12_Missa-da-Noite", leaflet(MASS + "128-129", body="ORAÇÃO EUCARÍSTICA I - MR., p.523" + NATAL1, blessing="BÊNÇÃO FINAL - MR., p.129")),
    ("Missa da Vigília, só \"Natal\" no nome", date(2027, 12, 24), "24_12_NATAL", leaflet(MASS + "126-127", body="ORAÇÃO EUCARÍSTICA II - MR., p.536" + NATAL1, blessing="BÊNÇÃO FINAL - MR., p.127")),
    ("com a página de outro dia", date(2027, 12, 24), "24_12_NATAL", leaflet(MASS + "400", body="ORAÇÃO EUCARÍSTICA III - MR., p.545\nMistério da fé!")),
    ("4º Domingo do Advento", date(2028, 12, 24), "24_12_4o-Domingo-ADVENTO", leaflet(MASS + "116", body="ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio do Advento II - MR., p.453\nMistério da fé!", blessing="BÊNÇÃO FINAL - MR., p.578")),
    ("Missa da Noite num domingo", date(2028, 12, 24), "24_12_NATAL-Noite", leaflet(MASS + "128-129", body="ORAÇÃO EUCARÍSTICA I - MR., p.523" + NATAL1, blessing="BÊNÇÃO FINAL - MR., p.129")),
]


def with_leaflet(day: date, text: str, name: str, entry: dict | None = None) -> dict:
    entry = new_entry(day) if entry is None else entry
    entry["folhetoDesktopUrl"] = UPLOADS + name
    silent(uf.update_entry, entry, text, UPLOADS + name)
    entry["quick"] = rt.quick_from_tapes(entry["tapes"])
    return entry


def leaflet_photos(p: Portrait) -> None:
    sunday = date(2027, 6, 6)
    whole = None
    for title, text in leaflets_of_a_plain_sunday():
        entry = with_leaflet(sunday, text, "2027/05/06_06-Prova-Final.pdf")
        whole = whole or copy.deepcopy(entry)
        p.photo(f"folheto {title}", changed_lines(new_entry(sunday), entry))
    # Relido: o que já estava conferido no mesmo folheto não se perde numa leitura pior; folheto trocado começa de novo.
    for title, text in leaflets_of_a_plain_sunday()[1:14:3]:
        for name, where in (("2027/05/06_06-Prova-Final.pdf", "o mesmo, relido"), ("2027/05/06_06-Prova-Final-2.pdf", "outro no lugar")):
            p.photo(f"{where}: {title}", changed_lines(whole, with_leaflet(sunday, text, name, copy.deepcopy(whole))))
    for day, page, ato, body, blessing in SPECIAL_DAYS:
        p.photo(f"folheto de {day}, p. {page}", changed_lines(new_entry(day), with_leaflet(day, leaflet(MASS + page, ato=ato, body=body, blessing=blessing), f"{day:%Y/%m}/{day:%d_%m}-Prova-Final.pdf")))
    for title, day, name, text in CHRISTMAS_EVES:
        entry = with_leaflet(day, text, f"{day:%Y}/12/05-Povo-Deus-62-{name}-Prova-Final.pdf")
        p.photo(f"24/12/{day.year}, folheto: {title}", changed_lines(new_entry(day), entry))
        p.photo(f"24/12/{day.year}, folheto: {title} (relido)", changed_lines(entry, with_leaflet(day, text, f"{day:%Y}/12/05-Povo-Deus-62-{name}-Prova-Final.pdf", copy.deepcopy(entry))))
    # Um folheto completo, com escolhas sorteadas (sempre as mesmas), em cada quinzena do ano.
    for n in range(26):
        day = date(2027, 1, 10) + timedelta(days=14 * n)
        text, _ = printed_leaflet(day, random.Random(n))
        entry = with_leaflet(day, text, f"{day:%Y/%m}/{day:%d_%m}-Prova-Final.pdf")
        p.photo(f"folheto completo de {day}", changed_lines(new_entry(day), entry))


# ---------- decisões, uma por uma ----------
def table(p: Portrait, title: str, work, cases) -> None:
    lines = []
    for case in cases:
        args = case if isinstance(case, tuple) else (case,)
        got, said = silent(work, *args)
        shown = ", ".join(show(a.isoformat() if isinstance(a, date) else a) for a in args)
        lines.append(f"{title}({shown[:200]}) → {show(got) if not isinstance(got, (set, frozenset)) else sorted(got)}" + (f" | {' / '.join(said)}" if said else ""))
    p.photo(title, lines)


def decision_photos(p: Portrait) -> None:
    plain, advent, lent, easter_day = date(2027, 6, 6), date(2027, 12, 5), date(2027, 2, 21), date(2027, 4, 4)
    own = {"page": "139", "title": "Bênção do formulário", "fromMissal": True}
    guess = {"page": "578 / 129", "title": "Bênção Solene — Advento / Natal"}
    texts = [None, ("578", "Advento"), ("585", "Tempo Comum I"), ("579", "Natal")]
    table(p, "página da bênção", lambda printed, text, mine, day: uf.blessing_page({"page": printed, "text": text}, mine, day),
          [(a, b, c, d) for a in (None, "139", "159", "578", "585", "129", "999") for b in texts for c in (own, guess) for d in (plain, advent, date(2027, 12, 24), None)])
    table(p, "título da bênção", lc.blessing_title, [(str(n), day) for n in range(578, 594) for day in (
        plain, advent, lent, easter_day, date(2027, 5, 9), date(2027, 5, 16), date(2027, 1, 1), date(2027, 1, 3), date(2027, 11, 2), date(2027, 8, 6))]
        + [(x, plain) for x in ("139", "166", "273", "129")])
    names = ["2026/12/05-Povo-Deus-62-24_12_NATAL-Noite-Prova-Final.pdf", "2026/12/06-Povo-Deus-62-25_12_NATAL-Dia-Prova-Final-1.pdf", "2026/12/08-Povo-Deus-62-01_01_MARIA-Prova-Final.pdf",
             "2027/01/09-Povo-Deus-62-03_01_EPIFANIA-Versao-Celular.pdf", "2027/01/50-Povo-Deus-61-28_11_Domingo-Prova-Final.pdf", "2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Prova-Final-2.pdf",
             "2027/05/40-Povo-Deus-62-06_06_VIGILIA-de-Festa.pdf", "2027/05/OPD-6-de-junho-de-2027.pdf", "2027/05/Povo-de-Deus-31_02.pdf", "2027/05/Povo-de-Deus-Esplanada-27_05-CORPUS-CHRISTI.pdf",
             "2025/11/Povo-Deus-30_11.pdf", "2027/05/sem-data.pdf", "2027/05/foto-06_06.jpg", "sem-pasta-06_06.pdf", "2027/06/Povo%20de%20Deus%2013_06%20Prova%20Final.pdf"]
    urls = [UPLOADS + n for n in names]
    table(p, "data do folheto", uf.leaflet_date_from_filename, urls)
    table(p, "tipo do arquivo", uf.leaflet_variant, urls)
    table(p, "versão do arquivo", uf.leaflet_version, urls)
    table(p, "Missa do arquivo", uf.leaflet_kind, [(u, d) for u in urls[:7] + urls[9:10] for d in (date(2027, 12, 24), date(2028, 12, 24), plain)])
    table(p, "mais novos", uf.newest_leaflets, [(urls,), (urls[5:7] + [UPLOADS + "2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Prova-Final.pdf"],), ([],)])
    table(p, "domingo da semana", uf.target_sunday, [(date(2027, 6, d),) for d in range(1, 8)])
    before = uf.datetime
    try:
        for moment in (datetime(2026, 10, 5), datetime(2027, 1, 2), datetime(2027, 6, 30), datetime(2027, 12, 26)):
            uf.datetime = fake_clock(moment)
            table(p, f"meses procurados em {moment:%d/%m/%Y}", lambda: [list(x) for x in uf.candidate_months()], [()])
            table(p, f"folheto da semana em {moment:%d/%m/%Y}", uf.choose_week_leaflet, [
                ({k: {"desktop": "a", "mobile": "b"} for k in keys},) for keys in ([], ["2026-10-04", "2026-10-11"], ["2027-01-03", "2027-01-10"], ["2027-07-04"], ["2027-06-27", "2027-07-11"], ["2026-12-27", "2027-12-26"])])
    finally:
        uf.datetime = before
    table(p, "prefácio escrito", uf._choose_preface, [
        ("Prefácio Comum I", "509"), ("Comum I", None), ("Comum", "509"), ("do Natal do Senhor ll - Intercâmbio no mistério da Encarnação do Verbo", "456"),
        ("do Natal do Senhor III - Intercâmbio no mistério da Encarnação do Verbo", "457"), ("do Natal do Senhor III", "456"), ("da Quaresma I - A tentação do Senhor", None),
        ("da Quaresma I", "459"), ("da Quaresma", "459"), ("dos Domingos do Tempo Comum I - O mistério pascal e o povo de Deus", "475"), ("dos Domingos do Tempo Comum VIII", "481"),
        ("do Advento I A - Cristo", "452"), ("do Advento IA", "452"), ("do Advento I", "451"), ("da Bem-aventurada Virgem Maria II", "494"), ("de Nossa Senhora II", "494"), ("dos Apóstolos I", None),
        ("dos Defuntos IV", "521"), ("próprio", "138"), ("próprio", "138", ("Prefácio próprio — X", "138")), ("", "509"), ("palavras perdidas", None), ("palavras perdidas", "509"), ("da Páscoa I - O mistério pascal", "464"), ("da Páscoa V", "468")])
    texts = dict(leaflets_of_a_plain_sunday(), **{f"{x[0]}, p. {x[1]}": leaflet(MASS + x[1], ato=x[2], body=x[3], blessing=x[4]) for x in SPECIAL_DAYS})
    for title, work in (("Oração e prefácio", uf.leaflet_oe_prefacio), ("aclamação", uf.detect_acclamation), ("bênção lida", uf.read_blessing), ("páginas da Missa", uf.leaflet_mass_pages),
                        ("página no jeito antigo", uf.detect_missal_page), ("ritos iniciais", uf.leaflet_initial_choices)):
        table(p, title, lambda name, work=work: work(texts[name]), list(texts))
    table(p, "resposta", uf.response_for_acclamation, ["Mistério da fé!", "Mistério da fé e do amor!", "Mistério da fé para a salvação do mundo!", "Tudo isto é mistério da fé!", "Outra", "", None])
    table(p, "algarismo mal lido", uf.misread_page, [("786", "386"), ("827", "826"), ("336", "386"), ("86", "386"), ("386", "386")])


# ---------- devoções e Missas votivas ----------
DEVOTION_DAYS = ["2027-01-01", "2027-01-02", "2027-01-20", "2027-02-02", "2027-02-09", "2027-02-10", "2027-03-14", "2027-03-21", "2027-03-24", "2027-03-26", "2027-03-31", "2027-04-11", "2027-05-01", "2027-05-13", "2027-05-17",
                 "2027-05-24", "2027-06-05", "2027-06-24", "2027-07-16", "2027-08-11", "2027-08-15", "2027-09-05", "2027-10-07", "2027-10-12", "2027-11-02", "2027-11-27", "2027-11-28", "2027-12-04", "2027-12-08", "2027-12-13",
                 "2027-12-16", "2027-12-17", "2027-12-24", "2027-12-26", "2027-12-31", "2028-02-29", "2028-07-01", "2029-03-18", "2030-01-08", "2031-06-20", "2032-09-01", "2033-03-01", "2034-12-23", "2035-03-25"]


def devotion_photos(p: Portrait) -> None:
    for key in DEVOTION_DAYS:
        tab = build_devotions.build(date.fromisoformat(key))
        # Escrito: cada situação (se pode, por quê), um exemplo de cada; o código vale para a lista inteira.
        shown = [f"devoção: {v['allowed']} · {v.get('reason', '')} · {v['season']} · p. {v['page']}" for v in tab["devotions"].values()]
        shown += [f"santo: {s['allowed']} · {s['reason']}" for s in tab["saints"]] + [f"dia: {' · '.join(v)}" for v in tab["days"].values()]
        shown += [f"sábado de Maria: {json.dumps(tab['saturday'], ensure_ascii=False)}"] + [f"Nossa Senhora, {k}: {json.dumps(v, ensure_ascii=False)}" for k, v in tab["nsra"].items()]
        p.photo(f"lista das Missas votivas em {key}", [json.dumps({**tab, "generated": key}, ensure_ascii=False, sort_keys=True)], shown)


# ---------- geração, consertos e status, com o relógio parado ----------
MOMENTS = [datetime(2027, 6, 1, 6, 0), datetime(2027, 6, 4, 23, 30), datetime(2027, 6, 5, 6, 0), datetime(2027, 6, 6, 0, 20), datetime(2027, 6, 6, 9, 0), datetime(2027, 12, 20, 6, 0), datetime(2027, 12, 31, 23, 59), datetime(2028, 1, 1, 0, 1)]


def damaged(key: str) -> list[tuple[str, dict]]:
    """O mesmo dia, cada vez com um defeito."""
    out = []

    def damage(title, change):
        entry = with_leaflet(date.fromisoformat(key), dict(leaflets_of_a_plain_sunday())["completo"], "2027/05/06_06-Prova-Final.pdf") if "folheto" in title else new_entry(date.fromisoformat(key))
        change(entry)
        out.append((title, entry))

    damage("inteiro", lambda e: None)
    damage("com folheto", lambda e: None)
    for field in ("label", "celebration", "subtitle", "grade", "season", "color", "colorHex", "cycle", "saint", "note", "liturgicalNote", "quick"):
        damage(f"sem {field}", lambda e, f=field: e.pop(f, None))
        damage(f"{field} errado", lambda e, f=field: e.update({f: "Outra  coisa "}))
    for n in range(5):
        for field in ("page", "title", "details"):
            damage(f"fita {n + 1} sem {field}", lambda e, n=n, f=field: e["tapes"][n].pop(f, None))
        damage(f"fita {n + 1} com página errada", lambda e, n=n: e["tapes"][n].update(page="999"))
        damage(f"fita {n + 1} com página errada, com folheto", lambda e, n=n: e["tapes"][n].update(page="999"))
        damage(f"fita {n + 1} a menos", lambda e, n=n: e["tapes"].pop(n))
        damage(f"fita {n + 1} não indicada", lambda e, n=n: e["tapes"][n].update(page="—", notIndicated=True))
    damage("fitas fora de ordem", lambda e: e["tapes"].reverse())
    damage("sem fitas", lambda e: e.update(tapes=[]))
    damage("fita a conferir, com folheto", lambda e: e["tapes"][1].update(pageUnverified=True))
    return out


def machine_photos(p: Portrait) -> None:
    keep = [(m, n, getattr(m, n)) for m, names in ((generate_daily, ("DATA_FILE", "datetime")), (auto_fix, ("datetime", "load_js_object", "save_data")), (vd, ("DATA_FILE", "STATUS_FILE", "datetime"))) for n in names]
    with tempfile.TemporaryDirectory() as tmp:
        data_file, status_file = Path(tmp) / "data.js", Path(tmp) / "status.js"
        try:
            generate_daily.DATA_FILE = vd.DATA_FILE = data_file
            vd.STATUS_FILE = status_file
            auto_fix.load_js_object, auto_fix.save_data = (lambda *a: vd.load_js_object(data_file, "window.MISSAL_DATA")), vd.save_data
            first = date(2027, 5, 1)
            data = {(first + timedelta(days=n)).isoformat(): new_entry(first + timedelta(days=n)) for n in range(20)}
            data["2026-03-01"], data["2025-12-31"] = new_entry(date(2026, 3, 1)), new_entry(date(2025, 12, 31))
            data["2027-06-06"] = with_leaflet(date(2027, 6, 6), dict(leaflets_of_a_plain_sunday())["completo"], "2027/05/06_06-Prova-Final.pdf")
            data["2027-05-27"] = new_entry(date(2027, 5, 27))
            vd.save_data(data)
            for moment in MOMENTS:
                generate_daily.datetime = auto_fix.datetime = vd.datetime = fake_clock(moment)
                title = f"{moment:%d/%m/%Y %Hh%M}"
                for name, work in (("gerar", generate_daily.main), ("corrigir", auto_fix.main), ("validar", vd.main), ("validar de novo", vd.main)):
                    got, said = silent(work)
                    p.photo(f"{name} em {title}", [f"devolveu {show(got)}", *said])
                now = vd.load_js_object(data_file, "window.MISSAL_DATA")
                p.photo(f"dias em {title}", [*(f"{k}: {hashlib.sha256(json.dumps(v, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:8]}" for k, v in sorted(now.items()))], [f"{len(now)} dias: {min(now)} a {max(now)}"])
                status = vd.load_js_object(status_file, "window.MISSAL_STATUS")
                p.photo(f"status em {title}", [f"{k} = {show(v)}" for k, v in sorted(status.items()) if k != "contentVersion"] + [f"versão {status.get('contentVersion')}"])
            # Cada defeito, um por vez, nos dois consertos.
            auto_fix.datetime = vd.datetime = fake_clock(datetime(2027, 6, 5, 6, 0))
            for title, entry in damaged("2027-06-06"):
                fixed = copy.deepcopy(entry)
                got, said = silent(auto_fix.fix_entry, "2027-06-06", fixed)
                p.photo(f"corretor: dia {title}", [f"disse {show(got)}", *said, *changed_lines(entry, fixed)])
                checked = copy.deepcopy(entry)
                got, said = silent(vd.repair_entry, checked)
                p.photo(f"revisor: dia {title}", [f"disse {show(got) if not isinstance(got, tuple) else show([x if not isinstance(x, dict) else '(o dia)' for x in got])}", *said, *changed_lines(entry, checked)])
                gaps = copy.deepcopy(entry)
                gaps["folhetoUrl"] = UPLOADS + "2027/05/06_06-Prova-Final.pdf"
                got, said = silent(rt.fill_folheto_gaps, gaps)
                p.photo(f"lacunas do folheto: dia {title}", [f"disse {show(got)}", *said, *changed_lines(entry, gaps)])
        finally:
            for module, name, value in keep:
                setattr(module, name, value)


def current() -> list[str]:
    p, before = Portrait(), uf.datetime
    try:
        uf.datetime = fake_clock(datetime(2027, 5, 30, 10, 0))      # (o retrato é o mesmo em qualquer dia em que rodar)
        leaflet_photos(p)
        decision_photos(p)
    finally:
        uf.datetime = before
    devotion_photos(p)
    machine_photos(p)
    return p.lines


def differences() -> list[str]:
    """As primeiras diferenças de cada foto que mudou."""
    def photos(lines):
        out, title = {}, ""
        for x in lines:
            if x.startswith("== "):
                title = x
                out[title] = []
            else:
                out[title].append(x)
        return out
    was, now = photos(FILE.read_text(encoding="utf-8").splitlines()), photos(current())
    out = [f"{t}: foto nova" for t in now if t not in was] + [f"{t}: não apareceu" for t in was if t not in now]
    for t in was:
        if t in now and was[t] != now[t]:
            a, b = next(((a, b) for a, b in zip(was[t] + [""] * len(now[t]), now[t] + [""] * len(was[t])) if a != b))
            out.append(f"{t}: era «{a[:300]}» e agora «{b[:300]}»")
    return out


def main() -> int:
    if "--gravar" in sys.argv[1:]:
        lines = current()
        FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Retrato dos robôs gravado: {len(lines)} linhas. Leia a diferença (git diff scripts/retrato) antes de publicar.")
        return 0
    changed = differences()
    for x in changed[:30]:
        print(x)
    print(f"{len(changed)} foto(s) diferente(s) do que foi conferido.")
    return 1 if changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
