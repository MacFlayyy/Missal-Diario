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
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import liturgical_calendar as lc  # noqa: E402
import votive_devotions as vd  # noqa: E402

OUT = ROOT / "devocoes.js"
# Página da Missa de cada santo (onde começam as orações), conferida no PDF do
# Missal Romano: as já verificadas do site e as demais pelo índice do Missal.
PAGES = json.loads((ROOT / "scripts" / "santos_paginas_missal.json").read_text(encoding="utf-8"))
GRADE = {"S": "Solenidade", "F": "Festa", "M": "Memória", "O": "Memória facultativa", "C": "Comemoração"}
STRONG = ("Advento", "Natal", "Quaresma", "Páscoa", "Tríduo Pascal")


def _items():
    """Todos os santos e celebrações do Próprio dos Santos, em ordem de data."""
    for key in sorted(lc.SANCTORAL):
        if key in ("01-01", "12-25"):
            continue                     # tratados no Próprio do Tempo
        for item in lc.SANCTORAL[key]:
            yield key, dict(item, key=key)
    for mkey, label in (("mae-da-igreja", "segunda-feira depois de Pentecostes"),
                        ("imaculado-coracao", "sábado depois do Sagrado Coração")):
        yield mkey, dict(lc.MOVABLE[mkey], rank="M", key=mkey, movable=label)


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
    if grade in ("Semana Santa", "Tríduo Pascal", "Oitava da Páscoa", "Quarta-feira de Cinzas"):
        return "nao", f"cai na {grade}" if grade != "Tríduo Pascal" else "cai no Tríduo Pascal"
    if item["rank"] in ("O", "M") and grade == "Memória facultativa" and t["season"] == "Tempo Comum":
        return "sim", "memória facultativa: pode celebrar"
    if "comemoração" in str(li.get("note", "")):
        return "pastoral", "neste dia faz-se só a comemoração (coleta do santo); a Missa é a do dia"
    if item["rank"] == "O" and grade == "Memória facultativa":
        return "sim", "memória facultativa: pode celebrar"
    if grade == "Memória":
        return "nao", f"neste dia celebra-se outra memória ({li['celebration']})"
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
    out = []
    for key, item in _items():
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
        out.append({
            "k": key, "n": item["name"], "g": GRADE[item["rank"]],
            "dm": item.get("movable") or f"{key[3:]}/{key[:2]}",
            "date": day.isoformat(), "weekday": vd.WEEKDAYS[day.weekday()],
            "season": t["season"], "allowed": allowed, "reason": reason,
            "c": info["color"], "p": info["page"], "pf": pref, "oe": solemn, "b": bless,
        })
    return out


def build(today: date) -> dict:
    return {"generated": today.isoformat(), "devotions": vd.compute(today), "saints": compute_saints(today)}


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
