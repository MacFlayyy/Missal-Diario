#!/usr/bin/env python3
"""Confere se todo folheto já publicado está 100% aplicado no site.

Regra do projeto: nos dias com folheto, tudo deve bater com o folheto. Vale
para domingos e para os dias de semana com folheto próprio (Natal, 1º de
janeiro, Cinzas, Tríduo Pascal, Corpus Christi…), de hoje em diante. Há erro
(e o workflow abre um aviso no GitHub) quando:
  - o folheto foi encontrado nesta execução, mas o dia ficou sem ele, ou
  - faltou reconhecer uma parte que o dia tem: Ritos Iniciais (1), Prefácio (3)
    ou Oração Eucarística (4), ou
  - a página da Missa impressa no folheto é diferente da do calendário do site.

Folheto do domingo ainda não publicado pela arquidiocese: só avisa (código 2).
Na véspera (a partir das 8h) ou no próprio dia ele já deveria ter saído: abre um
aviso no GitHub (código 3), porque ou atrasou ou a arquidiocese mudou o endereço
ou o nome dos arquivos e o robô deixou de achá-los.
Nada disso bloqueia a publicação: o dia continua no ar com as sugestões do
Missal, marcadas como "Sugestão", até o leitor ser corrigido.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from liturgical_calendar import easter  # noqa: E402
from ritos_texts import has_leaflet, leaflet_complete, leaflet_required_parts  # noqa: E402

NAMES = {1: "Ritos Iniciais", 3: "Prefácio", 4: "Oração Eucarística"}


def load(path: Path) -> dict:
    src = path.read_text(encoding="utf-8")
    return json.loads(src[src.index("{"):src.rindex("}") + 1])


def found_leaflets() -> dict[str, str]:
    """Folhetos da Missa do dia lidos nesta execução: {data: endereço}."""
    path = Path(os.environ.get("FOLHETOS_ENCONTRADOS", "/tmp/folhetos-encontrados.txt"))
    if not path.is_file():
        return {}
    rows = (line.split() for line in path.read_text(encoding="utf-8").splitlines())
    return {r[0]: r[1] for r in rows if len(r) == 2}


def problem(key: str, entry: dict | None, found: dict[str, str]) -> str | None:
    if not entry:
        return f"{key}: dia ausente dos dados do site."
    url = entry.get("folhetoDesktopUrl") or entry.get("folhetoUrl") or entry.get("folhetoMobileUrl") or found.get(key)
    if key in found and not has_leaflet(entry):
        return f"{key}: o folheto já foi publicado e lido, mas não foi aplicado (uma verificação falhou).\n  Folheto: {url}"
    if has_leaflet(entry) and not leaflet_complete(entry):
        missing = leaflet_required_parts(entry) - set(entry.get("officialVerifiedParts") or [])
        what = ", ".join(NAMES[m] for m in sorted(missing)) or "a página da Missa"
        return f"{key}: folheto não foi totalmente aplicado. Faltou: {what}.\n  Folheto: {url}"
    mass = next((t for t in entry.get("tapes", []) if t.get("n") == 2), {})
    if mass.get("folhetoPageMismatch"):
        return (f"{key}: o folheto imprime a pág. {mass['folhetoPageMismatch']} para a Missa e o site mostra a "
                f"pág. {mass.get('page')}. Conferir qual está certa.\n  Folheto: {url}")
    return None


def always_has_leaflet(day: date) -> bool:
    """Dias em que a arquidiocese sempre publica folheto (conferido de nov/2025 a jan/2027)."""
    if day.weekday() == 6 or (day.month, day.day) in {(1, 1), (10, 12), (11, 2), (12, 24), (12, 25)}:
        return True
    # Cinzas, Quinta, Sexta e Sábado Santos e Corpus Christi, contados da Páscoa.
    return (day - easter(day.year)).days in {-46, -3, -2, -1, 60}


def main() -> int:
    data, status = load(ROOT / "data.js"), load(ROOT / "status.js")
    now = datetime.now(ZoneInfo("America/Sao_Paulo"))
    today = date(now.year, now.month, now.day)
    found = found_leaflets()
    keys = sorted(k for k in set(found) | {k for k, e in data.items() if has_leaflet(e)} if k >= today.isoformat())
    errors = [p for p in (problem(k, data.get(k), found) for k in keys) if p]
    if errors:
        print("ERRO: há folheto que não entrou por completo no site.\n" + "\n".join("- " + e for e in errors))
        return 1
    if keys:
        print("Folhetos aplicados por completo: " + ", ".join(keys) + ".")
    for day in (today, today + timedelta(days=1)):
        if always_has_leaflet(day) and day.isoformat() not in keys and (day == today or now.hour >= 8):
            print(f"AVISO: o folheto de {day:%d/%m/%Y} ainda não foi encontrado no site da arquidiocese. "
                  "Ele costuma sair dias antes: ou atrasou, ou o endereço ou o nome do arquivo mudou e o robô "
                  "precisa ser ajustado. Enquanto isso, o site mostra esse dia pelo Missal, com o que é escolha "
                  'marcado como "Sugestão".')
            return 3
    sunday = (today + timedelta(days=(6 - today.weekday()) % 7)).isoformat()
    released = status.get("availableThrough", "") >= sunday or status.get("sundayPreview") == sunday
    if released and sunday not in keys:
        print(f"AVISO: domingo {sunday} liberado; o folheto ainda não foi publicado pela arquidiocese.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
