#!/usr/bin/env python3
"""Retrato do calendário já conferido: um dia por linha, de 2027 a 2030.

Os quatro anos foram conferidos com o texto do Missal, com um cálculo litúrgico
independente e com os folhetos reais. Toda mudança no calendário (páginas dos
santos, precedências, cores…) aparece aqui, dia por dia, no próprio commit: foi por
faltar esse retrato que, em 22/12/2026, 42 santos mudaram de página sem ninguém ver.

  python scripts/calendar_snapshot.py            compara (é o que os testes fazem)
  python scripts/calendar_snapshot.py --gravar   refaz o arquivo, depois de conferir a mudança
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from generate_daily import new_entry  # noqa: E402

FILE = ROOT / "scripts" / "calendario_conferido.txt"
FIRST, LAST = date(2027, 1, 1), date(2030, 12, 31)
HEADER = "# dia | páginas das 5 fitas | cor | grau | celebração | santo | resumo do resto (textos)"


def line(day: date) -> str:
    entry = new_entry(day)
    rest = hashlib.sha256(json.dumps(entry, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:8]
    pages = " · ".join(str(t["page"]) for t in entry["tapes"])
    return " | ".join([day.isoformat(), pages, entry["color"], entry["grade"], entry["celebration"], entry["saint"], rest])


def current() -> list[str]:
    return [HEADER] + [line(FIRST + timedelta(days=n)) for n in range((LAST - FIRST).days + 1)]


def differences() -> list[tuple[str, str]]:
    """(como estava conferido, como o calendário monta agora) de cada dia diferente."""
    saved = FILE.read_text(encoding="utf-8").splitlines() if FILE.exists() else []
    now = current()
    if len(saved) != len(now):
        return [(f"{len(saved)} linhas", f"{len(now)} linhas")]
    return [(a, b) for a, b in zip(saved, now) if a != b]


def main() -> int:
    if "--gravar" in sys.argv[1:]:
        FILE.write_text("\n".join(current()) + "\n", encoding="utf-8")
        print(f"Retrato gravado: {FILE.name}")
        return 0
    changed = differences()
    for before, after in changed[:40]:
        print(f"era   {before}\nagora {after}")
    print(f"{len(changed)} dia(s) diferente(s) do calendário conferido.")
    return 1 if changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
