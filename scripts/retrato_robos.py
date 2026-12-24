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
import check_quality as cq  # noqa: E402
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
        self.titles: set[str] = set()

    def photo(self, title: str, lines: list[str], shown: list[str] | None = None) -> None:
        """``shown``: o que escrever quando a foto inteira é grande demais (o código vale para tudo)."""
        if title in self.titles:
            raise ValueError(f"duas fotos com o mesmo título: {title}")       # a comparação é pelo título: uma esconderia a outra
        self.titles.add(title)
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
        # Títulos perdidos na leitura: vale o trecho entre o sinal da cruz e o Glória.
        ("sem os títulos dos ritos", f"{MASS}392\nEm nome do Pai e do Filho e do Espírito Santo. Amém.\nA graça e a paz de Deus, nosso Pai\nEm Jesus Cristo, o justo, que intercede por nós\nGLÓRIA A DEUS NAS ALTURAS\nDe coração contrito e humilde\n{OE3}"),
        ("sem os títulos e sem o Glória", f"{MASS}392\nEm nome do Pai e do Filho e do Espírito Santo. Amém.\nO Senhor esteja convosco.\nDe coração contrito e humilde, aproximemo-nos\n" + "palavras " * 400 + f"A graça e a paz de Deus, nosso Pai\n{OE3}"),
        ("só o título do ato", f"{MASS}392\nEm nome do Pai e do Filho e do Espírito Santo. Amém.\nA vós, irmãos e irmãs, paz e fé da parte de Deus, o Pai\nATO PENITENCIAL\nO Senhor Jesus, que nos convida à mesa da Palavra\nCOLETA\n{OE3}"),
        ("palavras de outra saudação e de outro ato, fora do lugar", leaflet(MASS + "392", ato="Em Jesus Cristo, o justo, que intercede por nós\nA graça de nosso Senhor Jesus Cristo, o amor do Pai", body="O Senhor disse: Quem dentre vós estiver sem pecado\n" + OE3)),
        ("Kyrie com invocações", leaflet(MASS + "392", ato="Irmãos e irmãs, reconheçamos os nossos pecados, para celebrarmos dignamente os santos mistérios.\nSenhor, que viestes salvar os corações arrependidos, tende piedade de nós.")),
        ("Confesso a Deus", leaflet(MASS + "392", ato="Irmãos e irmãs, reconheçamos os nossos pecados.\nConfesso a Deus todo-poderoso\nSenhor, que viestes salvar os arrependidos, tende piedade de nós.")),
        ("Tende compaixão", leaflet(MASS + "392", ato="Irmãos e irmãs, reconheçamos os nossos pecados.\nTende compaixão de nós, Senhor.\nPorque somos pecadores.\nSenhor, que viestes salvar os arrependidos, tende piedade de nós.")),
        ("aspersão permitida", leaflet(MASS + "392", ato="Em Jesus Cristo, o justo, que intercede por nós\nO Ato Penitencial pode ser substituído pelo rito da aspersão da água.")),
        ("Oração com \"MR\" mal lido", leaflet(MASS + "392", body="0RAÇÃ0 EUCARÍSTICA Ill - UR.; p. 545 - Prefácio Comum l - VR.; p. 509\nna noite em que ia ser entregue, Jesus\nMistério da fé!")),
        ("Oração com a página de outra", leaflet(MASS + "392", body=f"{oe} III - MR., p.523\nna noite em que ia ser entregue, Jesus\nMistério da fé!")),
        ("Oração só pelo texto", leaflet(MASS + "392", body="Estando para ser entregue e abraçando livremente a paixão\nMistério da fé!")),
        ("duas Orações no mesmo folheto", leaflet(MASS + "392", body=f"{oe} II - MR., p.536\nEstando para ser entregue\nna noite em que ia ser entregue, Jesus\nMistério da fé!")),
        ("Diversas Circunstâncias sem o número", leaflet(MASS + "392", body=f"{oe} PARA DIVERSAS CIRCUNSTÂNCIAS - Jesus que passa fazendo o bem - MR., p.632\nna noite da última Ceia\nMistério da fé!")),
        ("Diversas Circunstâncias sem o nome", leaflet(MASS + "392", body=f"{oe} PARA DIVERSAS CIRCUNSTÂNCIAS\nna noite da última Ceia\nMistério da fé!")),
        ("prefácio repetido no texto", leaflet(MASS + "392", body=f"{oe} III - MR., p.545\nPrefácio dos Domingos do Tempo Comum VI\nNa verdade, é digno e justo\nMistério da fé!")),
        ("resposta de outra aclamação", leaflet(MASS + "392", body=f"{oe} III - MR., p.545 - Prefácio Comum I - MR., p.509\nMistério da fé!\nT.: Salvador do mundo, salvai-nos")),
        ("aclamação só pela resposta", leaflet(MASS + "392", body=f"{oe} III - MR., p.545 - Prefácio Comum I - MR., p.509\nTodas as vezes que comemos deste pão e bebemos deste cálice")),
        ("bênção com página de Diversas", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL - MR., p.614\nvos abençoe com toda bênção celeste")), ("bênção com a página ao lado do cabeçalho", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL\nFormulário de Missa p.585\nCor litúrgica: verde")),
        ("bênção em intervalo", leaflet(MASS + "392", blessing="BÊNÇÃO FINAL - MR., p.584-585\nvos abençoe com toda bênção celeste")), ("Missa em intervalo ao contrário", leaflet(MASS + "392-391")), ("Missa em intervalo enorme", leaflet(MASS + "392-999")),
    ]


SPECIAL_DAYS = [  # (dia, página impressa da Missa, ato, corpo, bênção)
    (date(2027, 1, 1), "138-139", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Bem-aventurada Virgem Maria I - MR., p.493\nMistério da fé e do amor!", "BÊNÇÃO FINAL - MR., p.139"),
    (date(2027, 1, 1), "138", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523", "BÊNÇÃO SOLENE\nO Deus, fonte e origem de toda bênção"),
    (date(2027, 1, 3), "144", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Epifania do Senhor - Cristo, luz dos povos - MR., p.458\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.580"),
    (date(2027, 2, 10), "163-166", "Neste dia omite-se.", "ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio da Quaresma IV - MR., p.462\nMistério da fé!", "ORAÇÃO SOBRE O POVO - MR., p.166"),
    (date(2027, 2, 14), "170-171", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio da Quaresma I - A tentação do Senhor - MR., p.459\nMistério da fé para a salvação do mundo!", "ORAÇÃO SOBRE O POVO - MR., p.171"),
    (date(2027, 3, 21), "216-223", "BÊNÇÃO DOS RAMOS", "ORAÇÃO EUCARÍSTICA II - MR., p.536\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.580"),
    (date(2027, 3, 21), "223", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536\nMistério da fé!", ""),
    (date(2027, 3, 21), "223", "Palavras que o Missal não tem", "ORAÇÃO EUCARÍSTICA II - MR., p.536\nMistério da fé!", ""),
    (date(2027, 3, 25), "246", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523\nMistério da fé!", ""),
    (date(2027, 3, 26), "257-273", "", "Não há Oração Eucarística.", "ORAÇÃO SOBRE O POVO - MR., p.273"),
    (date(2027, 3, 27), "275", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Páscoa I - MR., p.464\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.312"),
    (date(2027, 3, 28), "313", "ASPERSÃO DA ÁGUA BENTA", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio da Páscoa I - O mistério pascal - MR., p.464\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.581"),
    (date(2027, 3, 28), "313", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523", "BÊNÇÃO FINAL - MR., p.S14\nDeus todo-poderoso vos abençoe nesta solenidade pascal"),
    (date(2027, 3, 28), "313", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523", "BÊNÇÃO SOLENE\nDeus, que pela ressurreição do seu Filho único, vos deu a graça da redenção"),
    (date(2027, 4, 4), "321", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523", "BÊNÇÃO FINAL - MR., p.322\nDeus todo-poderoso vos abençoe nesta solenidade pascal"),
    (date(2027, 5, 9), "365", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545 - Prefácio da Ascensão do Senhor I - MR., p.469\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.581"),
    (date(2027, 5, 16), "378", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.582"),
    (date(2027, 6, 29), "740", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.586"),
    (date(2027, 10, 12), "827", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.586"),
    (date(2027, 11, 2), "848", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio dos Defuntos IV - MR., p.521\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.588"),
    (date(2027, 11, 28), "96", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio do Advento I - MR., p.451\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.578"),
    (date(2027, 12, 25), "132-133", "", "ORAÇÃO EUCARÍSTICA I - MR., p.523 - Prefácio do Natal do Senhor III - MR., p.457\nMistério da fé e do amor!", "BÊNÇÃO FINAL - MR., p.133"),
    (date(2027, 12, 26), "134", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536 - Prefácio do Natal do Senhor III - MR., p.457\nMistério da fé!", "BÊNÇÃO FINAL - MR., p.579"),
    (date(2027, 11, 2), "", "", "ORAÇÃO EUCARÍSTICA II - MR., p.536\nMistério da fé!", ""),
    (date(2031, 2, 2), "673", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545\nMistério da fé!", ""), (date(2031, 2, 2), "672", "", "ORAÇÃO EUCARÍSTICA III - MR., p.545\nMistério da fé!", ""),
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
    ("Missa da Noite, só com a saudação", date(2027, 12, 24), "24_12_NATAL-Noite", leaflet(MASS + "128", body="ilegível")),
    ("Missa da Noite, sem \"Natal\" no nome nem na bênção", date(2027, 12, 24), "24_12_Quinta-feira", leaflet(MASS + "128", body="ORAÇÃO EUCARÍSTICA I - MR., p.523", blessing="BÊNÇÃO FINAL - MR., p.129")),
    ("uma página só, sem \"Natal\" no nome", date(2027, 12, 24), "24_12_Quinta-feira", leaflet(MASS + "126", body="ORAÇÃO EUCARÍSTICA I - MR., p.523")),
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
    for title, text in leaflets_of_a_plain_sunday()[1:]:
        for name, where in (("2027/05/06_06-Prova-Final.pdf", "o mesmo, relido"), ("2027/05/06_06-Prova-Final-2.pdf", "outro no lugar")):
            p.photo(f"{where}: {title}", changed_lines(whole, with_leaflet(sunday, text, name, copy.deepcopy(whole))))
    other = with_leaflet(sunday, dict(leaflets_of_a_plain_sunday())["Missa em outra página"], "2027/05/06_06-Prova-Final.pdf")
    p.photo("a página da Missa estava errada no folheto e veio corrigida", changed_lines(other, with_leaflet(sunday, dict(leaflets_of_a_plain_sunday())["completo"], "2027/05/06_06-Prova-Final-2.pdf", copy.deepcopy(other))))
    for n, (day, page, ato, body, blessing) in enumerate(SPECIAL_DAYS, 1):
        p.photo(f"folheto especial {n}, de {day}, p. {page}", changed_lines(new_entry(day), with_leaflet(day, leaflet(MASS + page, ato=ato, body=body, blessing=blessing), f"{day:%Y/%m}/{day:%d_%m}-Prova-Final.pdf")))
    for title, day, name, text in CHRISTMAS_EVES:
        entry = with_leaflet(day, text, f"{day:%Y}/12/05-Povo-Deus-62-{name}-Prova-Final.pdf")
        p.photo(f"24/12/{day.year}, folheto: {title}", changed_lines(new_entry(day), entry))
        p.photo(f"24/12/{day.year}, folheto: {title} (relido)", changed_lines(entry, with_leaflet(day, text, f"{day:%Y}/12/05-Povo-Deus-62-{name}-Prova-Final.pdf", copy.deepcopy(entry))))
    texts = dict(leaflets_of_a_plain_sunday())
    for title, entry in damaged("2027-06-06"):
        if len(entry["tapes"]) == 5 and all("page" in t for t in entry["tapes"]):
            for name in ("completo", "vazio", "só a saudação", "Oração sem aclamação"):
                p.photo(f"folheto {name} num dia {title}", changed_lines(entry, with_leaflet(sunday, texts[name], "2027/05/06_06-Prova-Final-2.pdf", copy.deepcopy(entry))))
    # Um folheto completo, com escolhas sorteadas (sempre as mesmas), em cada quinzena do ano.
    for n in range(26):
        day = date(2027, 1, 10) + timedelta(days=14 * n)
        text, _ = printed_leaflet(day, random.Random(n))
        entry = with_leaflet(day, text, f"{day:%Y/%m}/{day:%d_%m}-Prova-Final.pdf")
        p.photo(f"folheto completo de {day}", changed_lines(new_entry(day), entry))


# ---------- o robô dos folhetos inteiro, com um site da arquidiocese inventado ----------
def sheet(day: date, seed: int, heading: str = "") -> str:
    return heading + printed_leaflet(day, random.Random(seed))[0]


JUNE = {  # arquivo → (texto comum, texto em colunas, texto lido da imagem) ou o código do erro
    "2027/05/39-Povo-Deus-62-27_05_CORPUS-CHRISTI-Prova-Final.pdf": (sheet(date(2027, 5, 27), 1), "", ""),
    "2027/05/39-Povo-Deus-62-27_05_CORPUS-CHRISTI-Esplanada-Prova-Final.pdf": (sheet(date(2027, 5, 27), 2), "", ""),
    "2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Prova-Final.pdf": (sheet(date(2027, 6, 6), 3), "", ""),
    "2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Prova-Final-2.pdf": (sheet(date(2027, 6, 6), 4, "Brasília, 08 de junho de 2027\n"), "", ""),
    "2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Versao-Celular.pdf": (sheet(date(2027, 6, 6), 5), "", ""),
    "2027/05/aviso-paroquial-06_06.pdf": (sheet(date(2027, 6, 6), 6), "", ""), "2027/05/Povo-de-Deus-06_06.jpg": 404,
    "2027/06/41-Povo-Deus-62-13_06_11o-Domingo-TC-Versao-Celular.pdf": ("", "", sheet(date(2027, 6, 13), 7)),                # só a imagem: OCR
    "2027/06/OPD-42-20_06_12o-Domingo-TC.pdf": ("em desordem", sheet(date(2027, 6, 20), 8), "não devia ler"),                # colunas
    "2027/06/43-Povo-Deus-62-24_06_SAO-JOAO-BATISTA-Prova-Final.pdf": (sheet(date(2027, 6, 24), 9), None, ""),
    "2027/06/43-Povo-Deus-62-24_06_SAO-JOAO-BATISTA-Vigilia-Prova-Final.pdf": (sheet(date(2027, 6, 24), 10), "", ""),
    "2027/06/44-Povo-Deus-62-27_06_13o-Domingo-TC-Prova-Final.pdf": (sheet(date(2027, 6, 27), 11, "Brasília, 26 de setembro de 2027\n"), "", ""),
    "2027/06/45-Povo-Deus-62-04_07_14o-Domingo-TC-Prova-Final.pdf": 500,
    "2027/06/46-Povo-Deus-62-05_07_Segunda-feira-Prova-Final.pdf": ("curto demais", "", "também curto"),
    "2027/06/50-Povo-Deus-62-18_07_16o-Domingo-TC-Prova-Final.pdf": (sheet(date(2027, 7, 18), 12), "", ""),                  # longe demais
}
EVE = {title: text for title, _, _, text in CHRISTMAS_EVES}
CHRISTMAS = {
    "2027/12/04-Povo-Deus-63-24_12_NATAL-Noite-Prova-Final.pdf": (EVE["Missa da Noite"], "", ""),
    "2027/12/05-Povo-Deus-63-25_12_NATAL-Dia-Prova-Final.pdf": (sheet(date(2027, 12, 25), 13), "", ""),
    "2027/12/07-Povo-Deus-63-01_01_MARIA-MAE-DE-DEUS-Prova-Final.pdf": (sheet(date(2028, 1, 1), 14), "", ""),
}
CHRISTMAS_ON_MONDAY = {
    "2028/12/04-Povo-Deus-64-24_12_4o-Domingo-ADVENTO-Prova-Final.pdf": (EVE["4º Domingo do Advento"], "", ""),
    "2028/12/05-Povo-Deus-64-24_12_NATAL-Noite-Prova-Final.pdf": (EVE["Missa da Noite num domingo"], "", ""),
}


def fake_internet(files: dict, folders: str = "abertas", catalog: str = "aberto"):
    """O que o robô recebe de cada endereço, e o que o leitor de PDF e o OCR devolvem."""
    urls = [UPLOADS + name for name in files]

    class Answer:
        def __init__(self, code=200, content=b"", data=None):
            self.status_code, self.ok, self.content, self.text, self.data = code, code < 400, content, content.decode(), data

        def json(self):
            return self.data

        def raise_for_status(self):
            if not self.ok:
                raise OSError(f"erro {self.status_code}")

    def get(url, params=None, headers=None, timeout=None):
        if not timeout:
            raise AssertionError("pedido sem tempo máximo")
        if url in urls:
            made = files[url.removeprefix(UPLOADS)]
            return Answer(made) if isinstance(made, int) else Answer(content=json.dumps(made).encode())
        if url.endswith("/wp/v2/media"):
            if catalog == "fora do ar":
                raise OSError(catalog)
            if catalog == "proibido":
                return Answer(401, data={"code": "rest_forbidden"})
            # A primeira página vem cheia de fotos; os folhetos estão na segunda.
            photos = [{"source_url": UPLOADS + f"2027/05/povo-de-deus-{n}.jpg"} for n in range(100)]
            found = [{"source_url": u} for u in [*urls, "https://arqbrasilia.com.br/povo-de-deus-06_06.pdf"]] + [{"source_url": None}, {}]
            return Answer(data={1: photos, 2: found}.get(params["page"], []))
        if folders == "fora do ar":
            raise OSError(folders)
        inside = [u.rsplit("/", 1)[1] for u in urls if u.startswith(url)]
        page = "".join(f'<a href="{name}">x</a><a>y</a>' for name in inside).encode()
        return Answer(403 if folders == "fechadas" else 200, page)          # (fechada: o que vier na página do erro não vale)

    class Reader:
        def __init__(self, stream):
            plain, columns, _ = json.loads(stream.read())

            def text(extraction_mode="plain"):
                if extraction_mode == "layout" and columns is None:
                    raise ValueError("sem colunas")
                return columns if extraction_mode == "layout" else plain
            self.pages = [type("Page", (), {"extract_text": staticmethod(text)}), type("Page", (), {"extract_text": staticmethod(lambda **options: None)})]

    def run(command, **options):
        if not options.get("timeout"):
            raise AssertionError("programa sem tempo máximo")
        print("programa:", *(x if not x.startswith("/") else Path(x).name for x in command))
        if command[0] == "pdftoppm":
            text = json.loads(Path(command[-2]).read_bytes())[2]
            for n in range(2):
                Path(f"{command[-1]}-{n + 1}.png").write_text(text if n == 0 else "fim", encoding="utf-8")
            return type("Done", (), {"returncode": 0, "stdout": ""})
        return type("Done", (), {"returncode": 0, "stdout": Path(command[1]).read_text(encoding="utf-8")})
    return {"requests": type("Requests", (), {"get": staticmethod(get)}), "PdfReader": Reader,
            "subprocess": type("Programs", (), {"run": staticmethod(run)}), "shutil": type("Which", (), {"which": staticmethod(lambda name: "/usr/bin/" + name)})}


def robot_photos(p: Portrait) -> None:
    names = ("requests", "PdfReader", "subprocess", "shutil", "datetime", "DATA_FILE", "STATUS_FILE", "only_dates")
    keep = {n: getattr(uf, n) for n in names}

    def days(first: date, many: int) -> dict:
        return {(first + timedelta(days=n)).isoformat(): new_entry(first + timedelta(days=n)) for n in range(many)}

    with tempfile.TemporaryDirectory() as tmp:
        uf.DATA_FILE, uf.STATUS_FILE = Path(tmp) / "data.js", Path(tmp) / "status.js"

        def scene(title: str, moment: datetime, internet: dict, before: dict, only: str = "", status: dict | None = None) -> dict:
            for name, value in internet.items():
                setattr(uf, name, value)
            uf.datetime, uf.only_dates = fake_clock(moment), lambda: set(filter(None, only.split(",")))
            uf.save_data(before)
            if status is not None:
                uf.STATUS_FILE.write_text(f"window.MISSAL_STATUS = {json.dumps(status)};\n", encoding="utf-8")
            got, said = silent(uf.main)
            after = uf.load_data()
            lines = [f"devolveu {show(got)}", *said]
            for key in after:
                lines += [f"{key}: {x}" for x in changed_lines(before[key], after[key])]
            p.photo(f"robô dos folhetos: {title}", [*lines, f"status {show(uf.load_status())}"])
            return after

        try:
            june, now = days(date(2027, 5, 20), 60), datetime(2027, 6, 2, 10, 0)
            done = scene("semana comum, pastas abertas", now, fake_internet(JUNE, catalog="proibido"), june, status={"availableThrough": "2027-06-03"})
            scene("de novo, nada muda", now, fake_internet(JUNE), done)
            scene("pastas fechadas, só o catálogo", now, fake_internet(JUNE, "fechadas"), june, status={})
            scene("só uma data", now, fake_internet(JUNE), june, only="2027-06-06,2027-06-24")
            scene("tudo fora do ar", now, fake_internet(JUNE, "fora do ar", "fora do ar"), june)
            # Dias que ficaram pela metade: relidos pelo link que já tinham; com arquivo mais novo na lista, vale o novo.
            half = copy.deepcopy(done)
            for key in ("2027-06-06", "2027-06-13", "2027-06-24"):
                fresh = new_entry(date.fromisoformat(key))
                half[key] = {**fresh, **{f: v for f, v in done[key].items() if f.startswith("folheto")}, "ritesPendingOfficial": True}
            scene("dias pela metade, fora do ar", now, fake_internet(JUNE, "fora do ar", "fora do ar"), half)
            scene("dias pela metade na semana de São João, fora do ar", datetime(2027, 6, 22, 10, 0), fake_internet(JUNE, "fora do ar", "fora do ar"), {k: v for k, v in half.items() if k != "2027-06-27"}, status={})
            scene("dias pela metade, só uma data", now, fake_internet(JUNE, "fora do ar", "fora do ar"), half, only="2027-06-13")
            half["2027-06-06"]["folhetoDesktopUrl"] = next(UPLOADS + n for n in JUNE if n.endswith("TC-Prova-Final.pdf"))
            scene("dias pela metade, com arquivo novo", now, fake_internet(JUNE), half)
            scene("domingo à noite", datetime(2027, 6, 6, 23, 50), fake_internet(JUNE), done)
            scene("segunda-feira, sem o próximo", datetime(2027, 6, 28, 0, 10), fake_internet(JUNE), done)
            weekday = {n: v for n, v in JUNE.items() if "24_06" in n} | {"2027/06/43-Povo-Deus-62-24_06_SAO-JOAO-BATISTA-Versao-Celular.pdf": (sheet(date(2027, 6, 24), 15), "", ""),
                       "2027/06/43-Povo-Deus-62-25_06_Sexta-feira-Prova-Final.pdf": ("SAUDAÇÃO INICIAL\nA graça e a paz de Deus, nosso Pai", "", "também curto")}
            scene("solenidade na quinta-feira, com versão de celular, e o domingo ainda não saiu", datetime(2027, 6, 22, 10, 0), fake_internet(weekday), june, status={})
            for title, body in (("que não existe", None), ("estragado", "estragado"), ("cortado no meio", "window.MISSAL_STATUS = {\"a\": 1, };\n"), ("inteiro", "window.MISSAL_STATUS = {\"a\": 1};\n")):
                uf.STATUS_FILE.unlink(missing_ok=True)
                if body is not None:
                    uf.STATUS_FILE.write_text(body, encoding="utf-8")
                got = [show(silent(uf.load_status)[0])]
                for urls in ({"desktop": "a", "mobile": "b"}, {"desktop": "a"}, {"mobile": "b"}, {"generic": "c"}, {}):
                    silent(uf.save_leaflet_status, "2027-06-06", urls)
                    got.append(f"{show(urls)} → {show(uf.load_status())}")
                p.photo(f"arquivo do status {title}", got)
            scene("Natal", datetime(2027, 12, 19, 12, 0), fake_internet(CHRISTMAS), days(date(2027, 12, 15), 25), status={})
            scene("Natal na segunda-feira", datetime(2028, 12, 19, 12, 0), fake_internet(CHRISTMAS_ON_MONDAY), days(date(2028, 12, 15), 12), status={})
            for title, moment in (("catálogo antigo", datetime(2027, 1, 15)),):
                scene(title, moment, fake_internet(JUNE), days(date(2027, 1, 10), 20), status={})
        finally:
            for name, value in keep.items():
                setattr(uf, name, value)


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
    texts = [None, ("578", "Advento"), ("585", "Tempo Comum VI"), ("579", "Natal"), ("579", "Início do ano"), ("581", "Tempo Pascal"), ("314", "Páscoa do Senhor")]
    easter_own, christmas_own = dict(own, page="314"), dict(own, page="579")
    table(p, "página da bênção", lambda printed, text, mine, wrong=None: uf.blessing_page({"page": printed, "text": text, "wrong": wrong}, mine),
          [(a, b, c) for a in (None, "139", "159", "578", "585", "129", "314", "581") for b in texts for c in (own, guess, easter_own, christmas_own)] + [(None, b, c, w) for b in texts[:2] for c in (own, guess, easter_own) for w in ("999", "814", "539", "081")])
    table(p, "título da bênção", lc.blessing_title, [(str(n), day) for n in range(578, 594) for day in (
        plain, advent, lent, easter_day, date(2027, 5, 9), date(2027, 5, 16), date(2027, 1, 1), date(2027, 1, 3), date(2027, 11, 2), date(2027, 8, 6),
        date(2027, 7, 4), date(2027, 11, 18), date(2027, 11, 7), date(2027, 11, 9), date(2027, 8, 15), date(2027, 10, 12), date(2027, 12, 25), date(2027, 3, 21), date(2027, 5, 23))]
        + [(x, plain) for x in ("139", "166", "273", "129")])
    names = ["2026/12/05-Povo-Deus-62-24_12_NATAL-Noite-Prova-Final.pdf", "2026/12/06-Povo-Deus-62-25_12_NATAL-Dia-Prova-Final-1.pdf", "2026/12/08-Povo-Deus-62-01_01_MARIA-Prova-Final.pdf",
             "2027/01/09-Povo-Deus-62-03_01_EPIFANIA-Versao-Celular.pdf", "2027/01/50-Povo-Deus-61-28_11_Domingo-Prova-Final.pdf", "2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Prova-Final-2.pdf",
             "2027/05/40-Povo-Deus-62-06_06_VIGILIA-de-Festa.pdf", "2027/05/OPD-6-de-junho-de-2027.pdf", "2027/05/Povo-de-Deus-31_02.pdf", "2027/05/Povo-de-Deus-Esplanada-27_05-CORPUS-CHRISTI.pdf",
             "2025/11/Povo-Deus-30_11.pdf", "2027/05/sem-data.pdf", "2027/05/foto-06_06.jpg", "sem-pasta-06_06.pdf", "2027/06/Povo%20de%20Deus%2013_06%20Prova%20Final.pdf"]
    urls = [UPLOADS + n for n in names]
    table(p, "data do folheto", uf.leaflet_date_from_filename, urls)
    before = uf.datetime
    for moment in (datetime(2027, 1, 15), datetime(2027, 6, 2), datetime(2027, 12, 10)):       # pasta de cada mês × data de cada mês
        uf.datetime = fake_clock(moment)
        p.photo(f"data do folheto pelo nome do arquivo, em {moment:%d/%m/%Y}", [
            f"pasta {year}/{sent:02d}, dias 15_01 a 15_12: " + " ".join(uf.leaflet_date_from_filename(f"{UPLOADS}{year}/{sent:02d}/Povo-de-Deus-15_{month:02d}.pdf") or "—" for month in range(1, 13))
            for year in (moment.year - 1, moment.year) for sent in range(1, 13)])
    for year in (2026, 2027):
        lines = []
        for month in range(1, 13):
            uf.datetime = fake_clock(datetime(year, month, 15))
            lines.append(f"{month:02d}/{year}: " + " ".join(f"{y}/{m:02d}" for y, m in uf.candidate_months()))
        p.photo(f"pastas procuradas em cada mês de {year}", lines)
    uf.datetime = before
    table(p, "tipo do arquivo", uf.leaflet_variant, urls)
    table(p, "versão do arquivo", uf.leaflet_version, urls)
    table(p, "Missa do arquivo", uf.leaflet_kind, [(u, d) for u in urls[:7] + urls[9:10] for d in (date(2027, 12, 24), date(2028, 12, 24), plain)])
    table(p, "mais novos", uf.newest_leaflets, [(urls,), (urls[5:7] + [UPLOADS + "2027/05/40-Povo-Deus-62-06_06_10o-Domingo-TC-Prova-Final.pdf"],), ([],)])
    table(p, "domingo da semana", uf.target_sunday, [(date(2027, 6, d),) for d in range(1, 8)])
    table(p, "ordem dos arquivos", uf.newest_leaflets, [([UPLOADS + f"2027/05/40-Povo-Deus-62-06_06{x}.pdf" for x in ("-Versao-Celular", "", "-Prova-Final", "-Prova-Final-1", "-Prova-Final-3")],), ([UPLOADS + f"2027/{m}/40-Povo-Deus-62-06_06-Prova-Final{x}.pdf" for m, x in (("06", ""), ("05", "-3"))],)])
    table(p, "parecido", uf._similar, [("quaresma", "quaresma"), ("quaresm", "quaresma"), ("quar", "quaresma"), ("dosdomingosdotempo", "dosdomingosdotempocomum"), ("tempocomum", "dosdomingosdotempocomum"), ("", "quaresma"), ("abcdef", "abcdeg"), ("natal", "natal")])
    table(p, "data escrita no folheto", uf.parse_date, ["Brasília, 1º de janeiro de 2027", "Brasilia 06 de junho de 2027", "Brasília, 6 de junho", "Brasília, 31 de brumário de 2027", "", "x" * 6000 + "Brasília, 6 de junho de 2027"])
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
        ("dos Defuntos IV", "521"), ("do Advento I - As duas vindas de Cristo", None), ("do Advento", "451"), ("Paixão", "464"), ("da Paixão do Senhor II - A vitória da Paixão", "465"), ("dos Santos Pastores", "504"), ("dos Santos Pastores I", "505"),
        ("próprio - A Samaritana", "187"), ("próprio - A Samaritana", None), ("próprio", "187", ("Prefácio próprio — A Samaritana", "187")), ("A Transfiguração do Senhor", None, ("Prefácio próprio — A Transfiguração do Senhor", "178")), ("próprio - Lázaro", "187"),
        ("dos Domingos do Tempo Comum I", "476"), ("dos Domingos do Tempo Comum", None), ("O mistério pascal e o povo de Deus", None), ("O mistério", None), ("de Nossa Senhora - A maternidade da Bem-aventurada Virgem Maria", None), ("próprio", "138"), ("próprio", "138", ("Prefácio próprio — X", "138")), ("", "509"), ("palavras perdidas", None), ("palavras perdidas", "509"), ("da Páscoa I - O mistério pascal", "464"), ("da Páscoa V", "468")])
    # Cada prefácio do Missal escrito pela metade, com uma letra trocada, com a página do vizinho…
    rows, lines, doubts = uf._preface_rows(), [], []
    for at, (title, page, subtitle, _) in enumerate(rows):
        words, near = subtitle.split(), rows[at - 1][1]
        half = max(1, (len(words) + 1) // 2)
        forms = ((f"{title} - {subtitle}", None), (f"{title} - {subtitle}", near), (f"{title} - {' '.join(words[:half])}", None), (f"{title} - {' '.join(words[half:])}", page), (subtitle, None), (" ".join(words[:half]), page),
                (" ".join(words[half:]), None), (subtitle[: len(subtitle) * 3 // 5], None), (subtitle.replace("a", "o", 1), None), (title[:-1], page), (title, near), (f"{subtitle} Na verdade é digno e justo", None))
        for name, printed in forms[at % 3::3]:            # (quatro das doze formas em cada um, para não demorar)
            got = uf._choose_preface(name, printed)
            lines.append(f"{name} (p. {printed}) → {got and ' '.join(got[:2])}")
            if not got or got[1] != page:
                doubts.append(lines[-1])
    p.photo("cada prefácio cortado, com letra trocada ou com a página do vizinho (escritos: os que ficam na dúvida)", lines, [f"{len(lines) - len(doubts)} reconhecidos, {len(doubts)} na dúvida", *doubts])
    prayers = [(page, title.replace("Oração Eucarística", "ORAÇÃO EUCARÍSTICA")) for page, title in rt.OE_BY_PAGE.items()]
    phrases = {page: words[0] for pages, words in uf.OE_PHRASES for page in pages}
    table(p, "Oração cortada", lambda text: uf._read_oe(uf._plain(text), uf.leaflet_compact(text)), [text for at, (page, title) in enumerate(prayers) for text in (
        title, f"{title} - MR., p.{page}", f"{title} - MR., p.{prayers[at - 1][0]}", f"ORAÇÃO EUCARÍSTICA - MR., p.{page}", f"MR., p.{page} {phrases.get(page, '')}", phrases.get(page, ""), f"{title} {phrases.get(prayers[at - 1][0], '')}",
        f"{title[: len(title) * 3 // 5]} - MR., p.{page}", f"{title} - MR., p.{page} ORAÇÃO EUCARÍSTICA II - MR., p.536")])
    texts = dict(leaflets_of_a_plain_sunday(), **{f"especial {n}, de {x[0]}, p. {x[1]}": leaflet(MASS + x[1], ato=x[2], body=x[3], blessing=x[4]) for n, x in enumerate(SPECIAL_DAYS, 1)})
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
    # Santo que falta na lista entra sozinho, com a data, a situação e as marcações; o arquivo só é gravado quando muda.
    today = date(2027, 6, 1)
    rows = build_devotions.compute_saints(today)
    for title, have in (("faltam três santos", [r for r in rows if r["n"] not in ("São Barnabé, Apóstolo", "Santa Mônica", "Natividade de São João Batista") and not r["n"].startswith(("São Barnabé", "Santa Mônica"))]), ("falta a lista inteira", [])):
        got, said = silent(build_devotions._auto_complete, today, have)
        got = got if isinstance(got, list) else [got]
        p.photo(f"aba das Missas votivas: {title}", [*said, *(show(r) for r in got)], [*said[:4], *(show(r) for r in got[:4]), f"{len(got)} linhas"])
    before = build_devotions.OUT, sys.argv
    with tempfile.TemporaryDirectory() as tmp:
        try:
            build_devotions.OUT = Path(tmp) / "devocoes.js"
            for title, when in (("primeira vez", "2027-06-01"), ("de novo no mesmo dia", "2027-06-01"), ("no dia seguinte", "2027-06-02")):
                sys.argv = ["build_devotions.py", when]
                got, said = silent(build_devotions.main)
                body = build_devotions.OUT.read_text(encoding="utf-8")
                p.photo(f"arquivo das Missas votivas: {title}", [f"devolveu {show(got)}", *said, body], [*said, f"{body[:60]} … {len(body)} letras"])
        finally:
            build_devotions.OUT, sys.argv = before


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
        damage(f"{field} errado, com folheto", lambda e, f=field: e.update({f: "Outra  coisa "}))
    for n in range(5):
        for field in ("page", "title", "details"):
            damage(f"fita {n + 1} sem {field}", lambda e, n=n, f=field: e["tapes"][n].pop(f, None))
        damage(f"fita {n + 1} com página errada", lambda e, n=n: e["tapes"][n].update(page="999"))
        damage(f"fita {n + 1} com página errada, com folheto", lambda e, n=n: e["tapes"][n].update(page="999"))
        damage(f"fita {n + 1} a menos", lambda e, n=n: e["tapes"].pop(n))
        damage(f"fita {n + 1} não indicada", lambda e, n=n: e["tapes"][n].update(page="—", notIndicated=True))
    for n in range(5):
        damage(f"fita {n + 1} não indicada, mas com página", lambda e, n=n: e["tapes"][n].update(notIndicated=True))
        damage(f"fita {n + 1} não indicada, mas com página, com folheto", lambda e, n=n: e["tapes"][n].update(notIndicated=True))
        damage(f"fita {n + 1} que deixou de ser conferida, com folheto", lambda e, n=n: (e["tapes"][n].pop("verifiedByFolheto"), e.update(officialVerifiedParts=[x for x in (1, 2, 3, 4, 5) if x != n + 1])))
        damage(f"fita {n + 1} marcada como conferida, mas fora da lista, com folheto", lambda e, n=n: e.update(officialVerifiedParts=[x for x in (1, 2, 3, 4, 5) if x != n + 1]))
        damage(f"fita {n + 1} a conferir no folheto", lambda e, n=n: e["tapes"][n].update(page="—", title=e["tapes"][n]["title"].split(" — ")[0] + " — a conferir no folheto"))
        damage(f"fita {n + 1} sem a marca de sugestão", lambda e, n=n: (e["tapes"][n].pop("suggestion", None), e["tapes"][n].update(details=[[a.replace(" • sugestão", ""), b.replace(" • sugestão", "")] for a, b in e["tapes"][n]["details"]])))
    damage("sem a lista do que foi conferido, com folheto", lambda e: e.pop("officialVerifiedParts"))
    for title, rows in (("ato penitencial que não existe", [["Ato Penitencial — palavras soltas", "x"]]), ("sem o ato penitencial", []), ("ato penitencial de outra fórmula", [["Ato Penitencial — Segunda fórmula, 1ª opção", "x"]])):
        for where in ("", ", com folheto"):
            damage(title + where, lambda e, rows=rows: e["tapes"][0].update(details=[["Saudação B", "x"], *copy.deepcopy(rows)]))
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
                generate_daily.datetime = auto_fix.datetime = vd.datetime = cq.datetime = fake_clock(moment)
                title = f"{moment:%d/%m/%Y %Hh%M}"
                for name, work in (("gerar", generate_daily.main), ("corrigir", auto_fix.main), ("validar", vd.main), ("validar de novo", vd.main)):
                    got, said = silent(work)
                    p.photo(f"{name} em {title}", [f"devolveu {show(got)}", *said])
                now = vd.load_js_object(data_file, "window.MISSAL_DATA")
                p.photo(f"dias em {title}", [*(f"{k}: {hashlib.sha256(json.dumps(v, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:8]}" for k, v in sorted(now.items()))], [f"{len(now)} dias: {min(now)} a {max(now)}"])
                status = vd.load_js_object(status_file, "window.MISSAL_STATUS")
                p.photo(f"status em {title}", [f"{k} = {show(v)}" for k, v in sorted(status.items()) if k != "contentVersion"] + [f"versão {status.get('contentVersion')}"])
            # Cada defeito, um por vez, nos dois consertos.
            auto_fix.datetime = vd.datetime = cq.datetime = fake_clock(datetime(2027, 6, 5, 6, 0))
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
            # Quando o domingo e os dias com folheto aparecem antes da hora, e o que o status guarda de um dia para o outro.
            sunday, whole = "2027-06-06", with_leaflet(date(2027, 6, 6), dict(leaflets_of_a_plain_sunday())["completo"], "2027/05/06_06-Prova-Final.pdf")

            def sunday_with(change, entry=None):
                entry = copy.deepcopy(entry or new_entry(date(2027, 6, 6)))
                change(entry)
                return entry
            blank = {"page": "—", "title": "Bênção Solene — a conferir no folheto"}
            sundays = [("sem folheto", new_entry(date(2027, 6, 6))), ("com o folheto inteiro", whole), ("com o folheto pela metade", with_leaflet(date(2027, 6, 6), "SAUDAÇÃO INICIAL\nA graça e a paz de Deus, nosso Pai", "2027/05/06_06-Prova-Final.pdf")),
                       ("com a bênção a conferir no folheto", sunday_with(lambda e: e["tapes"][4].update(blank), whole)), ("com a bênção a conferir, sem folheto", sunday_with(lambda e: e["tapes"][4].update(blank))),
                       ("com a página a conferir", sunday_with(lambda e: (e["tapes"][1].update(page="—", pageUnverified=True), e.update(dailySourceVerified=True)))), ("com a bênção que não existe no dia", sunday_with(lambda e: e["tapes"][4].update(page="—", title="Bênção Solene — não há neste dia", notIndicated=True))),
                       ("com quatro fitas", sunday_with(lambda e: e["tapes"].pop(), whole)), ("fora da lista", None)]
            base = {(date(2027, 6, 1) + timedelta(days=n)).isoformat(): new_entry(date(2027, 6, 1) + timedelta(days=n)) for n in range(20)}
            for key, page in (("2027-06-08", "392"), ("2027-06-11", "730")):       # dias de semana com folheto próprio
                base[key] = with_leaflet(date.fromisoformat(key), leaflet(MASS + str(base[key]["tapes"][1]["page"])), f"2027/06/{key[8:]}_06-Prova-Final.pdf")
            links = {"sundayLeafletDate": sunday, "sundayLeafletDesktopUrl": "https://a", "sundayLeafletMobileUrl": "https://b", "sundayLeafletUrl": "https://b", "sundayPreview": sunday}
            for title, entry in sundays:
                lines, whole_status = [], []
                for moment in (datetime(2027, 6, 1, 10), datetime(2027, 6, 3, 10), datetime(2027, 6, 4, 23, 30), datetime(2027, 6, 5, 10), datetime(2027, 6, 6, 4, 59), datetime(2027, 6, 6, 5, 0), datetime(2027, 6, 7, 10)):
                    data = {**base, sunday: entry} if entry else {k: v for k, v in base.items() if k != sunday}
                    status_file.write_text("estragado" if moment.day == 3 else f"window.MISSAL_STATUS = {json.dumps(links)};\n", encoding="utf-8")
                    for later in (0, 1):                     # uma hora depois, nada mudou: a hora da última atualização continua
                        vd.datetime = fake_clock(moment + timedelta(minutes=later))
                        got, said = silent(vd.save_status, (moment.date() + timedelta(days=1)).isoformat(), data)
                        status = vd.load_js_object(status_file, "window.MISSAL_STATUS")
                        whole_status += [f"{k} = {show(v)}" for k, v in sorted(status.items())]
                        lines.append(f"{title}, {('seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom')[moment.weekday()]} {moment + timedelta(minutes=later):%d/%m %Hh%M}: domingo {'liberado' if status.get('sundayPreview') == sunday else status.get('sundayPreview') or 'ainda não'}; com folheto {status.get('leafletPreviews') or 'nenhum'}; "
                                     f"{status['validation']} {status['validationDetails']['unverifiedMissalPages']}; atualizado {status['lastSuccessfulUpdateAt'][5:16]}; folheto do domingo {status.get('sundayLeafletDate')}{' ' + show(got) if got is not None else ''}{' / '.join(said)}")
                p.photo(f"status: domingo {title}", lines + whole_status, lines)
            # A conferência e o corretor passam por hoje e amanhã, e não mexem no que já passou.
            days = {(date(2027, 6, 4) + timedelta(days=n)).isoformat(): new_entry(date(2027, 6, 4) + timedelta(days=n)) for n in range(4)}
            days[sunday] = copy.deepcopy(whole)
            for title, change in (("linha do título antiga", lambda e: e.update(subtitle="Ano A")), ("prefácio com a explicação antiga", lambda e: e["tapes"][2].update(details=[["Uso", "antigo"]])),
                                  ("sem o título da Missa", lambda e: e["tapes"][1].update(title="")), ("sem a aclamação", lambda e: e["tapes"][3].update(details=[["Aclamação", " "]])),
                                  ("com a página da Missa errada", lambda e: e["tapes"][1].update(page="999")), ("com duas fitas 2", lambda e: e["tapes"][2].update(n=2)),
                                  ("com a página do prefácio errada", lambda e: e["tapes"][2].update(page="999"))):
                for name, module, work, moment in (("conferência", vd, vd.main, datetime(2027, 6, 5, 6, 0)), ("corretor", auto_fix, auto_fix.main, datetime(2027, 6, 5, 6, 0)),
                                                   ("corretor, no próprio domingo", auto_fix, auto_fix.main, datetime(2027, 6, 6, 0, 20))):
                    module.datetime = cq.datetime = fake_clock(moment)
                    old = copy.deepcopy(days)
                    for entry in old.values():
                        change(entry)
                    vd.save_data(old)
                    status_file.unlink(missing_ok=True)
                    got, said = silent(work)
                    now = vd.load_js_object(data_file, "window.MISSAL_DATA")
                    p.photo(f"{name}: quatro dias {title}", [f"devolveu {show(got)}", *said, *(f"{k}: {x}" for k in now for x in changed_lines(old[k], now[k]))])
            # Sexta-feira Santa: a fita dos Ritos Iniciais não existe nesse dia, com folheto ou sem.
            friday = with_leaflet(date(2027, 3, 26), leaflet(MASS + str(new_entry(date(2027, 3, 26))["tapes"][1]["page"])), "2027/03/26_03-Prova-Final.pdf")
            wrong = copy.deepcopy(friday)
            wrong["tapes"][0] = copy.deepcopy(new_entry(date(2027, 3, 25))["tapes"][0])
            fixed = copy.deepcopy(wrong)
            got, said = silent(auto_fix.fix_entry, "2027-03-26", fixed)
            p.photo("corretor: Sexta-feira Santa com os Ritos Iniciais de outro dia", [f"disse {show(got)}", *said, *changed_lines(wrong, fixed), f"ficou como era: {fixed == friday}"])
        finally:
            for module, name, value in keep:
                setattr(module, name, value)


def current() -> list[str]:
    """O retrato é o mesmo em qualquer dia em que rodar: nenhum robô vê o relógio de verdade. (Em 23/12/2026, uma cena nova usava o
    do porteiro, e as publicações parariam em 7/6/2027; quem percebeu foi analise/robo_no_futuro.py.)"""
    p, here = Portrait(), Path(__file__).resolve().parent
    clocks = [(m, m.datetime) for m in list(sys.modules.values()) if Path(getattr(m, "__file__", None) or "/").parent == here and m.__name__ != __name__ and hasattr(m, "datetime")]
    assert {m.__name__ for m, _ in clocks} >= {"update_folheto", "validate_daily", "check_quality", "auto_fix", "generate_daily", "build_devotions"}
    try:
        for m, _ in clocks:
            m.datetime = fake_clock(datetime(2027, 5, 30, 10, 0))
        leaflet_photos(p)
        decision_photos(p)
        devotion_photos(p)
        machine_photos(p)
        robot_photos(p)
    finally:
        for m, clock in clocks:
            m.datetime = clock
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
