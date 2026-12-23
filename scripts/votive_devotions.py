#!/usr/bin/env python3
"""Devoções fora do calendário do Missal: robô que identifica o Tempo.

Para cada devoção com data fixa, encontra a próxima vez que ela acontece
(hoje inclusive) e, pelo calendário perpétuo do site, descobre o Tempo
litúrgico daquele dia, se a Missa votiva é permitida e qual formulário do
Comum usar (página do Missal). Devoções sem data usam o dia de hoje.
Roda em toda atualização do robô; o resultado vai para devocoes.js.

Regras da Missa votiva (Instrução Geral do Missal Romano, n. 375–376):
- permitida nos dias de semana do Tempo Comum, mesmo com memória facultativa;
- em memória obrigatória e nos dias de semana do Advento até 16/12, do Natal
  desde 2/1 e da Páscoa depois da Oitava: só por necessidade pastoral;
  (nesses dias de semana, sem memória obrigatória, pode-se também escolher a
  Missa de um santo que conste do Martirológio Romano naquele dia: n. 355b);
- não se celebra em domingos, solenidades, festas, Quaresma, Semana Santa,
  Tríduo, Oitava da Páscoa, Natal até 1/1, Advento de 17 a 24/12 e no dia de
  Todos os Fiéis Defuntos (2/11), que tem as suas próprias Missas.
"""
from __future__ import annotations

from datetime import date

import liturgical_calendar as lc

WEEKDAYS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
            "sexta-feira", "sábado", "domingo"]

# Devoções e santos populares que NÃO estão no calendário do Missal Romano
# (conferido no PDF do Missal). id, nome, mês/dia (ou None), tipo.
# Santa Teresa de Calcutá (decreto de 24/12/2024) e São João Henrique Newman
# (decreto de 9/11/2025) já são memórias facultativas do Calendário Romano
# Geral, mas entraram depois da impressão do Missal de 2023: usam o Comum. O
# calendário do dia também as conhece ("after_missal" no missal-calendar-index.json).
DEVOTIONS = [
    ("gracas", "Nossa Senhora das Graças (Medalha Milagrosa)", (11, 27), "nsra"),
    ("socorro", "Nossa Senhora do Perpétuo Socorro", (6, 27), "nsra"),
    ("auxiliadora", "Nossa Senhora Auxiliadora", (5, 24), "nsra"),
    ("caravaggio", "Nossa Senhora de Caravaggio", (5, 26), "nsra"),
    ("bomconselho", "Nossa Senhora do Bom Conselho", (4, 26), "nsra"),
    ("merces", "Nossa Senhora das Mercês", (9, 24), "nsra"),
    ("salete", "Nossa Senhora da Salete", (9, 19), "nsra"),
    ("navegantes", "Nossa Senhora dos Navegantes", (2, 2), "nsra"),
    ("candeias", "Nossa Senhora da Luz (das Candeias)", (2, 2), "nsra"),
    ("nazare", "Nossa Senhora de Nazaré", None, "nsra"),
    ("penha", "Nossa Senhora da Penha", None, "nsra"),
    ("desatadora", "Nossa Senhora Desatadora dos Nós", None, "nsra"),
    ("bomparto", "Nossa Senhora do Bom Parto", None, "nsra"),
    ("cabeca", "Nossa Senhora da Cabeça", None, "nsra"),
    ("abadia", "Nossa Senhora da Abadia", None, "nsra"),
    ("gloria", "Nossa Senhora da Glória", None, "nsra"),
    ("piedade", "Nossa Senhora da Piedade", None, "nsra"),
    ("medianeira", "Nossa Senhora Medianeira", None, "nsra"),
    ("desterro", "Nossa Senhora do Desterro", None, "nsra"),
    ("pompeia", "Nossa Senhora do Rosário de Pompeia", None, "nsra"),
    ("copacabana", "Nossa Senhora de Copacabana", None, "nsra"),
    ("paieterno", "Divino Pai Eterno", None, "trindade"),
    ("expedito", "Santo Expedito, mártir", (4, 19), "martir"),
    ("cristovao", "São Cristóvão, mártir", (7, 25), "martir"),
    ("valentim", "São Valentim, mártir", (2, 14), "martir"),
    ("filomena", "Santa Filomena, virgem e mártir", (8, 11), "virgem_martir"),
    ("barbara", "Santa Bárbara, virgem e mártir", (12, 4), "virgem_martir"),
    ("onofre", "Santo Onofre, eremita", (6, 12), "monge"),
    ("amaro", "Santo Amaro (São Mauro), abade", (1, 15), "abade"),
    ("roque", "São Roque", (8, 16), "misericordia"),
    ("calcuta", "Santa Teresa de Calcutá, virgem", (9, 5), "misericordia_religiosa"),
    ("newman", "São João Henrique Newman, presbítero e doutor da Igreja", (10, 9), "doutor"),
    ("gianna", "Santa Gianna Beretta Molla", (4, 28), "santa_mulher"),
    ("josemaria", "São Josemaria Escrivá, presbítero", (6, 26), "pastor"),
]

# Santos desta lista que estão no Martirológio Romano (edição de 2004) no dia indicado e podem
# cair num dia de semana do Advento ou da Páscoa: ali valem como memória facultativa (n. 355b).
# Santo Expedito não está no Martirológio atual: continua como Missa votiva.
IN_MARTYROLOGY = {"barbara", "gianna", "onofre"}

# Por tipo: cor, prefácio (título, página) e bênção (página, título).
# Páginas conferidas no PDF do Missal Romano.
KINDS = {
    "nsra": ("Branca", ("Prefácio da Bem-aventurada Virgem Maria I a V", "493–497"), ("585", "Bênção Solene — Bem-aventurada Virgem Maria")),
    "trindade": ("Branca", ("O mistério da Santíssima Trindade (próprio)", "1132"), ("589", "Bênção: Oração sobre o povo — à escolha")),
    "martir": ("Vermelha", ("Prefácio dos Santos Mártires I ou II", "502 / 503"), ("587", "Bênção Solene — Na festa de um Santo")),
    "virgem_martir": ("Vermelha", ("Prefácio dos Santos Mártires I ou II", "502 / 503"), ("587", "Bênção Solene — Na festa de um Santo")),
    "abade": ("Branca", ("Prefácio das Santas Virgens e dos Religiosos", "508"), ("587", "Bênção Solene — Na festa de um Santo")),
    "monge": ("Branca", ("Prefácio das Santas Virgens e dos Religiosos", "508"), ("587", "Bênção Solene — Na festa de um Santo")),
    "misericordia": ("Branca", ("Prefácio dos Santos I ou II", "500 / 501"), ("587", "Bênção Solene — Na festa de um Santo")),
    "misericordia_religiosa": ("Branca", ("Prefácio das Santas Virgens e dos Religiosos", "508"), ("587", "Bênção Solene — Na festa de um Santo")),
    "santa_mulher": ("Branca", ("Prefácio dos Santos I ou II", "500 / 501"), ("587", "Bênção Solene — Na festa de um Santo")),
    "pastor": ("Branca", ("Prefácio dos Santos Pastores I ou II", "504 / 505"), ("587", "Bênção Solene — Na festa de um Santo")),
    "doutor": ("Branca", ("Prefácio dos Santos Doutores da Igreja I ou II", "506 / 507"), ("587", "Bênção Solene — Na festa de um Santo")),
}

# Comum de Nossa Senhora p. 892 (fora dos tempos fortes), 900 Advento,
# 902 Natal, 903 Tempo Pascal; Comum dos mártires, para um mártir: 911
# (fora do Tempo Pascal) e 916 (Tempo Pascal); para uma virgem mártir: 919;
# um abade 949; um monge 950; obras de misericórdia 954; santas mulheres 957;
# um pastor 927; doutores da Igreja 936; Missa votiva da Santíssima Trindade: 1131.
NSRA_PAGE = {"Advento": "900", "Natal": "902", "Páscoa": "903"}
FORM_NAME = {"Advento": "Advento", "Natal": "Natal", "Páscoa": "Tempo Pascal"}


def next_occurrence(md, today: date) -> date:
    if md is None:
        return today
    for year in (today.year, today.year + 1):
        try:
            day = date(year, *md)
        except ValueError:
            continue
        if day >= today:
            return day
    return date(today.year + 1, *md)


def votive_allowed(day: date, entry: dict) -> tuple[str, str]:
    """Retorna ("sim" | "pastoral" | "nao", motivo)."""
    season = str(entry.get("season", ""))
    grade = str(entry.get("grade", ""))
    celebration = str(entry.get("celebration", ""))
    if day.weekday() == 6:
        return "nao", "cai num domingo"
    if grade in ("Solenidade", "Festa"):
        return "nao", f"é {grade.lower()} ({celebration})"
    if grade == "Comemoração":            # 2/11: só as três Missas do dia (Missal, p. 846)
        return "nao", f"é a {celebration}"
    if season == "Tríduo Pascal" or grade == "Tríduo Pascal":
        return "nao", "cai no Tríduo Pascal"
    if grade == "Semana Santa":
        return "nao", "cai na Semana Santa"
    if grade == "Quarta-feira de Cinzas":
        return "nao", "é Quarta-feira de Cinzas"
    if season == "Quaresma":
        return "nao", "cai na Quaresma"
    if grade == "Oitava da Páscoa":
        return "nao", "cai na Oitava da Páscoa"
    if season == "Natal" and (day.month == 12 or (day.month == 1 and day.day == 1)):
        return "nao", "cai na Oitava do Natal"
    if season == "Advento" and day.month == 12 and day.day >= 17:
        return "nao", "cai entre 17 e 24 de dezembro (Advento)"
    if grade == "Memória":
        return "pastoral", f"é memória obrigatória ({celebration})"
    if season in ("Advento", "Natal", "Páscoa"):
        return "pastoral", "é dia de semana do " + {"Advento": "Advento", "Natal": "Tempo do Natal", "Páscoa": "Tempo Pascal"}[season]
    return "sim", ""


def page_for(kind: str, season: str) -> tuple[str, str]:
    if kind == "nsra":
        return NSRA_PAGE.get(season, "892"), "Comum de Nossa Senhora — " + FORM_NAME.get(season, "Tempo Comum")
    if kind == "trindade":
        return "1131", "Missa votiva da Santíssima Trindade"
    if kind == "martir":
        return ("916", "Comum dos mártires — para um mártir, Tempo Pascal") if season == "Páscoa" \
            else ("911", "Comum dos mártires — para um mártir")
    if kind == "virgem_martir":
        return "919", "Comum dos mártires — para uma virgem mártir"
    if kind == "abade":
        return "949", "Comum dos santos — para um abade"
    if kind == "monge":
        return "950", "Comum dos santos — para um monge"
    if kind == "misericordia_religiosa":
        return "954", "Comum dos santos — para os que praticaram obras de misericórdia (ou Comum das virgens, pág. 939)"
    if kind == "misericordia":
        return "954", "Comum dos santos — para os que praticaram obras de misericórdia"
    if kind == "santa_mulher":
        return "957", "Comum dos santos — para santas mulheres"
    if kind == "pastor":
        return "927", "Comum dos pastores — para um pastor"
    if kind == "doutor":
        return "936", "Comum dos doutores da Igreja"
    raise ValueError(kind)


def compute(today: date) -> dict:
    out = {}
    for ident, name, md, kind in DEVOTIONS:
        day = next_occurrence(md, today)
        entry = lc.build_entry(day)
        season = str(entry.get("season", ""))
        allowed, reason = votive_allowed(day, entry)
        if allowed == "pastoral" and entry["grade"] != "Memória" and ident in IN_MARTYROLOGY:
            allowed, reason = "sim", ""
        page, form = page_for(kind, season)
        out[ident] = {
            "date": day.isoformat(),
            "weekday": WEEKDAYS[day.weekday()],
            "season": season,
            "allowed": allowed,
            "reason": reason,
            "page": page,
            "form": form,
            "fixedDate": md is not None,
            # Nome e dia fixo (MM-DD): usados no "Santo do dia" da tela inicial.
            "name": name,
            "md": f"{md[0]:02d}-{md[1]:02d}" if md else "",
        }
    return out


if __name__ == "__main__":
    import json
    import sys
    when = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    print(json.dumps(compute(when), ensure_ascii=False, indent=1))
