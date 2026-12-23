#!/usr/bin/env python3
"""Gera devocoes.js: santos do Missal e devoções, com a próxima data de cada um.

Roda em toda atualização do robô (para sempre: tudo é calculado a partir da
data de hoje pelo calendário perpétuo do site). Para cada santo do Próprio dos
Santos do Missal Romano (e as memórias móveis), descobre a próxima vez que ele
cai, se naquele dia ele é celebrado (ou se pode ser, ou se fica impedido e
por quê), e monta as marcações do Missal: página da Missa do santo, prefácio,
Oração Eucarística e bênção, com as mesmas regras da tela inicial.
As devoções que não estão no Missal vêm de votive_devotions.py.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import liturgical_calendar as lc  # noqa: E402
import votive_devotions as vd  # noqa: E402
from generate_daily import DAYS_AHEAD  # noqa: E402

OUT = ROOT / "devocoes.js"
# Página da Missa de cada santo (onde começam as orações), conferida no PDF do
# Missal Romano: as já verificadas do site e as demais pelo índice do Missal.
PAGES = json.loads((ROOT / "scripts" / "santos_paginas_missal.json").read_text(encoding="utf-8"))
GRADE = {"S": "Solenidade", "F": "Festa", "M": "Memória", "O": "Memória facultativa", "C": "Comemoração"}
STRONG = ("Advento", "Natal", "Quaresma", "Páscoa", "Tríduo Pascal")


MOVABLE_SAINTS = (("mae-da-igreja", "segunda-feira depois de Pentecostes"),
                  ("imaculado-coracao", "sábado depois do Sagrado Coração"))


def _calendar():
    """Todos os santos e celebrações do Próprio dos Santos (fonte: o mesmo
    calendário que monta a tela inicial)."""
    for key in sorted(lc.SANCTORAL):
        if key in ("01-01", "12-25"):
            continue                     # tratados no Próprio do Tempo
        for item in lc.SANCTORAL[key]:
            if not item.get("after_missal"):     # fora do Missal impresso: já está nas devoções, com o Comum
                yield key, dict(item, key=key)
    for mkey, label in MOVABLE_SAINTS:
        yield mkey, dict(lc.MOVABLE[mkey], rank="M", key=mkey, movable=label)


def _items():
    """Lista base da aba, em ordem de data."""
    yield from _calendar()


def _next_day(item, today: date) -> date:
    for year in range(today.year, today.year + 3):
        for day, entries in sorted(lc.sanctoral_year(year).items()):
            if day < today:
                continue
            if any(e["key"] == item["key"] and e["name"] == item["name"] for e in entries):
                return day
    raise RuntimeError(f"sem data para {item['name']}")


def _status(item, day, li, t):
    celebrated = li.get("sanct") and li["sanct"].get("key") == item["key"] \
        and li["sanct"].get("name") == item["name"]
    if celebrated:
        return "sim", f"celebra-se neste dia ({li['grade'].lower()})"
    if day.weekday() == 6:
        return "nao", "cai num domingo"
    grade = str(li.get("grade", ""))
    if grade in ("Solenidade", "Festa"):
        return "nao", f"é {grade.lower()} ({li['celebration']})"
    if grade == "Comemoração":
        return "nao", f"é a {li['celebration']}"
    if grade in ("Semana Santa", "Tríduo Pascal", "Oitava da Páscoa", "Quarta-feira de Cinzas"):
        return "nao", f"cai na {grade}" if grade != "Tríduo Pascal" else "cai no Tríduo Pascal"
    if item["rank"] in ("O", "M") and grade == "Memória facultativa" and t["season"] == "Tempo Comum":
        return "sim", "memória facultativa: pode celebrar"
    if "comemoração" in str(li.get("note", "")):
        # Quaresma, 17 a 24/12 e Oitava do Natal: "diz-se a Missa do dia litúrgico corrente"
        # (Instrução Geral, n. 355a). A necessidade pastoral do n. 376 não vale para esses dias.
        return "nao", "neste dia faz-se só a comemoração (coleta do santo); a Missa é a do dia"
    if item["rank"] == "O" and grade == "Memória facultativa":
        return "sim", "memória facultativa: pode celebrar"
    if grade == "Memória":              # como qualquer votiva em memória obrigatória (n. 376)
        return "pastoral", f"neste dia celebra-se outra memória ({li['celebration']})"
    return "nao", "neste ano a memória é omitida"


def _markings(item, day, t):
    """Fitas 2 a 5 como se o santo fosse celebrado (regras da tela inicial)."""
    rank = item["rank"]
    info = {"date": day, "temporal_key": t["key"], "season": t["season"], "special": t.get("special"),
            "is_sunday": day.weekday() == 6, "celebration": item["name"],
            "grade": GRADE[rank], "color": lc._saint_color(item["name"], item["key"]),
            "page": PAGES.get(f"{item['key']}|{item['name']}") or str(item.get("page", "—")),
            "saint": lc.short_name(item["name"]), "kind": lc._kind(item["name"]),
            "sanct": item, "source": "santos"}
    if rank in ("M", "O") and t["season"] in STRONG:
        info["seasonal_preface"] = True
    pref = lc._tape_preface(lc._preface(info, t))
    # Para a bênção, a memória facultativa segue a mesma regra da memória.
    bless = lc._tape_blessing(lc._blessing(dict(info, grade="Memória" if rank == "O" else info["grade"]), t))
    solemn = rank in ("S", "F")
    return info, pref, solemn, bless


def compute_saints(today: date) -> list[dict]:
    out = [_saint_row(key, item, today) for key, item in _items()]
    out.append(_mother_of_god(today))
    out.extend(_auto_complete(today, out))
    out.sort(key=lambda x: x["k"] if x["k"][:2].isdigit() else x["date"][5:])
    return out


def _saint_row(key: str, item: dict, today: date) -> dict:
    """Uma linha da aba: próxima data, situação e marcações do Missal."""
    day = _next_day(item, today)
    t = lc.temporal(day)
    li = lc.liturgical_day(day)
    allowed, reason = _status(item, day, li, t)
    info, pref, solemn, bless = _markings(item, day, t)
    if allowed == "sim" and li.get("sanct") and li["sanct"].get("name") == item["name"]:
        # Celebrado de fato: usa exatamente as marcações do próprio dia.
        entry = lc.build_entry(day)
        pref, bless = entry["tapes"][2], entry["tapes"][4]
        solemn = entry["tapes"][3]["page"] == "545"
    return _row(key, item, day, t, allowed, reason, info, pref, solemn, bless)


def _calendar_item(name: str):
    """Acha no calendário do Missal o santo que a tela inicial mostra (pelo
    nome completo ou pelo nome curto)."""
    for key, item in _calendar():
        if name in (item["name"], lc.short_name(item["name"])):
            return key, item
    return None


SKIP_NAMES = {"Oitava do Natal do Senhor", "Santa Maria no Sábado"}


def shown_names(li: dict) -> list[str]:
    """Santos/celebrações que a tela inicial mostra para um dia."""
    names = [] if li.get("source") == "tempo" else [str(li.get("celebration", ""))]
    names += [re.sub(r"\s+—.*$", "", n).strip() for n in str(li.get("saint", "")).split(";")]
    return [n for n in names if n and n != "—" and n not in SKIP_NAMES]


def _auto_complete(today: date, have: list[dict]) -> list[dict]:
    """Robô corretor da aba: qualquer santo que a tela inicial vá mostrar no
    próximo ano e que ainda não esteja na lista entra sozinho, com as
    marcações daquele dia. Assim a aba nunca fica incompleta."""
    listed = [x["n"] for x in have] + [name for _, name, _, _ in vd.DEVOTIONS]
    known = set(listed) | {lc.short_name(n) for n in listed}
    extra, day = {}, today
    # 1) Todo santo do calendário do Missal precisa estar na aba.
    for key, item in _calendar():
        if item["name"] not in known:
            row = dict(_saint_row(key, item, today), auto=True)
            extra[row["n"]] = row
            known |= {row["n"], lc.short_name(row["n"])}
            print(f"Aba Missas votivas: '{row['n']}' acrescentado automaticamente ({row['date']}).")
    # 2) E tudo o que a tela inicial for mostrar no próximo ano também.
    for _ in range(366):
        li = lc.liturgical_day(day)
        for n in shown_names(li):
            if n in known or lc.short_name(n) in known or n in extra:
                continue
            found = _calendar_item(n)
            if found:
                # Santo do calendário: mesmas regras e marcações dos outros
                # (data certa, situação e sugestões do Missal).
                row = dict(_saint_row(found[0], found[1], today), auto=True)
                extra[n] = row
                known |= {row["n"], lc.short_name(row["n"])}
                print(f"Aba Missas votivas: '{row['n']}' acrescentado automaticamente ({row['date']}).")
                continue
            entry = lc.build_entry(day)
            t = lc.temporal(day)
            extra[n] = {"k": day.strftime("%m-%d"), "n": n, "g": str(li.get("grade", "Memória")),
                        "dm": day.strftime("%d/%m"), "date": day.isoformat(),
                        "weekday": vd.WEEKDAYS[day.weekday()], "season": t["season"],
                        "allowed": "sim", "reason": "", "c": entry["color"],
                        "p": entry["tapes"][1]["page"], "pf": entry["tapes"][2],
                        "oe": entry["tapes"][3]["page"] == "545", "b": entry["tapes"][4], "auto": True}
            print(f"Aba Missas votivas: '{n}' acrescentado automaticamente ({day:%d/%m/%Y}).")
        day += timedelta(days=1)
    return list(extra.values())


def _mother_of_god(today: date) -> dict:
    """1º de janeiro, Santa Maria, Mãe de Deus: está no Próprio do Tempo
    (Oitava do Natal), mas é solenidade de Nossa Senhora e entra na aba."""
    day = date(today.year + (0 if (today.month, today.day) == (1, 1) else 1), 1, 1)
    entry = lc.build_entry(day)
    t = lc.temporal(day)
    return {"k": "01-01", "n": "Santa Maria, Mãe de Deus", "g": "Solenidade", "dm": "01/01",
            "date": day.isoformat(), "weekday": vd.WEEKDAYS[day.weekday()], "season": t["season"],
            "allowed": "sim", "reason": "celebra-se neste dia (solenidade)",
            "c": entry["color"], "p": entry["tapes"][1]["page"], "pf": entry["tapes"][2],
            "oe": entry["tapes"][3]["page"] == "545", "b": entry["tapes"][4]}


def _row(key, item, day, t, allowed, reason, info, pref, solemn, bless) -> dict:
    return {
            "k": key, "n": item["name"], "g": GRADE[item["rank"]],
            "dm": item.get("movable") or f"{key[3:]}/{key[:2]}",
            "date": day.isoformat(), "weekday": vd.WEEKDAYS[day.weekday()],
            "season": t["season"], "allowed": allowed, "reason": reason,
            "c": info["color"], "p": info["page"], "pf": pref, "oe": solemn, "b": bless,
    }


def compute_saturday(today: date) -> dict:
    """Santa Maria no Sábado: memória facultativa nos sábados do Tempo Comum
    sem outra memória obrigatória (mesma regra da tela inicial). O robô acha
    o próximo sábado em que ela pode ser celebrada."""
    day = today
    for _ in range(400):
        if day.weekday() == 5 and "Santa Maria no Sábado" in str(lc.liturgical_day(day).get("saint", "")):
            t = lc.temporal(day)
            return {"date": day.isoformat(), "weekday": vd.WEEKDAYS[day.weekday()],
                    "season": t["season"], "allowed": "sim", "reason": ""}
        day += timedelta(days=1)
    raise RuntimeError("Santa Maria no Sábado: nenhum sábado encontrado em 400 dias")


def next_days(today: date) -> dict:
    """{dia: [tempo, se a Missa votiva pode, motivo]} dos dias já prontos no data.js.

    As devoções sem data valem para "hoje". Logo depois da meia-noite, ou no celular sem
    internet, a página ainda está com o arquivo de ontem: com esta lista ela fala do dia certo."""
    out = {}
    for n in range(DAYS_AHEAD + 1):
        day = today + timedelta(days=n)
        entry = lc.build_entry(day)
        out[day.isoformat()] = [entry["season"], *vd.votive_allowed(day, entry)]
    return out


def build(today: date) -> dict:
    return {"generated": today.isoformat(), "devotions": vd.compute(today),
            "saints": compute_saints(today), "saturday": compute_saturday(today), "days": next_days(today),
            "nsra": {season: vd.page_for("nsra", season) for season in ("Tempo Comum", *vd.NSRA_PAGE)}}


def main() -> int:
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    if len(sys.argv) > 1:
        today = date.fromisoformat(sys.argv[1])
    data = build(today)
    body = "window.MISSAL_DEVOCOES = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    if old != body:
        OUT.write_text(body, encoding="utf-8")
        print(f"devocoes.js atualizado ({len(data['saints'])} santos, {len(data['devotions'])} devoções).")
    else:
        print("devocoes.js já estava atualizado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
