#!/usr/bin/env python3
"""Avisa com antecedência quando o registro do domínio estiver perto de vencer.

O endereço missaldiario.com.br é pago por prazo no Registro.br e só o dono pode
renovar: se vencer, o site sai do ar mesmo com todos os robôs funcionando. É a
única parte do site que nenhum robô resolve sozinho, então ele avisa.

Consulta pública do Registro.br (RDAP), sem senha; dos dados devolvidos usa só a
data de validade. Sai com 1 quando faltam 45 dias ou menos; com 0 quando está em
dia ou quando o Registro.br não respondeu (nunca atrapalha a publicação).
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from check_publication import BASE

DOMAIN = str(urlsplit(BASE).hostname).removeprefix("www.")
WARN_DAYS = 45


def expiration(answer: dict) -> date | None:
    """Data de validade na resposta do Registro.br."""
    for event in answer.get("events") or []:
        if event.get("eventAction") == "expiration":
            return date.fromisoformat(str(event.get("eventDate", ""))[:10])
    return None


def message(expires: date, today: date) -> tuple[int, str]:
    days = (expires - today).days
    when = f"{expires:%d/%m/%Y}"
    if days < 0:
        return 1, f"O domínio {DOMAIN} venceu em {when}. Renove no registro.br para o site voltar ao ar."
    if days <= WARN_DAYS:
        return 1, f"O domínio {DOMAIN} vence em {days} dia(s) ({when}). Renove no registro.br para o site não sair do ar."
    return 0, f"Domínio {DOMAIN} em dia até {when} (faltam {days} dias)."


def main() -> int:
    request = Request(f"https://rdap.registro.br/domain/{DOMAIN}",
                      headers={"Accept": "application/rdap+json", "User-Agent": "MissalDiarioHealth/2.0"})
    for attempt in range(1, 4):
        try:
            with urlopen(request, timeout=20) as response:
                expires = expiration(json.loads(response.read().decode("utf-8", errors="replace")))
            if expires is None:
                print("INFO: o Registro.br respondeu sem a data de validade do domínio.")
                return 0
            code, text = message(expires, datetime.now(ZoneInfo("America/Sao_Paulo")).date())
            print(text)
            return code
        except Exception as exc:  # noqa: BLE001 — a consulta é só um aviso extra
            print(f"INFO: consulta {attempt} ao Registro.br falhou ({type(exc).__name__}).")
            time.sleep(5 * (attempt < 3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
