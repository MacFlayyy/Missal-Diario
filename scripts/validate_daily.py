#!/usr/bin/env python3
"""
Revisão e correção automática do Missal Diário antes da troca do dia, à meia-noite.

Fluxo:
1) lê os dados atualizados;
2) confere o dia atual;
3) corrige automaticamente campos ausentes/inconsistentes com regras conservadoras;
4) reconstrói a separação rápida;
5) libera a data e permite a publicação.

A prioridade é:
- usar o que veio do folheto oficial quando identificado;
- preservar dados já válidos do Missal;
- quando faltar uma escolha discricionária, inserir uma sugestão segura e marcada como tal;
- nunca inventar uma página específica da Missa do dia quando ela não estiver previamente cadastrada.
"""

from __future__ import annotations
from pathlib import Path
from datetime import datetime
import hashlib
from zoneinfo import ZoneInfo
from ritos_texts import apply_rite_suggestions, fill_folheto_gaps, leaflet_complete
from generate_daily import ensure_dates
from liturgical_calendar import build_entry
import json
import re

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data.js"
STATUS_FILE = ROOT / "status.js"
SEED_FILE = ROOT / "calendar_seed.json"
TZ = ZoneInfo("America/Sao_Paulo")

# Páginas em que começam as Orações Eucarísticas do Missal: I (523), II (536/537),
# III (545), IV (554), V (564), Reconciliação I e II (602, 608), Diversas
# Circunstâncias I a IV (614, 620, 626, 632) e Crianças I a III (639, 645, 651).
OE_PAGES = {"523", "536", "537", "545", "554", "564", "602", "608", "614",
            "620", "626", "632", "639", "645", "651"}

VALID_COLORS = {
    "Verde", "Branca", "Vermelha", "Roxa",
    "Roxa (ou rósea)", "Preta ou roxa",
    "Roxa de manhã / Branca à tarde"
}

def load_js_object(path: Path, var_name: str):
    raw = path.read_text(encoding="utf-8")
    m = re.search(
        rf"{re.escape(var_name)}\s*=\s*(\{{.*\}})\s*;\s*$",
        raw,
        re.S
    )
    if not m:
        raise RuntimeError(f"Não foi possível ler {path.name}")
    return json.loads(m.group(1))

def save_data(data):
    DATA_FILE.write_text(
        "window.MISSAL_DATA = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8"
    )

def save_status(key, data):
    now = datetime.now(TZ)

    # Preserva os dados do folheto dominical gravados por update_folheto.py.
    existing = {}
    if STATUS_FILE.exists():
        try:
            existing = load_js_object(STATUS_FILE, "window.MISSAL_STATUS")
        except Exception:
            existing = {}

    payload = {
        "availableThrough": key,
        "timezone": "America/Sao_Paulo",
        # Validar formato/páginas e comparar um índice não equivale a
        # reabrir o Missal integral nem a garantir todas as escolhas litúrgicas.
        "validation": (
            "requires-missal-page-check"
            if any(t.get("pageUnverified") for t in data.get(key, {}).get("tapes", []))
            else "technical-checks-passed"
        ),
        "validationDetails": {
            "structureAndPageIndexChecked": True,
            "originalMissalPdfCheckedInThisRun": False,
            "dailyOfficialLeafletApplied": bool(data.get(key, {}).get("officialLeafletApplied")),
            "unverifiedMissalPages": [
                t.get("n") for t in data.get(key, {}).get("tapes", [])
                if t.get("pageUnverified")
            ],
        },
    }

    # Aos sábados, deixa o domingo seguinte preparado para liberação.
    # Também quando o sábado é preparado com antecedência (execução da noite de
    # sexta): o site só mostra o sábado — e o domingo — a partir da meia-noite.
    # O front-end também verifica o horário e availableThrough.
    # Durante a semana, o domingo também é liberado assim que o folheto
    # oficial dele foi aplicado e conferido (Ritos Iniciais, Prefácio e Oração
    # Eucarística), depois de todas as verificações desta execução.
    from datetime import date as _date, timedelta
    saturday = None
    if now.weekday() == 5:
        saturday = now.date()
    elif _date.fromisoformat(key).weekday() == 5:
        saturday = _date.fromisoformat(key)
    elif now.weekday() <= 4:
        coming = now.date() + timedelta(days=6 - now.weekday())
        item = data.get(coming.isoformat())
        if isinstance(item, dict) and leaflet_complete(item):
            saturday = coming - timedelta(days=1)
    if saturday is not None:
        sunday_key = (saturday + timedelta(days=1)).isoformat()
        sunday = data.get(sunday_key)
        tapes = sunday.get("tapes", []) if isinstance(sunday, dict) else []
        # O dia é domingo pelo calendário, mesmo quando a celebração se
        # chama "Todos os Santos", "Cristo Rei" ou "Sagrada Família".
        # Não exigir a palavra "domingo" no nome nem no grau litúrgico.
        def preview_part_is_explicit(tape):
            page = str(tape.get("page", "—")).strip()
            if is_valid_page(page):
                return True
            if page != "—":
                return False
            if tape.get("notIndicated"):
                return True
            if sunday.get("dailySourceVerified") and tape.get("pageUnverified"):
                return True
            # Um folheto oficial pode omitir partes discricionárias. Permitir
            # a prévia com essas fitas explicitamente pendentes, sem inventar
            # página, prefácio ou bênção; a interface exibirá a pendência.
            title = str(tape.get("title", "")).lower()
            pending_markers = ("a conferir no folheto", "não confirmada",
                               "não indicado claramente no folheto",
                               "não indicada no folheto", "não confirmada no folheto")
            return bool(sunday.get("folhetoUrl") or sunday.get("folhetoDesktopUrl")
                        or sunday.get("folhetoMobileUrl")) and any(
                marker in title for marker in pending_markers
            )

        if (isinstance(sunday, dict) and len(tapes) >= 5
                and all(preview_part_is_explicit(t) for t in tapes[:5])):
            payload["sundayPreview"] = sunday_key

    # O domingo liberado no sábado continua acessível durante a madrugada.
    # Uma execução da madrugada de domingo não pode retirar uma prévia já
    # autorizada no sábado.
    today_iso = now.date().isoformat()
    if (now.weekday() == 6 and now.hour < 5
            and existing.get("sundayPreview") == today_iso and today_iso in data):
        payload["sundayPreview"] = today_iso

    # Missas de dia de semana com folheto próprio (solenidades, festas, Natal):
    # liberadas assim que o folheto oficial foi aplicado e conferido, até 7
    # dias antes, e mantidas visíveis até o próprio dia (inclusive madrugada).
    from datetime import timedelta as _td
    early = []
    for offset in range(0, 8):
        k = (now.date() + _td(days=offset)).isoformat()
        item = data.get(k)
        if (isinstance(item, dict) and date_is_weekday(k) and leaflet_complete(item)
                and len(item.get("tapes", [])) >= 5):
            early.append(k)
    if early:
        payload["leafletPreviews"] = early

    # Avisa com antecedência quando o cadastro litúrgico futuro está acabando.
    # Nunca gera páginas do Missal por adivinhação.
    from datetime import date, timedelta
    if data:
        calendar_end = max(data.keys())
        payload["calendarDataThrough"] = calendar_end
        if not (ROOT / "scripts" / "generate_daily.py").exists() and date.fromisoformat(calendar_end) < now.date() + timedelta(days=30):
            payload["calendarWarning"] = (
                f"O calendário está cadastrado somente até {calendar_end}. "
                "Novas datas precisam ser preparadas e revisadas para continuar a publicação."
            )
            print("::warning title=Calendário litúrgico próximo do fim::" + payload["calendarWarning"])

    for field in (
        "sundayLeafletDate",
        "sundayLeafletDesktopUrl",
        "sundayLeafletMobileUrl",
        "sundayLeafletUrl",
    ):
        value = existing.get(field)
        if value:
            payload[field] = value

    # A primeira atualização de uma data e TODA correção posterior devem
    # ser percebidas também por um PWA que permaneceu aberto o dia inteiro.
    # Use o conteúdo, não apenas a data da publicação, como identificador.
    content_signature = json.dumps({
        "availableThrough": key,
        "data": data,
        "sundayPreview": payload.get("sundayPreview"),
        "leafletPreviews": payload.get("leafletPreviews"),
        "leaflets": {
            field: payload.get(field)
            for field in (
                "sundayLeafletDate", "sundayLeafletDesktopUrl",
                "sundayLeafletMobileUrl", "sundayLeafletUrl"
            )
        },
    }, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    version = hashlib.sha256(content_signature.encode("utf-8")).hexdigest()[:20]
    payload["contentVersion"] = version
    unchanged = (
        existing.get("availableThrough") == key
        and existing.get("contentVersion") == version
        and existing.get("lastSuccessfulUpdateAt")
    )
    payload["lastSuccessfulUpdateAt"] = (
        existing["lastSuccessfulUpdateAt"]
        if unchanged else now.isoformat(timespec="microseconds")
    )

    STATUS_FILE.write_text(
        "window.MISSAL_STATUS = " +
        json.dumps(payload, ensure_ascii=False, indent=2) +
        ";\n",
        encoding="utf-8"
    )

def date_is_weekday(key):
    from datetime import date as _d
    return _d.fromisoformat(key).weekday() != 6

def is_valid_page(page):
    p = str(page or "").strip()
    return bool(re.fullmatch(r"\d{2,4}(?:\s*(?:[-–/]|\bou\b)\s*\d{2,4})*", p, re.I))

def ensure_detail(tape, label, value):
    details = tape.setdefault("details", [])
    for row in details:
        if isinstance(row, list) and len(row) >= 2 and row[0] == label:
            if not str(row[1]).strip() or str(row[1]).strip() == "—":
                row[1] = value
            return
    details.append([label, value])

def infer_preface(entry):
    season = str(entry.get("season",""))
    celebration = str(entry.get("celebration","")).lower()
    grade = str(entry.get("grade","")).lower()
    subtitle = str(entry.get("subtitle","")).lower()

    if "advento" in season.lower():
        if any(x in celebration for x in ["4º domingo", "17 de dezembro", "18 de dezembro",
                                           "19 de dezembro", "20 de dezembro", "21 de dezembro",
                                           "22 de dezembro", "23 de dezembro", "24 de dezembro"]):
            return "453", "Prefácio do Advento II", "A dupla espera de Cristo"
        return "451", "Prefácio do Advento I", "As duas vindas de Cristo"

    if "natal" in season.lower():
        return "455", "Prefácio do Natal do Senhor I", "Cristo luz"

    if "domingo" in grade or "domingo" in celebration or "ano a" in subtitle or "ano b" in subtitle:
        return "477", "Prefácio dos Domingos do Tempo Comum IV", "A história da salvação"

    if "mártir" in celebration or "martir" in celebration:
        return "502", "Prefácio dos Santos Mártires I", "O testemunho do martírio"

    if "doutor" in celebration:
        return "506", "Prefácio dos Santos Doutores da Igreja I", "Os Doutores da Igreja, reflexo da sabedoria"

    if "religios" in celebration or "virgem" in celebration:
        return "508", "Prefácio das Santas Virgens e Religiosos", "O sinal da vida consagrada a Deus"

    if "apóstol" in celebration or "apostol" in celebration or "evangelista" in celebration:
        return "498", "Prefácio dos Apóstolos I", "Os Apóstolos, pastores do povo de Deus"

    if "bispo" in celebration or "papa" in celebration or "presbítero" in celebration or "presbitero" in celebration:
        return "504", "Prefácio dos Santos Pastores I", "A presença dos Santos Pastores na Igreja"

    return "509", "Prefácio Comum I", "A restauração universal em Cristo"

def infer_blessing(entry):
    season = str(entry.get("season","")).lower()
    grade = str(entry.get("grade","")).lower()

    if "advento" in season:
        return "578", "Bênção Solene — Advento"
    if "natal" in season:
        return "579", "Bênção Solene — Natal"
    if any(x in grade for x in ["memória", "festa", "solenidade"]):
        return "587", "Bênção Solene — Na festa de um Santo"
    return "585", "Bênção Solene — Tempo Comum VI"

def repair_entry(entry):
    fixes = []

    # Fita com página sugerida não pode ficar marcada como "sem página indicada".
    for tape in entry.get("tapes", []):
        if tape.get("notIndicated") and re.search(r"\d", str(tape.get("page", ""))):
            tape.pop("notIndicated", None)
            fixes.append(f"Fita {tape.get('n')}: página {tape.get('page')} passa a aparecer (era 'sem página').")

    # Cabeçalho: só corrige campos em branco usando dados coerentes e genéricos.
    if not str(entry.get("celebration","")).strip():
        raise RuntimeError("Celebração litúrgica não cadastrada.")
    if not str(entry.get("grade","")).strip():
        raise RuntimeError("Grau litúrgico não cadastrado.")
    if not str(entry.get("season","")).strip():
        raise RuntimeError("Tempo litúrgico não cadastrado.")
    if entry.get("color") not in VALID_COLORS:
        raise RuntimeError("Cor litúrgica não reconhecida; confirmar celebração.")
    if not str(entry.get("liturgicalNote","")).strip():
        entry["liturgicalNote"] = "Separação revisada automaticamente antes da publicação."
        fixes.append("Observação litúrgica preenchida.")

    tapes = entry.setdefault("tapes", [])
    by_n = {t.get("n"): t for t in tapes if isinstance(t, dict)}

    # Não inventa fitas ausentes: qualquer lacuna bloqueia a publicação.
    if len(tapes) != 5 or set(by_n) != {1, 2, 3, 4, 5}:
        raise RuntimeError("Cinco fitas numeradas de 1 a 5 devem estar cadastradas e revisadas.")
    tapes.sort(key=lambda x: x.get("n", 99))

    # Fita 1 — nomenclatura usada no site:
    # "Saudação A" e "Ato Penitencial — Segunda fórmula, 2ª opção".
    f1 = by_n[1]
    no_rites = bool(f1.get("notIndicated") and f1.get("page") == "—")   # Sexta-feira Santa, Vigília Pascal
    if not no_rites and not is_valid_page(f1.get("page")):
        raise RuntimeError("Página dos Ritos Iniciais ausente ou inválida.")
    if not str(f1.get("title","")).strip():
        raise RuntimeError("Título dos Ritos Iniciais ausente.")

    details = f1.get("details", [])
    saud_row = next(
        (r for r in details
         if isinstance(r, list) and len(r) >= 2 and str(r[0]).startswith("Saudação ")),
        None
    )
    ato_row = next(
        (r for r in details
         if isinstance(r, list) and len(r) >= 2 and str(r[0]).startswith("Ato Penitencial —")),
        None
    )

    if no_rites:
        pass
    elif saud_row is None or not re.search(r"Saudação\s+[A-H]", str(saud_row[0]), re.I):
        raise RuntimeError("Saudação não identificada: conferir a fórmula indicada no folheto.")

    if not no_rites and (ato_row is None or not re.search(
        r"(Primeira|Segunda|Terceira)\s+fórmula(?:,\s*\dª\s+opção)?",
        str(ato_row[0]),
        re.I
    )):
        # Sem fórmula só quando o próprio Missal troca o Ato Penitencial por outro
        # rito (cinzas, p. 163; aspersão da água, p. 1224; ramos, p. 223).
        accepted = ("Invocações alternativas para os diversos tempos", "omitido neste dia",
                    "aspersão da água", "bênção dos ramos")
        if not (ato_row and any(x in str(ato_row[0]) for x in accepted)):
            raise RuntimeError("Ato Penitencial não identificado: conferir fórmula ou invocações.")

    # Preserva outros detalhes e fórmulas oficiais existentes.
    # As referências abreviadas são corrigidas no cadastro, nunca inventadas aqui.
    f1["details"] = details

    # Fita 2 — página da Missa do dia deve existir no cadastro.
    # Não inventamos página. Se já houver uma página válida, preservamos.
    f2 = by_n[2]
    if not str(f2.get("title","")).strip():
        f2["title"] = entry.get("celebration","Missa do dia")
        fixes.append("Título da Fita 2 corrigido.")
    if not is_valid_page(f2.get("page")):
        if not (entry.get("dailySourceVerified") and f2.get("pageUnverified") and f2.get("page") == "—"):
            raise RuntimeError("Página da Missa do dia inválida: conferir a página correta antes de publicar.")

    # Fita 3
    f3 = by_n[3]
    if not (is_valid_page(f3.get("page")) or (f3.get("notIndicated") and f3.get("page") == "—")) or "prefácio" not in str(f3.get("title","")).lower():
        raise RuntimeError("Prefácio ausente/inválido: conferir o Missal ou folheto antes de publicar.")

    # Fita 4
    f4 = by_n[4]
    if not (str(f4.get("page","")) in OE_PAGES or (f4.get("notIndicated") and f4.get("page") == "—")) or "oração eucarística" not in str(f4.get("title","")).lower():
        raise RuntimeError("Oração Eucarística ausente/inválida: conferir o folheto.")
    if not entry.get("officialLeafletApplied") and not f4.get("notIndicated"):
        ensure_detail(f4, "Aclamação", "Mistério da fé! • sugestão")

    # Fita 5 — Bênção
    f5 = by_n[5]
    if not (is_valid_page(f5.get("page")) or (f5.get("notIndicated") and f5.get("page") == "—")) or "bênção" not in str(f5.get("title","")).lower():
        raise RuntimeError("Bênção ausente/inválida: conferir antes de publicar.")

    # Reconstrói separação rápida SEMPRE, evitando inconsistência.
    from ritos_texts import quick_from_tapes
    entry["quick"] = quick_from_tapes(tapes)

    if fixes:
        note = "Conferência automática registrada. " + " ".join(fixes)
        entry["note"] = note
        entry["autoReview"] = {
            "reviewed": True,
            "corrections": fixes,
        }
    else:
        entry["autoReview"] = {
            "reviewed": True,
            "corrections": [],
        }

    return fixes

def main():
    from datetime import timedelta
    now = datetime.now(TZ)
    today_key = now.strftime("%Y-%m-%d")
    # Prepara HOJE e AMANHÃ. O GitHub costuma atrasar (às vezes horas) as execuções
    # agendadas da madrugada; liberando o dia seguinte já na véspera, o site não
    # depende desse horário: o próprio site só mostra cada dia a partir da meia-noite.
    keys = [today_key, (now.date() + timedelta(days=1)).isoformat()]
    data = load_js_object(DATA_FILE, "window.MISSAL_DATA")

    all_fixes = []
    for key in keys:
        print(f"Revisando o Missal de {key} antes da publicação...")

        # Dias fora do cadastro de 2026 são calculados pelo calendário
        # litúrgico perpétuo, com as páginas do índice do Missal.
        if key not in data:
            ensure_dates(data, datetime.fromisoformat(key).date())

        # Fallback somente para registros históricos previamente revisados.
        if key not in data:
            if not SEED_FILE.exists():
                raise RuntimeError(
                    f"Data {key} ausente e calendar_seed.json não existe. "
                    "A publicação foi interrompida para não fingir sucesso."
                )
            seed = json.loads(SEED_FILE.read_text(encoding="utf-8"))
            if key not in seed:
                raise RuntimeError(
                    f"Data {key} ausente em data.js e no calendário-base. "
                    "A publicação foi interrompida para revisão."
                )
            data[key] = seed[key]
            print(f"Data {key} recuperada automaticamente do calendário-base.")

        apply_rite_suggestions(data[key])
        fill_folheto_gaps(data[key])
        # Linha abaixo do título: sempre o mesmo padrão do calendário perpétuo
        # (domingo: Ano A/B/C; semana do Tempo Comum: Ano I/II; demais: só o tempo).
        motor = build_entry(datetime.fromisoformat(key).date())
        padrao = motor["subtitle"]
        if data[key].get("subtitle") != padrao:
            all_fixes.append(f"{key}: linha do título passa a ser '{padrao}'.")
            data[key]["subtitle"] = padrao
        # Prefácio sugerido pelo site (não pelo folheto): mantém as mesmas
        # informações do calendário (ex.: "Outra opção" Advento IA / IIA).
        t3 = next((t for t in data[key].get("tapes", []) if t.get("n") == 3), None)
        m3 = next((t for t in motor["tapes"] if t.get("n") == 3), None)
        if t3 and m3 and not t3.get("verifiedByFolheto") and not data[key].get("officialLeafletApplied") \
                and str(t3.get("page")) == str(m3.get("page")) and t3.get("details") != m3.get("details"):
            t3["details"] = [list(r) for r in m3["details"]]
            all_fixes.append(f"{key}: informações do prefácio atualizadas.")
        all_fixes += [f"{key}: {item}" for item in repair_entry(data[key])]

    save_data(data)
    save_status(keys[-1], data)

    if all_fixes:
        print("Correções automáticas realizadas:")
        for item in all_fixes:
            print(f"- {item}")
    else:
        print("Nenhuma correção necessária.")

    today_key = " e ".join(keys)
    print(f"Data {today_key} revisada e liberada para publicação.")

if __name__ == "__main__":
    main()
