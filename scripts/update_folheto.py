#!/usr/bin/env python3
"""
Atualizador automático do Missal Diário.

A validação da separação rápida deve seguir as páginas efetivamente exibidas nas fitas.

- Procura PDFs do "O Povo de Deus" nos diretórios públicos de uploads da
  Arquidiocese de Brasília.
- Extrai o texto do folheto.
- Identifica as escolhas confirmadas no folheto e preserva-as como oficiais.
- Mantém pendentes as partes que o folheto não identifica com segurança.
- Não substitui escolhas oficiais nem inventa páginas, prefácios, aclamações
  ou bênçãos para preencher lacunas do folheto.
- Não usa API paga nem chave secreta.
"""

from __future__ import annotations
from pathlib import Path
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from io import BytesIO
from urllib.parse import urljoin
import json, os, re, unicodedata
import subprocess, tempfile, shutil

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
from ritos_texts import apply_rite_suggestions, fill_folheto_gaps, suggested_blessing, quick_from_tapes

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data.js"
STATUS_FILE = ROOT / "status.js"
FORMULARY_INDEX_FILE = ROOT / "missal-date-formulary-map.json"
BASE = "https://arqbrasilia.com.br"
UA = {"User-Agent": "Mozilla/5.0 (MissalDiario/1.0; parish liturgy helper)"}

MONTHS = {
    "janeiro":1, "fevereiro":2, "marco":3, "março":3, "abril":4,
    "maio":5, "junho":6, "julho":7, "agosto":8, "setembro":9,
    "outubro":10, "novembro":11, "dezembro":12,
}

def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.lower().replace("–","-").replace("—","-")
    s = re.sub(r"\s+", " ", s)
    return s.strip()

SAUDACOES = [
    ("A", "a graca de nosso senhor jesus cristo, o amor do pai e a comunhao do espirito santo"),
    ("B", "a graca e a paz de deus, nosso pai, e de jesus cristo, nosso senhor"),
    ("C", "o senhor, que encaminha os nossos coracoes para o amor de deus e a constancia de cristo"),
    ("D", "o deus da esperanca, que nos cumula de toda alegria e paz em nossa fe"),
    ("E", "a vos, irmaos, paz e fe da parte de deus, o pai, e do senhor jesus cristo"),
    ("F", "irmaos eleitos segundo a presciencia de deus pai"),
    ("G", "a graca e a paz daquele que e, que era e que vem"),
    ("H", "o senhor esteja convosco"),
]

ATO_INTROS = [
    ("Primeira fórmula — 1ª opção", "irmaos e irmas, reconhecamos os nossos pecados, para celebrarmos dignamente os santos misterios"),
    ("Primeira fórmula — 2ª opção", "o senhor jesus, que nos convida a mesa da palavra e da eucaristia"),
    ("Primeira fórmula — 3ª opção", "no dia em que celebramos a vitoria de cristo sobre o pecado e a morte"),
    ("Segunda fórmula — 1ª opção", "irmaos e irmas, reconhecamos os nossos pecados, para celebrarmos dignamente os santos misterios"),
    ("Segunda fórmula — 2ª opção", "no inicio desta celebracao eucaristica, pecamos a conversao do coracao"),
    ("Segunda fórmula — 3ª opção", "de coracao contrito e humilde, aproximemo-nos do deus justo e santo"),
    ("Terceira fórmula — 1ª opção", "irmaos e irmas, reconhecamos os nossos pecados, para celebrarmos dignamente os santos misterios"),
    ("Terceira fórmula — 2ª opção", "em jesus cristo, o justo, que intercede por nos e nos reconcilia com o pai"),
    ("Terceira fórmula — 3ª opção", "o senhor disse: quem dentre vos estiver sem pecado"),
]

PREFACIOS = [
    ("Prefácio dos Domingos do Tempo Comum I", "474", "o misterio pascal e o povo de deus"),
    ("Prefácio dos Domingos do Tempo Comum II", "475", "o misterio da salvacao"),
    ("Prefácio dos Domingos do Tempo Comum III", "476", "a salvacao dos homens, pelo homem"),
    ("Prefácio dos Domingos do Tempo Comum IV", "477", "a historia da salvacao"),
    ("Prefácio dos Domingos do Tempo Comum V", "478", "a criacao"),
    ("Prefácio do Advento I", "451", "as duas vindas de cristo"),
    ("Prefácio do Advento II", "453", "a dupla espera de cristo"),
    ("Prefácio dos Santos Mártires I", "502", "o testemunho do martirio"),
    ("Prefácio dos Santos Mártires II", "503", "as maravilhas de deus na vitoria dos martires"),
    ("Prefácio dos Santos Doutores da Igreja I", "506", "os doutores da igreja, reflexo da sabedoria"),
    ("Prefácio das Santas Virgens e Religiosos", "508", "o sinal da vida consagrada a deus"),
]

def load_data():
    raw = DATA_FILE.read_text(encoding="utf-8")
    m = re.search(r"window\.MISSAL_DATA\s*=\s*(\{.*\})\s*;\s*$", raw, re.S)
    if not m:
        raise RuntimeError("data.js inválido")
    return json.loads(m.group(1))

def save_data(data):
    DATA_FILE.write_text(
        "window.MISSAL_DATA = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8"
    )

def load_status():
    if not STATUS_FILE.exists():
        return {}
    raw = STATUS_FILE.read_text(encoding="utf-8")
    m = re.search(r"window\.MISSAL_STATUS\s*=\s*(\{.*\})\s*;\s*$", raw, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except Exception:
        return {}

def save_leaflet_status(key, urls):
    """Salva o folheto semanal escolhido sem apagar o status diário."""
    status = load_status()
    status["sundayLeafletDate"] = key

    desktop = str(urls.get("desktop") or urls.get("generic") or urls.get("mobile") or "")
    mobile = str(urls.get("mobile") or urls.get("generic") or urls.get("desktop") or "")

    if desktop:
        status["sundayLeafletDesktopUrl"] = desktop
    if mobile:
        status["sundayLeafletMobileUrl"] = mobile

    preferred = mobile or desktop
    if preferred:
        status["sundayLeafletUrl"] = preferred

    STATUS_FILE.write_text(
        "window.MISSAL_STATUS = " + json.dumps(status, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8"
    )

def leaflet_variant(url):
    name = norm(url.rsplit("/", 1)[-1])
    if any(x in name for x in ["versao-celular", "versao celular", "celular", "mobile"]):
        return "mobile"
    if any(x in name for x in ["prova-final", "prova final", "final"]):
        return "desktop"
    return "generic"

def target_sunday(today=None):
    today = today or datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    return today + timedelta(days=(6 - today.weekday()) % 7)

def choose_week_leaflet(discovered):
    """
    Regra semanal:
    - usa o folheto do domingo que encerra a semana, se já estiver publicado;
    - enquanto ele não existir, mantém o domingo anterior mais recente;
    - após o domingo passar, esse mesmo folheto vira o fallback até o próximo sair.
    """
    target = target_sunday()
    eligible = []
    for key in discovered:
        try:
            dt = date.fromisoformat(key)
        except Exception:
            continue
        if dt <= target:
            eligible.append(dt)

    if not eligible:
        return None, None

    chosen = target if target in eligible else max(eligible)
    key = chosen.isoformat()
    return key, discovered.get(key)

def candidate_months():
    # Busca o mês atual, o anterior e os próximos dois meses; isso cobre folhetos
    # publicados com antecedência e arquivos colocados no mês anterior.
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    months = set()
    for offset in range(-1, 3):
        y, m = today.year, today.month + offset
        while m < 1: y, m = y-1, m+12
        while m > 12: y, m = y+1, m-12
        months.add((y,m))
    # Também cobre o período inicial cadastrado de 2026 (enquanto ainda for o ano corrente).
    if today.year == 2026:
        for m in range(9, 13):
            months.add((2026,m))
    return sorted(months)

def list_pdfs(year, month):
    url = f"{BASE}/wp-content/uploads/{year}/{month:02d}/"
    r = requests.get(url, headers=UA, timeout=25)
    if r.status_code != 200:
        return []
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"])
        name = href.rsplit("/",1)[-1]
        n = norm(name)
        if href.lower().endswith(".pdf") and (
            "povo" in n and "deus" in n or
            re.search(r"(^|[-_])opd([-_]|$)", n)
        ):
            out.append(href)
    return sorted(set(out))


def discover_recent_media():
    """Consulta também os anexos WordPress, pois /uploads/ pode estar fechado."""
    results = []
    for page in range(1, 4):
        try:
            response = requests.get(
                BASE + "/wp-json/wp/v2/media",
                params={"search": "Povo", "per_page": 100, "page": page},
                headers=UA, timeout=20
            )
            if not response.ok:
                break
            records = response.json()
            if not isinstance(records, list) or not records:
                break
            for record in records:
                url = str(record.get("source_url") or "")
                if (url.lower().endswith(".pdf") and re.search(r"/20\d{2}/\d{2}/", url)
                        and any(term in norm(url) for term in ("povo", "opd"))):
                    results.append(url)
            if len(records) < 100:
                break
        except Exception as exc:
            print(f"[aviso] Catálogo de PDFs indisponível: {exc}")
            break
    return sorted(set(results))


def ocr_scanned_folheto(pdf_bytes, max_pages=15):
    """Último recurso para PDFs digitalizados, com OCR português e páginas limitadas."""
    if not shutil.which("pdftoppm") or not shutil.which("tesseract"):
        print("[aviso] OCR não instalado; PDF ficará vinculado sem transcrição automática.")
        return ""
    with tempfile.TemporaryDirectory(prefix="missal_ocr_") as folder:
        folder = Path(folder)
        source = folder / "folheto.pdf"
        source.write_bytes(pdf_bytes)
        prefix = folder / "pagina"
        rendered = subprocess.run(
            ["pdftoppm", "-f", "1", "-l", str(max_pages),
             "-scale-to", "2000", "-gray", "-png", str(source), str(prefix)],
            capture_output=True, text=True, timeout=90
        )
        if rendered.returncode != 0:
            print("[aviso] Renderização do PDF para OCR não foi concluída.")
            return ""
        texts = []
        for page_file in sorted(folder.glob("pagina-*.png"))[:max_pages]:
            scan = subprocess.run(
                ["tesseract", str(page_file), "stdout", "-l", "por", "--psm", "3"],
                capture_output=True, text=True, timeout=90
            )
            if scan.returncode == 0:
                texts.append(scan.stdout)
        result = "\n".join(texts)
        print(f"[ocr-folheto] páginas={len(texts)} caracteres={len(result)}")
        return result


def leaflet_date_from_filename(url):
    """Identifica apenas datas completas, sem adivinhar o ano pelo texto da missa."""
    from urllib.parse import unquote
    name = unquote(url.split("/", 1)[-1].rsplit("/", 1)[-1])
    filename = name.lower()
    if not filename.endswith(".pdf"):
        return None
    year_match = re.search(r"/(20\d{2})/(\d{2})/", url)
    year = int(year_match.group(1)) if year_match else datetime.now(ZoneInfo("America/Sao_Paulo")).year
    upload_month = int(year_match.group(2)) if year_match else None
    for match in re.finditer(r"(?<!\d)([0-3]?\d)[_-]([01]?\d)(?!\d)", filename):
        day, month = (int(x) for x in match.groups())
        # Folheto de janeiro/fevereiro enviado em novembro/dezembro pertence ao ano seguinte
        # (e o contrário: folheto de dezembro enviado em janeiro é do ano anterior).
        file_year = year
        if upload_month:
            if upload_month >= 11 and month <= 2:
                file_year = year + 1
            elif upload_month <= 2 and month >= 11:
                file_year = year - 1
        try:
            result = date(file_year, month, day)
        except ValueError:
            continue
        # Só datas plausíveis: do início do projeto até dois meses à frente de hoje.
        from datetime import timedelta as _td  # import local: o teste executa esta função isolada
        limit = datetime.now(ZoneInfo("America/Sao_Paulo")).date() + _td(days=62)
        if date(2026, 9, 30) <= result <= limit:
            return result.isoformat()
    return None


def pdf_text(url, allow_ocr=False):
    r = requests.get(url, headers=UA, timeout=40)
    r.raise_for_status()
    reader = PdfReader(BytesIO(r.content))
    # Layout alternativo para PDFs com colunas ou quebra de linha atípica.
    pages = list(reader.pages)
    plain = "\n".join((p.extract_text() or "") for p in pages)
    try:
        layout = "\n".join((p.extract_text(extraction_mode="layout") or "") for p in pages)
    except Exception:
        layout = ""
    def score(candidate):
        raw = norm(candidate)
        return (
            int("saudacao inicial" in raw) * 4 +
            int("ato penitencial" in raw) * 4 +
            int("hino do gloria" in raw) * 2 +
            min(candidate.count("P.:"), 8)
        )
    text = max((plain, layout), key=lambda x: (score(x), len(x)))
    if allow_ocr and score(text) < 5:
        recognized = ocr_scanned_folheto(r.content)
        # PDFs digitalizados podem ter OCR útil mesmo quando os títulos têm
        # pequenos erros e, por isso, não pontuam nos marcadores exatos.
        if score(recognized) > score(text) or len(recognized) > max(500, len(text) * 1.15):
            text = recognized
    if allow_ocr and "Povo-Deus-61" in url and any(day in url for day in ("04_10", "11_10", "12_10", "25_10")):
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        words = ("saudacao inicial", "ato penitencial", "prefacio", "eucaristica",
                 "bencao", "misterio da fe", "gloria", "oracao sobre")
        markers = [i for i, line in enumerate(lines)
                   if any(word in norm(line) for word in words)]
        indexes = set()
        for marker in markers[:20]:
            indexes.update(range(max(0, marker-1), min(len(lines), marker+7)))
        # Para o folheto do domingo em correção, registrar também o começo do
        # OCR, pois erros de reconhecimento podem impedir a detecção do título.
        if "25_10" in url:
            indexes.update(range(min(len(lines), 110)))
        print("[auditoria-folheto] nome:", url.rsplit("/", 1)[-1], "linhas:", len(lines))
        for i in sorted(indexes)[:150]:
            print(f"[auditoria-linha] {i:03d} {lines[i][:110]}")
    print(
        f"[pdf-extracao] paginas={len(pages)} bytes={len(r.content)} "
        f"texto={len(plain)} layout={len(layout)} "
        f"pontuacao={score(text)} saudacao={'saudacao inicial' in norm(text)} "
        f"ato={'ato penitencial' in norm(text)}"
    )
    return text

def parse_date(text):
    t = norm(text[:5000])
    # Aceita também o ordinal do dia 1: "1º", "1.º", "1o" (ex.: 1º de janeiro).
    m = re.search(r"brasilia,?\s*(\d{1,2})\s*(?:\.?\s*[ºo°])?\s+de\s+([a-z]+)\s+de\s+(20\d{2})", t)
    if not m:
        return None
    day, month_name, year = m.groups()
    month = MONTHS.get(month_name)
    if not month:
        return None
    return f"{int(year):04d}-{month:02d}-{int(day):02d}"

def section(text, heading, next_headings):
    nt = norm(text)
    h = norm(heading)
    pos = nt.find(h)
    if pos < 0:
        return ""
    ends = []
    for nh in next_headings:
        p = nt.find(norm(nh), pos + len(h))
        if p >= 0:
            ends.append(p)
    end = min(ends) if ends else min(len(nt), pos + 3500)
    return nt[pos:end]

def classify_saudacao(text):
    sec = section(text, "SAUDAÇÃO INICIAL", ["ATO PENITENCIAL", "COLETA", "HINO DO GLÓRIA"])
    for label, sig in SAUDACOES:
        if sig in sec:
            return label
    return None

def classify_ato(text):
    sec = section(text, "ATO PENITENCIAL", ["HINO DO GLÓRIA", "COLETA"])
    # Distinguish formula by body first.
    if "confesso a deus todo-poderoso" in sec:
        formula = "Primeira fórmula"
    elif "tende compaixao de nos, senhor" in sec and "manifestai, senhor, a vossa misericordia" in sec:
        formula = "Segunda fórmula"
    elif ("senhor, que" in sec and "cristo, que" in sec) or "kyrie" in sec:
        formula = "Terceira fórmula"
    else:
        formula = None

    # Identify the introduction option. Same generic invitation appears in all three formulas.
    intro_option = None
    specific = [
        ("1ª opção", "irmaos e irmas, reconhecamos os nossos pecados"),
        ("2ª opção", "o senhor jesus, que nos convida a mesa da palavra e da eucaristia"),
        ("3ª opção", "no dia em que celebramos a vitoria de cristo sobre o pecado e a morte"),
    ] if formula == "Primeira fórmula" else [
        ("1ª opção", "irmaos e irmas, reconhecamos os nossos pecados"),
        ("2ª opção", "no inicio desta celebracao eucaristica, pecamos a conversao do coracao"),
        ("3ª opção", "de coracao contrito e humilde, aproximemo-nos do deus justo e santo"),
    ] if formula == "Segunda fórmula" else [
        ("1ª opção", "irmaos e irmas, reconhecamos os nossos pecados"),
        ("2ª opção", "em jesus cristo, o justo, que intercede por nos e nos reconcilia com o pai"),
        ("3ª opção", "o senhor disse: quem dentre vos estiver sem pecado"),
    ] if formula == "Terceira fórmula" else []

    for opt, sig in specific:
        if sig in sec:
            intro_option = opt
            # Prefer specific option over generic shared 1st option.
            if opt != "1ª opção":
                break

    if formula and intro_option:
        return f"{formula}, {intro_option}"
    return formula

def detect_prefacio(text):
    n = norm(text)
    for title, page, sig in PREFACIOS:
        if norm(title) in n or sig in n:
            return title, page
    return None

def detect_eucharistic(text):
    n = norm(text)
    for roman, page in [("v","564"),("iv","554"),("iii","545"),("ii","536"),("i","523")]:
        patterns = [
            f"oracao eucaristica {roman}",
            f"oração eucarística {roman}",
        ]
        if any(norm(p) in n for p in patterns):
            return f"Oração Eucarística {roman.upper()}", page
    return None

def detect_acclamation(text):
    # junta palavras quebradas no fim da linha ("salvação do mun-\ndo")
    n = norm(re.sub(r"-\s*\n\s*", "", text))
    choices = [
        ("Mistério da fé para a salvação do mundo!", "misterio da fe para a salvacao do mundo"),
        ("Mistério da fé e do amor!", "misterio da fe e do amor"),
        ("Tudo isto é mistério da fé!", "tudo isto e misterio da fe"),
        ("Mistério da fé!", "misterio da fe"),
    ]
    # compara também sem espaços: o OCR às vezes separa ou junta palavras ("mun do", "dafé")
    flat_n = n.replace(" ", "")
    for label, sig in choices:
        if sig in n or sig.replace(" ", "") in flat_n:
            return label
    return None

def response_for_acclamation(label):
    n = norm(label or "")
    if "misterio da fe para a salvacao do mundo" in n:
        return "“Salvador do mundo, salvai-nos, vós que nos libertastes pela cruz e ressurreição.”"
    if "misterio da fe e do amor" in n:
        return "“Todas as vezes que comemos deste pão e bebemos deste cálice, anunciamos, Senhor, a vossa morte, enquanto esperamos a vossa vinda!”"
    if "misterio da fe" in n:
        return "“Anunciamos, Senhor, a vossa morte e proclamamos a vossa ressurreição. Vinde, Senhor Jesus!”"
    return None

def detect_missal_page(text):
    n = norm(text[:6000])
    m = re.search(r"(?:missal romano|mr\.?)\s*,?\s*p(?:ag)?\.?\s*(\d{2,4})(?:\s*[-–]\s*(\d{2,4}))?", n)
    if not m:
        return None
    return m.group(1) if not m.group(2) else f"{m.group(1)}-{m.group(2)}"


def extract_rites_from_leaflet(text):
    """Extrai as falas P./T. mesmo quando o OCR aproxima títulos e colunas."""
    lines = [re.sub(r"\s+", " ", s).strip() for s in text.splitlines()]
    lines = [s for s in lines if s]
    normalized = [norm(s) for s in lines]

    def locate(phrases, start=0, limit=1000):
        for i in range(start, min(len(lines), start+limit)):
            if any(phrase in normalized[i] for phrase in phrases):
                return i
        return -1

    greeting = locate(("saudacao inicial",), 0)
    penitential = locate(("ato penitencial",), greeting+1, 170) if greeting >= 0 else -1
    end = locate(("hino do gloria", "coleta", "hino de louvor",
                  "liturgia da palavra", "canto do gloria"),
                 penitential+1, 210) if penitential >= 0 else -1

    if greeting < 0 or penitential < 0 or end < 0:
        hints = [
            (i, normalized[i][:38]) for i in range(len(lines))
            if any(k in normalized[i] for k in
                   ("saudacao", "penitencial", "gloria", "coleta"))
        ][:8]
        print(f"[ritos-ocr] Títulos não delimitados: início={greeting} ato={penitential} fim={end}, pistas={hints}")
        return {}

    def make_section(block):
        paragraphs = []
        for line in block:
            # OCR lê tanto "P.:" quanto "P:" e pode adicionar espaços.
            found = re.match(r"^([PT])\s*[.:;]\s*:?\s*(\S.*)$", line, re.I)
            if found:
                paragraphs.append(found.group(1).upper() + ".: " + found.group(2))
            elif line.startswith("(") and line.endswith(")"):
                paragraphs.append(line)
            elif paragraphs:
                paragraphs[-1] += " " + line
        result = "\n".join(paragraphs).strip()
        if not 55 <= len(result) <= 3000:
            return ""
        if "P.:" not in result or "T.:" not in result:
            return ""
        return result

    result = {}
    first = make_section(lines[greeting+1:penitential])
    second = make_section(lines[penitential+1:end])
    if first:
        result["saudacao"] = first
    if second:
        result["ato"] = second
    if not first or not second:
        sample = [(i, repr(lines[i][:12])) for i in list(range(greeting+1, min(penitential,greeting+9))) + list(range(penitential+1,min(end,penitential+11)))]
        print(f"[ritos-ocr] Marcadores das falas: {sample}")
    print(f"[ritos-ocr] linhas=({greeting},{penitential},{end}) falas=({len(first)},{len(second)})")
    return result


def opening_from_folheto(block, field):
    """Guarda só a fala inicial, sem respostas, aclamações ou rito completo.

    A transcrição só é usada quando o folheto teve seções identificáveis.
    A saudação não inclui o sinal da cruz, que pertence ao início anterior.
    """
    speeches = []
    for line in str(block or "").splitlines():
        if line.startswith("P.: "):
            sentence = line[4:].strip()
            if sentence:
                speeches.append(sentence)
    if field == "saudacao":
        speeches = [s for s in speeches if not norm(s).startswith("em nome do pai")]
    if not speeches:
        return ""
    opening = speeches[0]
    return opening if 15 <= len(opening) <= 280 else ""


def update_entry(entry, text, url):
    changed = False

    saud = classify_saudacao(text)
    ato = classify_ato(text)
    missal_page = detect_missal_page(text)
    pref = detect_prefacio(text)
    oe = detect_eucharistic(text)
    acl = detect_acclamation(text)
    official_rites = extract_rites_from_leaflet(text)
    if entry.get("ritesPendingOfficial"):
        print(
            "[ritos-pdf] Saudação identificada:", saud or "não",
            "| Ato identificado:", ato or "não",
            "| Blocos íntegros:",
            ",".join(f"{name}:{len(block)}" for name, block in official_rites.items()) or "nenhum"
        )


    fita1 = next((x for x in entry["tapes"] if x["n"] == 1), None)
    # Somente o par íntegro permite trocar o texto. Não misturar uma fala
    # confirmada com uma opção ainda não identificada pela leitura automática.
    if fita1 and all(official_rites.get(field) for field in ("saudacao", "ato")):
        details = fita1.setdefault("details", [])
        verified = 0
        for prefix, detected, field in (
            ("Saudação ", "Saudação " + saud if saud else None, "saudacao"),
            ("Ato Penitencial — ", "Ato Penitencial — " + ato if ato else None, "ato"),
        ):
            block = opening_from_folheto(official_rites.get(field), field)
            if not block:
                continue
            row = next((d for d in details if isinstance(d, list) and len(d) >= 2
                        and str(d[0]).startswith(prefix)), None)
            if not detected:
                # Não supor letra A-H nem opção sem confirmar no texto do PDF.
                continue
            if (prefix == "Ato Penitencial — " and "," not in detected
                    and row is not None):
                previous = str(row[0]).split(" • ")[0]
                if previous.startswith(detected + ","):
                    detected = previous
            if row is None:
                details.append([detected, block])
                changed = True
            elif row[0] != detected or row[1] != block:
                row[:] = [detected, block]
                changed = True
            verified += 1
        if verified == 2:
            if fita1.pop("suggestion", None) is not None:
                changed = True
            if entry.pop("ritesPendingOfficial", None) is not None:
                changed = True
            if fita1.get("ritesOfficialUrl") != url:
                fita1["ritesOfficialUrl"] = url
                changed = True

    # Não substituir oração completa por outra fórmula se o PDF não tiver
    # sido extraído de modo verificável: somente registrar necessidade de conferência.
    if fita1 and (saud or ato) and not (official_rites.get("saudacao") and official_rites.get("ato")):
        details = fita1.setdefault("details", [])

        def apply_identification(prefix, detected_label):
            nonlocal changed
            if not detected_label:
                return
            row = next(
                (item for item in details
                 if isinstance(item, list) and len(item) >= 2
                 and str(item[0]).startswith(prefix)), None
            )
            if row is None:
                return

            previous = str(row[0]).split(" • sugestão")[0].strip()
            previous_text = str(row[1]).strip()
            only_reference = (
                not previous_text or
                "Consultar o texto integral no Missal Romano" in previous_text or
                previous_text.endswith(("...", "…"))
            )
            exact = previous == detected_label
            formula_only = (
                prefix == "Ato Penitencial —" and
                detected_label in (
                    "Ato Penitencial — Primeira fórmula",
                    "Ato Penitencial — Segunda fórmula",
                    "Ato Penitencial — Terceira fórmula"
                ) and previous.startswith(detected_label)
            )
            if not (exact or formula_only or only_reference):
                label = "Conferência necessária — " + (
                    "Saudação" if prefix == "Saudação " else "Ato Penitencial"
                )
                warning = (
                    f"Folheto indica {detected_label}; o texto existente "
                    "precisa ser conferido no Missal antes de substituir."
                )
                existing = next(
                    (d for d in details if isinstance(d, list) and len(d) >= 2
                     and d[0] == label), None
                )
                if existing is None:
                    details.append([label, warning])
                    changed = True
                elif existing[1] != warning:
                    existing[1] = warning
                    changed = True
                return

            # Sem opção detectada, não inventar 1ª, 2ª ou 3ª opção.
            chosen = previous if formula_only and not exact else detected_label
            # Uma referência ao Missal não é transcrição integral da oração.
            new_label = chosen + (" • sugestão" if only_reference else "")
            if row[0] != new_label:
                row[0] = new_label
                changed = True

        apply_identification("Saudação ", f"Saudação {saud}" if saud else None)
        apply_identification("Ato Penitencial —", f"Ato Penitencial — {ato}" if ato else None)

        required = [
            next((d for d in details if isinstance(d, list) and len(d) >= 2
                  and str(d[0]).startswith(prefix)), None)
            for prefix in ("Saudação ", "Ato Penitencial —")
        ]
        if (saud and ato and all(required)
                and all(" • sugestão" not in str(d[0]) for d in required)
                and not any(str(d[0]).startswith("Conferência necessária")
                            for d in details if isinstance(d, list) and d)):
            if fita1.pop("suggestion", None) is not None:
                changed = True

    fita2 = next((x for x in entry["tapes"] if x["n"] == 2), None)
    if fita2 and missal_page and not str(fita2.get("page") or "").strip():
        # A primeira referência no PDF pode não ser a página da Missa.
        fita2["page"] = missal_page
        changed = True

    fita3 = next((x for x in entry["tapes"] if x["n"] == 3), None)
    if fita3 and pref:
        title, page = pref
        fita3["page"] = page
        fita3["title"] = title
        fita3["details"] = [["Indicação","Identificado no folheto oficial"]]
        fita3.pop("suggestion", None)
        changed = True

    fita4 = next((x for x in entry["tapes"] if x["n"] == 4), None)
    if fita4 and oe:
        title, page = oe
        fita4["page"] = page
        fita4["title"] = title
        rows = fita4.get("details", [])
        # remove old "Uso" suggestion row
        rows = [r for r in rows if r[0] != "Uso"]
        if acl:
            found = False
            for r in rows:
                if r[0] == "Aclamação":
                    r[1] = acl
                    found = True
            if not found:
                rows.append(["Aclamação", acl])

            response = response_for_acclamation(acl)
            if response:
                response_found = False
                for r in rows:
                    if r[0] == "Resposta":
                        r[1] = response
                        response_found = True
                if not response_found:
                    rows.append(["Resposta", response])

        fita4["details"] = rows
        fita4.pop("suggestion", None)
        changed = True

    n = norm(text)
    fita5 = next((x for x in entry["tapes"] if x["n"] == 5), None)
    if fita5 and "bencao solene" in n:
        fita5["details"] = [["Indicação","O folheto traz bênção solene"]]
        fita5.pop("suggestion", None)
        changed = True

    if changed:
        entry["source"] = "Atualizado pelo folheto oficial O Povo de Deus"
        entry["note"] = "Folheto oficial encontrado e aplicado automaticamente. As partes não identificadas permanecem conforme a pré-separação do Missal."
        entry["folhetoUrl"] = url
        from ritos_texts import quick_from_tapes
        entry["quick"] = quick_from_tapes(entry["tapes"])
    return changed


# O folheto prevalece sobre qualquer sugestão pré-cadastrada. A leitura deve
# reconhecer as indicações efetivas, inclusive as orações para circunstâncias.
# Se o PDF não especificar uma fita, ela é marcada "não indicada" em vez de
# receber uma sugestão disfarçada de indicação oficial.
LEAFLET_OPENINGS = {
    "A": "A graça de nosso Senhor Jesus Cristo, o amor do Pai e a comunhão do Espírito Santo estejam convosco.",
    "B": "A graça e a paz de Deus, nosso Pai, e de Jesus Cristo, nosso Senhor, estejam convosco.",
    "C": "O Senhor, que encaminha os nossos corações para o amor de Deus e a constância de Cristo, esteja convosco.",
    "D": "O Deus da esperança, que nos cumula de toda alegria e paz em nossa fé, pela ação do Espírito Santo, esteja convosco.",
    "E": "A vós, irmãos, paz e fé da parte de Deus, o Pai, e do Senhor Jesus Cristo.",
    "F": "Irmãos eleitos segundo a presciência de Deus Pai, pela santificação do Espírito para obedecer a Jesus Cristo e participar da bênção da aspersão do seu sangue, graça e paz vos sejam concedidas abundantemente.",
    "G": "A graça e a paz daquele que é, que era e que vem, estejam convosco.",
    "H": "O Senhor esteja convosco.",
}
_INTRO_1 = "Irmãos e irmãs, reconheçamos os nossos pecados, para celebrarmos dignamente os santos mistérios."
LEAFLET_ATO_OPENINGS = {
    "Primeira fórmula, 1ª opção": _INTRO_1,
    "Primeira fórmula, 2ª opção": "O Senhor Jesus, que nos convida à mesa da Palavra e da Eucaristia, nos chama a segui-lo fielmente.",
    "Primeira fórmula, 3ª opção": "No dia em que celebramos a vitória de Cristo sobre o pecado e a morte, também nós somos convidados a morrer para o pecado e ressurgir para uma vida nova.",
    "Segunda fórmula, 1ª opção": _INTRO_1,
    "Segunda fórmula, 2ª opção": "No início desta celebração eucarística, peçamos a conversão do coração, fonte de reconciliação e comunhão com Deus e com os irmãos e irmãs.",
    "Segunda fórmula, 3ª opção": "De coração contrito e humilde, aproximemo-nos do Deus justo e santo, para que tenha piedade de nós, pecadores.",
    "Terceira fórmula, 1ª opção": _INTRO_1,
    "Terceira fórmula, 2ª opção": "Em Jesus Cristo, o justo, que intercede por nós e nos reconcilia com o Pai, abramos o nosso espírito ao arrependimento, para sermos menos indignos de nos aproximar da mesa do Senhor.",
    "Terceira fórmula, 3ª opção": "O Senhor disse: “Quem dentre vós estiver sem pecado, atire a primeira pedra”. Reconheçamo-nos todos pecadores e perdoemo-nos mutuamente do fundo do coração.",
}

# Páginas de início das Orações Eucarísticas conferidas no PDF do Missal 2023.
OE_BY_PAGE = {
    "523": "Oração Eucarística I", "536": "Oração Eucarística II",
    "537": "Oração Eucarística II", "545": "Oração Eucarística III",
    "554": "Oração Eucarística IV",
    "614": "Oração Eucarística para Diversas Circunstâncias I — A Igreja a caminho da unidade",
    "620": "Oração Eucarística para Diversas Circunstâncias II — Deus conduz sua Igreja no caminho da salvação",
    "626": "Oração Eucarística para Diversas Circunstâncias III — Jesus, caminho para o Pai",
    "632": "Oração Eucarística para Diversas Circunstâncias IV — Jesus que passa fazendo o bem",
}
# Estas Orações têm prefácio próprio, que não pode ser trocado.
OE_OWN_PREFACE = {"554", "614", "620", "626", "632"}
BLESSING_TITLES = {
    "578": "Bênção Solene — Advento", "579": "Bênção Solene — Natal",
    "585": "Bênção Solene — Tempo Comum VI", "586": "Bênção Solene — Tempo Comum",
    "587": "Bênção Solene — Na festa de um Santo",
    "588": "Bênção Solene — Celebração pelos Fiéis Defuntos",
}

def leaflet_compact(value):
    return re.sub(r"[^a-z0-9]", "", norm(value))

def _rites_region(text):
    """Trecho dos Ritos Iniciais. Quando o OCR perde os títulos (ex.: Finados),
    usa o texto entre "Em nome do Pai" e o Glória/Oração do dia."""
    sa = section(text, "SAUDAÇÃO INICIAL", ["ATO PENITENCIAL"])
    at = section(text, "ATO PENITENCIAL", ["HINO DO GLÓRIA", "GLÓRIA", "COLETA", "ORAÇÃO DO DIA"])
    if sa and at:
        return sa, at
    nt = norm(text)
    pos = nt.find("em nome do pai")
    if pos < 0:
        return sa, at
    ends = [p for p in (nt.find(h, pos) for h in ("hino do gloria", "oracao do dia", "coleta", "gloria a deus nas alturas")) if p > pos]
    region = nt[pos:min(ends) if ends else pos + 2500]
    return (sa or region), (at or region)


def leaflet_initial_choices(text):
    """Identificar Saudação (A–H) e Ato Penitencial (fórmula + opção) pelo texto
    do folheto, sem presumir. Prefixos compactos toleram espaços e hifenização do OCR."""
    sa_raw, at_raw = _rites_region(text)
    # Folhetos costumam dizer "irmãos e irmãs" onde o Missal diz "irmãos"
    # (ex.: Saudação E em 15/11/2026).
    sa = leaflet_compact(sa_raw).replace("irmaoseirmas", "irmaos")
    at = leaflet_compact(at_raw)
    greeting = next(
        (letter for letter, opening in SAUDACOES
         if leaflet_compact(opening)[:18] in sa), None
    )
    penitential = None
    if "osenhordissequemdentrevos" in at:
        penitential = "Terceira fórmula, 3ª opção"
    elif "emjesuscristoojustoqueintercede" in at:
        penitential = "Terceira fórmula, 2ª opção"
    elif "decoracaocontritoehumilde" in at:
        penitential = "Segunda fórmula, 3ª opção"
    elif "noiniciodestacelebracaoeucaristica" in at:
        penitential = "Segunda fórmula, 2ª opção"
    elif "nodiaemquecelebramosavitoriadecristo" in at:
        penitential = "Primeira fórmula, 3ª opção"
    elif "osenhorjesusquenosconvida" in at:
        penitential = "Primeira fórmula, 2ª opção"
    elif "irmaoseirmasreconhecamososnossospecados" in at:
        # A introdução da 1ª opção é comum às três fórmulas: o que vem depois decide.
        if "confessemososnossospecados" in at or "confessoadeus" in at:
            penitential = "Primeira fórmula, 1ª opção"
        elif "tendecompaixaodenossenhor" in at:
            penitential = "Segunda fórmula, 1ª opção"
        elif "tendepiedadedenos" in at:
            penitential = "Terceira fórmula, 1ª opção"
    return greeting, penitential


# Bênçãos Solenes ocupam as páginas 578–588 do Missal Romano 2023.
VALID_BLESSING_PAGES = {str(n) for n in range(578, 589)}


def _valid_blessing_page(excerpt):
    """Página da bênção no folheto, aceitando só páginas da seção de Bênçãos.
    Em uma faixa "587-588" usa a primeira; se o OCR trocar um dígito do início
    (ex.: "567-588"), usa a página anterior ao fim da faixa."""
    m = re.search(r"\bp(?:ag)?\.\s*(\d{3})(?:\s*[-–]\s*(\d{3}))?", excerpt)
    if not m:
        return None
    first, last = m.group(1), m.group(2)
    if first in VALID_BLESSING_PAGES:
        return first
    if last and last in VALID_BLESSING_PAGES:
        prev = str(int(last) - 1)
        return prev if prev in VALID_BLESSING_PAGES else last
    return None

def _flat_leaflet_text(text):
    # Junta hifenização de fim de linha ("De-\nfuntos") e normaliza espaços.
    flat = re.sub(r"-\s*\n\s*", "", text)
    return re.sub(r"\s+", " ", flat)


def _preface_by_page(page):
    """Se o nome do prefácio veio truncado pelo OCR, a página do Missal identifica o prefácio."""
    for title, info in _verified_prefaces().items():
        if str(info.get("page")) == str(page):
            return (title, info.get("page"), info.get("subtitle", ""))
    return None


def _verified_prefaces():
    path = ROOT / "missal-prefaces-verified.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("prefaces", {})
    except (OSError, ValueError):
        return {}


def _words(value):
    return [w for w in re.split(r"[^a-z0-9]+", norm(value)) if w and w != "prefacio"]


def _match_preface(folheto_title):
    """Encontra o prefácio do Missal pelo nome/subtítulo escrito no folheto.
    Retorna (título, página, subtítulo) do Missal ou None.

    O nome é comparado palavra por palavra (assim "Advento I — As duas
    vindas" não vira "Advento IA", nem "Defuntos I" vira "Defuntos IV"), e o
    subtítulo escrito no folheto vale mais que o nome."""
    name, _, rest = folheto_title.partition(" — ")
    # Algarismos romanos lidos errado pelo OCR: "Il"/"ll" = II, "Ill" = III, "lV" = IV
    name = re.sub(r"\b[Il1]{1,3}[Vv]?\b", lambda m: m.group(0).replace("l", "I").replace("1", "I").replace("v", "V")
                  if re.fullmatch(r"[Il1]{1,3}[Vv]?", m.group(0)) and m.group(0) not in ("l",) else m.group(0), name)
    # "Advento I A" / "Advento I-A" = "Advento IA" (só dentro do nome)
    name = re.sub(r"\b([IVX]+)[\s-]+A\b", r"\1A", name)
    want_words = _words(name.replace("Fiéis", "").replace("fiéis", ""))
    want_all = leaflet_compact(folheto_title)
    if not want_words:
        return None
    best, best_score = None, None
    for title, info in _verified_prefaces().items():
        key_words = _words(title)
        sub = leaflet_compact(info.get("subtitle", ""))
        name_ok = key_words and want_words[:len(key_words)] == key_words
        sub_ok = bool(sub) and len(sub) >= 12 and sub in want_all
        if not (name_ok or sub_ok):
            continue
        score = (2 if sub_ok else 0) + (1 if name_ok else 0), len(key_words)
        if best_score is None or score > best_score:
            best, best_score = (title, info.get("page"), info.get("subtitle", "")), score
    return best


_ACCENT_MAP = str.maketrans("ÁÀÂÃÄáàâãäÉÈÊËéèêëÍÌÎÏíìîïÓÒÔÕÖóòôõöÚÙÛÜúùûüÇç",
                             "AAAAAaaaaaEEEEeeeeIIIIiiiiOOOOOoooooUUUUuuuuCc")
# "MR" como o OCR costuma ler: MR, M.R., M R, UR, MN, M., Mr.
_MR = r"(?:\b[MU]\.?\s?[RN]\b\.?|\bM\.)"


def _plain(s):
    """Sem acentos, minúsculo e com o MESMO comprimento (os índices batem com o original)."""
    return s.translate(_ACCENT_MAP).lower()


def leaflet_oe_prefacio(text):
    flat = _flat_leaflet_text(text)
    plain = _plain(flat)
    oe = None
    # Tolerante a erros de OCR ("EUCARIÍSTICA", "Ill" no lugar de "III", "M." no lugar de "MR"):
    # o que decide é o número da página logo depois do título, conferido com as páginas
    # das Orações Eucarísticas no Missal.
    for m in re.finditer(r"ora[cç]?[a-z]{0,2}o\s+eu[cg]ar[a-z]{1,4}stica.{0,120}?\bp(?:ag)?\.?\s*(\d{3})\b", plain):
        if m.group(1) in OE_BY_PAGE:
            oe = (OE_BY_PAGE[m.group(1)], m.group(1))
            break
    pref = None
    pm = re.search(r"pref[a-z]{0,2}cio\s*:?\s*(.{3,140}?)\s*[-–—]+\s*" + _MR + r"[\s.,;:]*p(?:ag)?\.?\s*(\d{3})\b", plain, re.I)
    if pm:
        folheto_title = re.sub(r"\s*[-–—]+\s*", " — ", flat[pm.start(1):pm.end(1)]).strip(" .,-—")
        folheto_page = pm.group(2)
        matched = _match_preface("Prefácio " + folheto_title) or _preface_by_page(folheto_page)
        by_page = _preface_by_page(folheto_page)
        sub_confirmed = bool(matched and matched[2]) and \
            leaflet_compact(matched[2]) in leaflet_compact(folheto_title)
        if matched and by_page and matched[1] != folheto_page and not sub_confirmed \
                and _words(matched[0])[:-1] == _words(by_page[0])[:-1]:
            # Mesmo grupo de prefácios (ex.: Advento I x Advento IA) e o folheto
            # não traz o subtítulo: a página escrita no folheto decide qual é.
            # (Se o subtítulo confirma o nome, vale o nome: ex. 02/11, folheto
            # com "Defuntos IV — Da vida terrena…" e página errada.)
            matched = by_page
        if matched:
            title, page, subtitle = matched
            pref = (title + (" — " + subtitle if subtitle else ""), page)
            if page != folheto_page:
                pref = pref + ("O folheto indica p. " + folheto_page + "; no Missal Romano 2023 este prefácio está na p. " + page + ".",)
        else:
            nice = folheto_title[:1].upper() + folheto_title[1:]
            try:
                anchors = json.loads((ROOT / "missal-reference-index.json").read_text(encoding="utf-8")).get("anchors", {})
            except (OSError, ValueError):
                anchors = {}
            anchor = str(anchors.get(folheto_page, ""))
            if "prefácio" in anchor.lower():
                pref = (anchor + " — " + nice, folheto_page)
            else:
                pref = ("Prefácio — " + nice, folheto_page)
    if oe and not pref and oe[1] in OE_OWN_PREFACE:
        if " — " in oe[0]:
            # Diversas Circunstâncias: o prefácio leva o nome da própria Oração.
            pref = ("Prefácio próprio — " + oe[0].split(" — ", 1)[1], oe[1])
        else:
            pref = ("Prefácio próprio da " + oe[0], oe[1])
    if oe or pref:
        if not oe or not pref:
            legacy_pref, legacy_oe = _legacy_leaflet_oe_prefacio(text)
            oe = oe or legacy_oe
            pref = pref or legacy_pref
        return pref, oe
    return _legacy_leaflet_oe_prefacio(text)


def _legacy_leaflet_oe_prefacio(text):
    c = leaflet_compact(text)
    # No folheto de 18/10/2026, o OCR lê "circuntancias" e
    # "je- sus, caminho para o Pai". O prefácio é parte da própria OE III.
    if ("oracaoeucaristicaparadiversas" in c
            and "jesuscaminhoparaopai" in c):
        return (
            ("Prefácio próprio — Jesus, caminho para o Pai", "626"),
            ("Oração Eucarística para Diversas Circunstâncias III — Jesus, caminho para o Pai", "626"),
        )
    if "oracaoeucaristicaparadi" in c and "caminhodaunidade" in c and "p614" in c:
        return (
            ("Prefácio próprio — A Igreja a caminho da unidade", "614"),
            ("Oração Eucarística para Diversas Circunstâncias I — A Igreja a caminho da unidade", "614"),
        )
    if "oracaoeucaristicaiii" in c and "p545" in c:
        oe = ("Oração Eucarística III", "545")
    elif "oracaoeucaristicai" in c and "p523" in c:
        oe = ("Oração Eucarística I", "523")
    elif "oracaoeucaristicaii" in c and "p536" in c:
        oe = ("Oração Eucarística II", "536")
    else:
        oe = None

    if "prefaciodosdomingosdotempo" in c and "p477" in c:
        pref = ("Prefácio dos Domingos do Tempo Comum IV", "477")
    elif "domisteriodemariaedaigreja" in c and "p828" in c:
        pref = ("Prefácio próprio — Do mistério de Maria e da Igreja", "828")
    else:
        detected = detect_prefacio(text)
        pref = detected if detected and leaflet_compact(detected[0]) in c else None
    return pref, oe

def formulary_page_confirmed_in_missal(entry, page):
    """Página independente do PDF do folheto, conferida no índice do Missal 2023.

    O fato de o folheto não mencionar um número NÃO invalida a página do
    formulário no Missal. Não implica que escolhas do folheto estejam confirmadas.
    """
    # Aceita também várias missas no mesmo dia, ex.: Finados "846 / 847 / 848".
    if (not re.fullmatch(r"\d+(\s*/\s*\d+)*", str(page).strip())
            or not FORMULARY_INDEX_FILE.exists()):
        return False
    try:
        references = json.loads(FORMULARY_INDEX_FILE.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return False
    celebration = str(entry.get("celebration") or "").strip()
    return any(
        str(reference.get("celebration", "")).strip() == celebration
        and str(reference.get("missal_formulary_page", "")).strip() == str(page)
        for reference in references.get("entries", {}).values()
    )


def _keep_as_suggestion(tape):
    """Regra do usuário: quando o folheto não indica (ou o leitor não
    reconhece) uma parte, manter a sugestão existente em vez de apagar a
    página. Retorna True se a fita foi mantida como sugestão."""
    if tape.get("n") == 1:
        rows = [r for r in tape.get("details", [])
                if isinstance(r, list) and len(r) >= 2
                and str(r[0]).startswith(("Saudação", "Ato Penitencial"))
                and "a conferir" not in str(r[0]).lower()
                and str(r[1]).strip()]
        if len(rows) < 2:
            return False
        for r in rows:
            if " • sugestão" not in str(r[0]):
                r[0] = str(r[0]) + " • sugestão"
    else:
        page = str(tape.get("page", "")).strip()
        title = str(tape.get("title", "")).lower()
        if page in ("", "—", "?") or "não identificad" in title or "a conferir" in title:
            return False
    tape["suggestion"] = True
    tape.pop("verifiedByFolheto", None)
    tape.pop("notIndicated", None)
    return True


def update_entry_verified(entry, text, url):
    """Aplicar somente o que é verificável no folheto e não inventar fitas."""
    snapshot = json.dumps(entry, ensure_ascii=False, sort_keys=True)
    # Mantém uma transcrição conferida se o mesmo PDF já foi aplicado.
    saved_url = entry.get("folhetoDesktopUrl") or entry.get("folhetoUrl")
    if (entry.get("officialLeafletApplied")
            and entry.get("officialVerifiedParts") == [1, 2, 3, 4]
            and saved_url == url):
        # Mesmo com o folheto já aplicado, a aclamação do "Mistério da fé"
        # precisa seguir o folheto (ex.: 11/10/2026 tinha ficado como sugestão).
        acl = detect_acclamation(text)
        t4 = next((t for t in entry.get("tapes", []) if t.get("n") == 4), None)
        if acl and t4 is not None:
            rows = [r for r in t4.get("details", []) if isinstance(r, list) and len(r) >= 2]
            current = next((r for r in rows if str(r[0]).startswith("Aclamação")), None)
            if current is None or current[1] != acl or "sugestão" in (str(current[0]) + str(current[1])).lower():
                response = response_for_acclamation(acl)
                others = [r for r in rows if not str(r[0]).startswith(("Aclamação", "Resposta", "Uso"))]
                t4["details"] = [["Aclamação", acl]] + ([["Resposta", response.strip("“”")]] if response else []) + others
        return fill_folheto_gaps(entry)
    # Um PDF alternativo não pode apagar partes já verificadas só porque
    # sua extração está incompleta. Isso vale também quando a página da Missa
    # está confirmada no índice, mas ainda não no folheto.
    previously_verified = {
        n for n in entry.get("officialVerifiedParts", []) if isinstance(n, int)
    }
    # Vale também para o MESMO PDF: uma releitura com OCR pior não pode
    # apagar Saudação/Ato/páginas que já foram conferidas antes.
    if previously_verified:
        candidate_saud, candidate_ato = leaflet_initial_choices(text)
        candidate_pref, candidate_oe = leaflet_oe_prefacio(text)
        candidate_page = detect_missal_page(text)
        tapes_by_n = {t.get("n"): t for t in entry.get("tapes", [])}
        current_page = str(tapes_by_n.get(2, {}).get("page", "")).strip()
        candidate_verified = set()
        if (candidate_saud and candidate_ato
                and candidate_saud in LEAFLET_OPENINGS
                and candidate_ato in LEAFLET_ATO_OPENINGS):
            candidate_verified.add(1)
        if (candidate_page and current_page.isdigit()
                and candidate_page == current_page):
            candidate_verified.add(2)
        if candidate_pref:
            candidate_verified.add(3)
        if candidate_oe:
            candidate_verified.add(4)
        if any("bencao solene" in norm(line) and len(norm(line)) <= 160
               for line in text.splitlines()):
            candidate_verified.add(5)
        if not previously_verified.issubset(candidate_verified):
            print(
                "[folheto] Variante incompleta; preservando partes verificadas:",
                url, "anteriores=", sorted(previously_verified),
                "reconhecidas=", sorted(candidate_verified)
            )
            # Mas o que foi lido com segurança nesta leitura corrige o que estava
            # salvo (ex.: prefácio lido errado antes por falha no leitor).
            t3 = tapes_by_n.get(3)
            fixed = False
            if candidate_pref and t3 and str(t3.get("page")) != str(candidate_pref[1]):
                fixed = True
                print("[folheto] Prefácio corrigido:", t3.get("title"), t3.get("page"), "->",
                      candidate_pref[0], candidate_pref[1])
                t3["title"], t3["page"] = candidate_pref[0], candidate_pref[1]
                t3["details"] = [["Indicação", "Prefácio indicado no folheto oficial"]]
                if len(candidate_pref) > 2 and candidate_pref[2]:
                    t3["details"].append(["Atenção", candidate_pref[2]])
                t3["verifiedByFolheto"] = True
                t3.pop("notIndicated", None)
                t3.pop("suggestion", None)
                entry["quick"] = quick_from_tapes(entry["tapes"])
            return fill_folheto_gaps(entry) or fixed

    saud, ato = leaflet_initial_choices(text)
    pref, oe = leaflet_oe_prefacio(text)
    acl = detect_acclamation(text)
    tapes = {t["n"]: t for t in entry["tapes"]}

    t1 = tapes[1]
    if saud and ato and saud in LEAFLET_OPENINGS and ato in LEAFLET_ATO_OPENINGS:
        ato_row = ["Ato Penitencial — " + ato, LEAFLET_ATO_OPENINGS[ato]]
        formula = ato.split(",")[0]
        for row in t1.get("details", []):
            if (isinstance(row, list) and len(row) >= 2
                    and str(row[0]).startswith("Ato Penitencial — " + formula)
                    and leaflet_compact(str(row[1])).startswith(leaflet_compact(LEAFLET_ATO_OPENINGS[ato])[:40])
                    and " • sugestão" not in str(row[0])):
                ato_row = [str(row[0]), str(row[1])]
                break
        t1["details"] = [
            ["Saudação " + saud, LEAFLET_OPENINGS[saud]],
            ato_row,
        ]
        t1["verifiedByFolheto"] = True
        t1.pop("notIndicated", None)
    elif not _keep_as_suggestion(t1):
        t1["details"] = [
            ["Saudação — a conferir", "Não identificada com segurança na leitura do folheto."],
            ["Ato Penitencial — a conferir", "Não identificado com segurança na leitura do folheto."],
        ]
        t1.pop("verifiedByFolheto", None)
    if t1.get("verifiedByFolheto"):
        t1.pop("suggestion", None)

    t2 = tapes[2]
    # Um folheto pode mencionar várias páginas do Missal, inclusive as da
    # Oração Eucarística. Jamais marcar a página da Missa como confirmada
    # apenas porque o PDF foi localizado.
    found_page = detect_missal_page(text)
    registered_page = str(t2.get("page", "")).strip()
    if (found_page and found_page == registered_page
            and registered_page.isdigit()):
        t2["details"] = [["Formulário", "Página da Missa indicada e conferida no folheto oficial."]]
        t2["verifiedByFolheto"] = True
        t2.pop("suggestion", None)
        t2.pop("pageUnverified", None)
        t2.pop("folhetoPageNotSpecified", None)
    else:
        t2.pop("verifiedByFolheto", None)
        if formulary_page_confirmed_in_missal(entry, registered_page):
            # A página 411 do 29º Domingo, por exemplo, já está conferida no
            # índice do Missal, mesmo que a leitura do folheto não a mencione.
            t2["details"] = [[
                "Referência do Missal",
                "Página " + registered_page + " confirmada no índice do Missal "
                "Romano CNBB 2023 (o folheto não imprime o número desta página)."
            ]]
            t2.pop("pageUnverified", None)
            t2.pop("suggestion", None)
            t2["folhetoPageNotSpecified"] = True
        else:
            t2["details"] = [[
                "Página", "A página da Missa ainda não foi confirmada nem no "
                "índice do Missal nem na leitura do folheto. Conferir."
            ]]
            t2.pop("folhetoPageNotSpecified", None)
            t2["pageUnverified"] = True
            t2["suggestion"] = True

    t3 = tapes[3]
    if pref:
        t3["title"], t3["page"] = pref[0], pref[1]
        t3["details"] = [["Indicação", "Prefácio indicado no folheto oficial"]]
        if len(pref) > 2 and pref[2]:
            t3["details"].append(["Atenção", pref[2]])
        t3["verifiedByFolheto"] = True
        t3.pop("notIndicated", None)
    elif not _keep_as_suggestion(t3):
        t3.update({
            "title": "Prefácio — não identificado no folheto", "page": "—",
            "notIndicated": True,
            "details": [["Indicação", "Prefácio não identificado com segurança no PDF."]],
        })
        t3.pop("verifiedByFolheto", None)
    if t3.get("verifiedByFolheto"):
        t3.pop("suggestion", None)

    t4 = tapes[4]
    if oe:
        t4["title"], t4["page"] = oe
        rows = []
        if acl:
            rows.append(["Aclamação", acl])
            response = response_for_acclamation(acl)
            if response:
                rows.append(["Resposta", response.strip("“”")])
        else:
            rows.append(["Aclamação", "Não identificada no folheto; conferir antes da celebração."])
        t4["details"] = rows
        t4["verifiedByFolheto"] = True
        t4.pop("notIndicated", None)
    elif not _keep_as_suggestion(t4):
        t4.update({
            "title": "Oração Eucarística — não identificada no folheto",
            "page": "—", "notIndicated": True,
            "details": [["Indicação", "Oração Eucarística não identificada com segurança no PDF."]],
        })
        t4.pop("verifiedByFolheto", None)
    if t4.get("verifiedByFolheto"):
        t4.pop("suggestion", None)

    # Se a bênção solene é mencionada no folheto, a indicação é oficial;
    # sem número impresso, a página é sugestão e não confirmação.
    blessing_page = None
    blessing_mentioned = False
    normalized_lines = [norm(line) for line in text.splitlines()]
    for idx, line in enumerate(normalized_lines):
        is_solemn = "bencao solene" in line
        is_final = bool(re.search(r"\bben[cç]ao final\b", line))
        if not (is_solemn or is_final) or len(line) > 160:
            continue
        excerpt = " ".join(normalized_lines[idx:idx+3])
        m = re.search(r"(?:\b(?:mr|ur|missal romano)\b[.,:\s-]*)?\bp(?:ag)?\.\s*(\d{3})\b", excerpt)
        if is_final and not m:
            # "Bênção final" sem página = bênção simples; não indica bênção solene.
            continue
        blessing_mentioned = True
        if m:
            blessing_page = _valid_blessing_page(excerpt) or None
        break

    t5 = tapes[5]
    if blessing_mentioned:
        if blessing_page:
            t5.update({
                "page": blessing_page,
                "title": BLESSING_TITLES.get(blessing_page, "Bênção Solene — conforme o folheto"),
                "details": [["Indicação", "Bênção Solene indicada no folheto oficial."]],
            })
            t5.pop("pageSuggestion", None)
            t5.pop("suggestion", None)
        else:
            proposed_page, _ = suggested_blessing(entry)
            t5.update({
                "page": proposed_page, "title": "Bênção Solene — conforme o folheto",
                "details": [["Indicação", "O folheto indica a bênção solene."],
                            ["Página", "Sugestão de página: número não identificado no folheto."]],
                "pageSuggestion": True,
            })
            t5.pop("suggestion", None)
        t5["verifiedByFolheto"] = True
        t5.pop("notIndicated", None)
    else:
        # O folheto pode omitir a bênção, mas a Fita 5 continua separada.
        # Preservar sugestões já cadastradas e conferidas; só recorrer à
        # sugestão geral quando a página ainda não estiver preenchida.
        proposed_page = str(t5.get("page", "—")).strip()
        proposed_title = str(t5.get("title", "")).strip()
        if not proposed_page.isdigit() or not t5.get("suggestion"):
            proposed_page, proposed_title = suggested_blessing(entry)
        t5.update({
            "page": proposed_page, "title": proposed_title,
            "suggestion": True,
            "details": [
                ["Indicação", "O folheto não indica bênção solene específica."],
                ["Sugestão", "Bênção sugerida pelo tempo litúrgico ou pela celebração; uso facultativo."],
            ],
        })
        t5.pop("verifiedByFolheto", None)
        t5.pop("pageSuggestion", None)
        # Com página sugerida, a fita não é "sem página": o site mostra a página.
        if any(ch.isdigit() for ch in str(proposed_page)):
            t5.pop("notIndicated", None)
        else:
            t5["notIndicated"] = True

    verified = [n for n, t in tapes.items() if t.get("verifiedByFolheto")]
    entry["officialVerifiedParts"] = sorted(verified)
    # No próprio Missal, o formulário tem página já confirmada no índice.
    # O folheto pode não imprimir o número dessa página. Nesse caso as
    # escolhas dos ritos, prefácio e OE continuam sendo oficiais.
    missal_formulary_known = bool(t2.get("folhetoPageNotSpecified")) and (
        formulary_page_confirmed_in_missal(entry, t2.get("page"))
    )
    entry["officialLeafletApplied"] = (
        all(n in verified for n in (1, 3, 4))
        and (2 in verified or missal_formulary_known)
    )
    entry["ritesPendingOfficial"] = not t1.get("verifiedByFolheto", False)
    entry["source"] = "Folheto oficial O Povo de Deus • Arquidiocese de Brasília"
    entry["note"] = (
        "Separação conforme o folheto oficial. As partes não indicadas "
        "ou não identificadas estão sinalizadas, sem escolhas inventadas."
    )
    entry["folhetoUrl"] = url
    fill_folheto_gaps(entry)
    return json.dumps(entry, ensure_ascii=False, sort_keys=True) != snapshot

# Aplicação segura, incluindo quando o PDF não traz todas as indicações.
update_entry = update_entry_verified


def only_dates():
    """FOLHETO_ONLY=2026-12-20,2026-12-24 limita a rodada a essas datas.

    Usado pela rede de segurança do pipeline para aplicar os folhetos um a um:
    se um deles falhar nas verificações, só ele fica de fora."""
    return {d.strip() for d in os.environ.get("FOLHETO_ONLY", "").split(",") if d.strip()}


def main():
    only = only_dates()
    data = load_data()
    pdfs = []
    for y,m in candidate_months():
        try:
            pdfs.extend(list_pdfs(y,m))
        except Exception as e:
            print(f"[aviso] Falha ao listar {y}/{m:02d}: {e}")

    # Em caso de listagem de arquivos bloqueada, consulta o catálogo oficial.
    pdfs.extend(discover_recent_media())
    changed_any = False
    discovered_leaflets = {}
    seen = set()

    for key, entry in data.items():
        if only and key not in only:
            continue
        if apply_rite_suggestions(entry):
            changed_any = True
        # Reaplica sugestões nas lacunas mesmo em folhetos já cadastrados.
        if fill_folheto_gaps(entry):
            changed_any = True
        # Reconstrói também datas oficiais já conhecidas, especialmente as
        # que foram cadastradas sem copiar os dois ritos no primeiro momento.
        if entry.get("ritesPendingOfficial"):
            known_url = (entry.get("folhetoDesktopUrl") or entry.get("folhetoUrl")
                         or entry.get("folhetoMobileUrl"))
            if not known_url:
                continue
            seen.add(known_url)
            try:
                source = pdf_text(known_url, allow_ocr=True)
                print("[folheto-diagnostico]", key, "ritos=", leaflet_initial_choices(source),
                      "prefacio/oe=", leaflet_oe_prefacio(source),
                      "pagina=", detect_missal_page(source), "aclamacao=", detect_acclamation(source))
                if update_entry(entry, source, known_url):
                    changed_any = True
                if date.fromisoformat(key).weekday() == 6:
                    discovered_leaflets.setdefault(key, {})[leaflet_variant(known_url)] = known_url
            except Exception as exc:
                print(f"[aviso] Folheto do dia {key} não foi processado: {exc}")

    # OCR consome recursos: só analisa os folhetos de datas próximas,
    # identificadas no nome do arquivo, sem varrer todos os PDFs antigos.
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    for url in pdfs:
        if url in seen:
            continue
        seen.add(url)
        filename_key = leaflet_date_from_filename(url)
        if not filename_key or filename_key not in data:
            continue
        if only and filename_key not in only:
            continue
        # Folheto especial de 12/10: usar o modelo das paróquias, não o da Esplanada.
        if filename_key == "2026-10-12" and "esplanada" in norm(url):
            continue
        # Evita OCR duplicado de um rascunho sufixado -1 quando já há PDF final.
        if url.lower().endswith("-1.pdf") and url[:-6] + ".pdf" in pdfs:
            continue
        distance = (date.fromisoformat(filename_key) - today).days
        if distance < -14 or distance > 35:
            continue
        try:
            entry = data[filename_key]
            already_verified = bool(entry.get("tapes", [{}])[0].get("ritesOfficialUrl"))
            text = pdf_text(url, allow_ocr=not already_verified)
            text_key = parse_date(text)
            key = filename_key
            if text_key and text_key != filename_key:
                # O OCR às vezes lê o dia errado ("1º" vira "12"). Se o mês e o
                # ano batem, vale a data do nome do arquivo; se não batem, é
                # outro folheto e ele é ignorado.
                if text_key[:7] != filename_key[:7]:
                    print(f"[aviso] Data do folheto ({text_key}) não coincide com o nome do PDF: {url}")
                    continue
                print(f"[aviso] Dia lido no PDF ({text_key}) difere do nome do arquivo; usando {filename_key}: {url}")

            dt = date.fromisoformat(key)
            variant = leaflet_variant(url)

            # Guarda todos os folhetos datados encontrados, inclusive de dias
            # de semana. O mapa dominical usado como fallback continua separado.
            if dt.weekday() == 6:
                bucket = discovered_leaflets.setdefault(key, {})
                if variant not in bucket:
                    bucket[variant] = url

            print(f"[folheto] {key} ({variant}): {url}")

            # Se a data já existe no site, salva o link direto do folheto.
            # Isso permite que um folheto especial de segunda a sábado tenha
            # prioridade somente no próprio dia.
            if key not in data:
                continue

            entry = data[key]
            url_field = (
                "folhetoMobileUrl" if variant == "mobile"
                else "folhetoDesktopUrl" if variant == "desktop"
                else "folhetoUrl"
            )
            if entry.get(url_field) != url:
                entry[url_field] = url
                changed_any = True

            # Priorizar o PDF desktop quando ele já foi lido e confirmou as
            # partes principais. Se a extração desktop falhou ou não confirmou
            # as escolhas, processar também a versão celular com OCR ampliado.
            if (variant == "mobile" and entry.get("folhetoDesktopUrl")
                    and entry.get("officialLeafletApplied")
                    and all(n in entry.get("officialVerifiedParts", []) for n in (1, 3, 4))):
                print("[folheto] mobile mantido apenas como link; PDF desktop já confirmou as indicações:", key)
                continue

            # Quando houver folheto oficial, aplicar escolhas comprovadas
            # da edição completa, nunca textos presumidos pelo calendário.
            if update_entry(entry, text, url):
                changed_any = True
        except Exception as e:
            print(f"[aviso] Falha em {url}: {e}")

    # Reconstrói a separação rápida a partir das páginas finais das fitas.
    # A validação dos ritos considera também verifiedByFolheto da Fita 1,
    # pois uma variante parcial não invalida partes já confirmadas.
    # após TODAS as alterações do folheto/sugestões. Assim o dado salvo nunca
    # fica defasado quando uma fita muda ou duas fitas usam a mesma página.
    for entry in data.values():
        quick = quick_from_tapes(entry.get("tapes", []))
        if entry.get("quick") != quick:
            entry["quick"] = quick
            changed_any = True

    if changed_any:
        save_data(data)
        print("Dados atualizados.")
    else:
        print("Nenhuma alteração necessária nos dados.")

    leaflet_key, leaflet_urls = choose_week_leaflet(discovered_leaflets)
    if leaflet_key and leaflet_urls:
        save_leaflet_status(leaflet_key, leaflet_urls)
        target = target_sunday().isoformat()
        if leaflet_key == target:
            print(f"[folheto-semanal] Folheto da semana disponível: {leaflet_key}")
        else:
            print(f"[folheto-semanal] Folheto da semana ainda indisponível; mantendo {leaflet_key}.")
    else:
        print("[folheto-semanal] Nenhum folheto válido encontrado; status anterior preservado.")

    print("Atualização de dados concluída. Aguardando validação antes da publicação.")

if __name__ == "__main__":
    main()
