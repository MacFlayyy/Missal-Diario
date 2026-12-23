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
from urllib.parse import unquote, urljoin
import copy, json, os, re, unicodedata
import subprocess, tempfile, shutil

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
import liturgical_calendar as lc
apply_rite_suggestions = lambda e: False
from ritos_texts import (absent_part, fill_folheto_gaps, leaflet_complete,
                         leaflet_required_parts, quick_from_tapes)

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

def leaflet_kind(url, day):
    """Para que Missa é o folheto, pelo nome do arquivo.

    Alguns dias têm mais de um folheto com a mesma data (Pentecostes e a sua
    Vigília, Corpus Christi das paróquias e da Esplanada, a Missa do Crisma na
    Quinta-feira Santa). O dia do site segue só o folheto da Missa do dia:
    "dia" é aplicado; os outros são ignorados."""
    name = norm(unquote(url).rsplit("/", 1)[-1])
    if "esplanada" in name:
        return "esplanada"
    if "crisma" in name or "santos-oleos" in name or "santos oleos" in name:
        return "crisma"
    if (day.month, day.day) == (12, 24) and "natal" in name:
        return "natal"
    if "vigilia" in name and "pascal" not in name and lc.temporal(day)["key"] != "vigilia-pascal":
        return "vigilia"
    return "dia"


def leaflet_version(url):
    """Ordem de envio do arquivo: (ano, mês da pasta, número da cópia).

    Quando a Arquidiocese corrige um folheto e reenvia o arquivo com o mesmo
    nome, o site dela acrescenta -1, -2, -3… Ex.: 14/06/2026 teve "Prova-Final",
    "Prova-Final-2" e "Prova-Final-3". Vale sempre o mais novo."""
    folder = re.search(r"/(20\d{2})/(\d{2})/", url)
    copy_number = re.search(r"-(\d{1,2})\.pdf$", url, re.I)
    return (int(folder.group(1)) if folder else 0, int(folder.group(2)) if folder else 0,
            int(copy_number.group(1)) if copy_number else 0)


def newest_leaflets(pdfs):
    """Um arquivo por data, tipo e formato (PDF de impressão ou de celular):
    o mais novo. Devolve na ordem: impressão antes da versão de celular."""
    best = {}
    for url in dict.fromkeys(pdfs):
        key = leaflet_date_from_filename(url)
        if not key:
            continue
        kind = leaflet_kind(url, date.fromisoformat(key))
        slot = (key, kind, leaflet_variant(url))
        if slot not in best or leaflet_version(url) > leaflet_version(best[slot]):
            best[slot] = url
    rank = {"desktop": 0, "generic": 1, "mobile": 2}
    return [best[slot] for slot in sorted(best, key=lambda x: (x[0], x[1], rank[x[2]]))]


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
    # A data vem como "24_05"; o começo do nome é o número do folheto ("33-1-Povo-Deus").
    pairs = re.findall(r"(?<!\d)([0-3]?\d)_([01]?\d)(?!\d)", filename)
    pairs += re.findall(r"(?<!\d)([0-3]?\d)-([01]?\d)(?!\d)", re.sub(r"^\d+([_-]\d+)?[_-]+(?=[a-z])", "", filename))
    for pair in pairs:
        day, month = (int(x) for x in pair)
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
    if "tudo isto e misterio da fe" in n:       # só na Oração Eucarística V (Missal, p. 566)
        return ("Toda vez que comemos deste Pão, toda vez que bebemos deste Vinho, "
                "recordamos a paixão de Jesus Cristo e ficamos esperando sua vinda.")
    if "misterio da fe para a salvacao do mundo" in n:
        return "Salvador do mundo, salvai-nos, vós que nos libertastes pela cruz e ressurreição."
    if "misterio da fe e do amor" in n:
        return "Todas as vezes que comemos deste pão e bebemos deste cálice, anunciamos, Senhor, a vossa morte, enquanto esperamos a vossa vinda!"
    if "misterio da fe" in n:
        return "Anunciamos, Senhor, a vossa morte e proclamamos a vossa ressurreição. Vinde, Senhor Jesus!"
    return None

def leaflet_mass_pages(text):
    """(primeira, última) página da Missa impressa no cabeçalho do folheto:
    "Cor litúrgica: roxo — Formulário de Missa — Missal Romano, p.170-171"."""
    m = re.search(r"formul[a-z]{2,7}\s+d[aeo]\s+missa\s*[-–—]*\s*(?:missal\s+romano|m\.?\s?r\.?)[\s.,;:]*"
                  r"p(?:ag)?\.?\s*(\d{2,4})(?:\s*[-–—]\s*(\d{2,4}))?", _plain(_flat_leaflet_text(text)))
    if not m:
        return None
    first = int(m.group(1))
    last = int(m.group(2) or first)
    return (first, last) if first <= last <= first + 80 else (first, first)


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
    "Primeira fórmula, 2ª opção": "O Senhor Jesus, que nos convida à mesa da Palavra e da Eucaristia, nos chama a segui-lo fielmente. Reconheçamos ser pecadores e invoquemos com confiança a misericórdia do Pai.",
    "Primeira fórmula, 3ª opção": "No dia em que celebramos a vitória de Cristo sobre o pecado e a morte, também nós somos convidados a morrer para o pecado e ressurgir para uma vida nova. Reconheçamo-nos necessitados da misericórdia do Pai.",
    "Segunda fórmula, 1ª opção": _INTRO_1,
    "Segunda fórmula, 2ª opção": "No início desta celebração eucarística, peçamos a conversão do coração, fonte de reconciliação e comunhão com Deus e com os irmãos e irmãs.",
    "Segunda fórmula, 3ª opção": "De coração contrito e humilde, aproximemo-nos do Deus justo e santo, para que tenha piedade de nós, pecadores.",
    "Terceira fórmula, 1ª opção": _INTRO_1,
    "Terceira fórmula, 2ª opção": "Em Jesus Cristo, o Justo, que intercede por nós e nos reconcilia com o Pai, abramos o nosso espírito ao arrependimento para sermos dignos de nos aproximar da mesa do Senhor.",
    "Terceira fórmula, 3ª opção": "O Senhor disse: “Quem dentre vós estiver sem pecado, atire a primeira pedra”. Reconheçamo-nos todos pecadores e perdoemo-nos mutuamente do fundo do coração.",
}

# Páginas de início das Orações Eucarísticas conferidas no PDF do Missal 2023.
OE_BY_PAGE = {
    "523": "Oração Eucarística I", "536": "Oração Eucarística II",
    "537": "Oração Eucarística II", "545": "Oração Eucarística III",
    "554": "Oração Eucarística IV", "564": "Oração Eucarística V",
    "602": "Oração Eucarística sobre a Reconciliação I",
    "608": "Oração Eucarística sobre a Reconciliação II",
    "639": "Oração Eucarística para Missas com Crianças I",
    "645": "Oração Eucarística para Missas com Crianças II",
    "651": "Oração Eucarística para Missas com Crianças III",
    "614": "Oração Eucarística para Diversas Circunstâncias I — A Igreja a caminho da unidade",
    "620": "Oração Eucarística para Diversas Circunstâncias II — Deus conduz sua Igreja no caminho da salvação",
    "626": "Oração Eucarística para Diversas Circunstâncias III — Jesus, caminho para o Pai",
    "632": "Oração Eucarística para Diversas Circunstâncias IV — Jesus que passa fazendo o bem",
}
# Estas Orações têm prefácio próprio: se o folheto não indicar outro, vale o dela.
# (Nas da Reconciliação ele pode ser trocado por um da Quaresma — Missal, p. 601.)
OE_OWN_PREFACE = {"554", "564", "602", "608", "614", "620", "626", "632", "639", "645", "651"}


def entry_day(entry):
    """Data do registro, tirada do rótulo ("Sexta-feira • 25/12/2026")."""
    m = re.search(r"(\d{2})/(\d{2})/(20\d{2})", str(entry.get("label", "")))
    return date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def calendar_tapes(entry):
    """As cinco fitas do dia montadas só pelo Missal, sem folheto: {número: fita}."""
    day = entry_day(entry)
    return {t["n"]: copy.deepcopy(t) for t in lc.build_entry(day)["tapes"]} if day else {}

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


# Bênçãos Solenes e Orações sobre o povo ocupam as páginas 578–593 do Missal
# Romano 2023; várias celebrações trazem a sua no próprio formulário.
VALID_BLESSING_PAGES = {str(n) for n in range(578, 594)} | {
    str(ref["page"]) for item in lc.TEMPORAL.values()
    for ref in (item.get("blessing"), item.get("povo")) if ref}


def _valid_blessing_page(excerpt):
    """Página da bênção no folheto, aceitando só páginas da seção de Bênçãos.
    Em uma faixa "587-588" usa a primeira; se o OCR trocar um dígito do início
    (ex.: "567-588"), usa a página anterior ao fim da faixa."""
    m = re.search(r"\bp(?:ag)?\.?\s*(\d{3})(?:\s*[-–]\s*(\d{3}))?", excerpt)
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
    # Junta a hifenização de fim de linha ("De-\nfuntos") e normaliza espaços. O
    # travessão que separa as indicações ("A tentação do Senhor -\nMR., p.171")
    # vem depois de um espaço e precisa continuar no texto.
    flat = re.sub(r"(?<=[^\W\d_])-[ \t]*\n\s*", "", text)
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


# Começo da narrativa da instituição em cada Oração Eucarística (conferido no
# Missal): identifica a Oração quando o folheto não imprime a página.
OE_NARRATIVE = (
    ("554", "chegou a hora em que por vos"),
    ("536", "estando para ser entregue"),
    ("564", "na noite em que ia ser entregue, ceando com seus apostolos"),
    ("545", "na noite em que ia ser entregue"),
    ("523", "na vespera de sua paixao"),
)


def _oe_by_text(text):
    """(página da Oração, ou None) pela narrativa impressa no folheto."""
    compact = leaflet_compact(_flat_leaflet_text(text))
    if "nanoitedaultimaceia" in compact:
        return None                       # Diversas Circunstâncias: só pelo título ou página
    return next((page for page, words in OE_NARRATIVE if leaflet_compact(words) in compact), None)


def _oe_by_numeral(plain):
    """Página pelo número do título ("ORAÇÃO EUCARÍSTICA |" = I, "Ill" = III)."""
    for kind, pages in (
        (r"\s*(?:para\s+)?(?:as\s+)?diversas\s+circ[a-z]{4,12}\s*", ("614", "620", "626", "632")),
        (r"\s*sobre\s+a\s+reconcilia[a-z]{2,6}\s*", ("602", "608")),
        (r"\s*", ("523", "536", "545", "554", "564")),
    ):
        m = re.search(r"ora[cç]?[a-z]{0,2}o\s+eu[cg]ar[a-z]{1,4}stica" + kind + r"([ivl|1!]{1,4})(?![a-z0-9])", plain)
        if m:
            roman = re.sub(r"[l|1!]", "i", m.group(1))
            return dict(zip(("i", "ii", "iii", "iv", "v"), pages)).get(roman)
    return None


def _preface_without_page(flat, plain, own=None):
    """Prefácio citado logo depois do título da Oração Eucarística, sem a página."""
    title = re.search(r"ora[cç]?[a-z]{0,2}o\s+eu[cg]ar[a-z]{1,4}stica", plain)
    if not title:
        return None
    m = re.search(r"pref[a-z]{0,2}cio\s*:?\s*", plain[title.start():title.start() + 260])
    if not m:
        return None
    start = title.start() + m.end()
    name = flat[start:start + 95].replace("|", "I")
    name = re.split(r"\.\s|\s[-–—]\s*(?=M\.?\s?R)", name)[0]
    name = re.sub(r"\s*(?:[-–—]+|:)\s*", " — ", name).strip(" .,-—")
    matched = _match_preface("Prefácio " + name)
    if matched:
        return matched[0] + (" — " + matched[2] if matched[2] else ""), matched[1]
    if own:
        # Prefácio próprio do dia escrito de outro jeito ("A Glória de Maria").
        small = {"a", "o", "as", "os", "de", "da", "do", "das", "dos", "e", "na", "no", "proprio"}
        said, real = set(_words(name)) - small, set(_words(own[0])) - small
        if len(said & real) >= min(2, len(real)):
            return own
    return None


def leaflet_oe_prefacio(text, own=None):
    """((prefácio, página[, aviso]) ou None, (Oração Eucarística, página[, aviso]) ou None).

    ``own``: (título, página) do prefácio próprio do dia, se o Missal tiver um."""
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
    if not oe:
        # Página ausente ou com erro de impressão ("II - MR., p.535"): vale o texto
        # da própria Oração ou, na falta dele, o número romano do título.
        special = "diversas circ" in plain or "sobre a reconcilia" in plain
        page = (None if special else _oe_by_text(text)) or _oe_by_numeral(plain)
        if page:
            printed = re.search(r"ora[cç]?[a-z]{0,2}o\s+eu[cg]ar[a-z]{1,4}stica\s*[ivl|1!]{0,4}\s*[-–—]*\s*" + _MR
                                + r"[\s.,;:]*p(?:ag)?\.?\s*(\d{3})\b", plain, re.I)
            oe = (OE_BY_PAGE[page], page) + ((
                "O folheto indica p. " + printed.group(1) + "; no Missal Romano 2023 esta Oração está na p. " + page + ".",)
                if printed else ())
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
        elif folheto_page in lc.PROPER_PREFACE_NAMES:
            pref = ("Prefácio próprio — " + lc.PROPER_PREFACE_NAMES[folheto_page], folheto_page)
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
    if not pref:
        pref = _preface_without_page(flat, plain, own)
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
    # O calendário do site (índice de páginas tirado do próprio Missal) vale para
    # qualquer ano; o cadastro abaixo só tem as datas de 2026.
    day = entry_day(entry)
    if day:
        motor = lc.build_entry(day)
        if motor["celebration"] == celebration and str(motor["tapes"][1]["page"]) == str(page).strip():
            return True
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


# Primeiras palavras de cada Bênção Solene do Missal (p. 578–588): identificam a
# bênção quando o folheto traz o texto sem dizer o número da página.
BLESSING_OPENINGS = (
    ("578", "Advento", "deus onipotente e misericordioso vos santifique"),
    ("579", "Natal", "de infinita bondade, que, pela encarnacao"),
    ("579", "Início do ano", "deus, fonte e origem de toda bencao"),
    ("580", "Epifania do Senhor", "que vos chamou das trevas"),
    ("580", "Paixão do Senhor", "pai de misericordia, que vos deu um exemplo"),
    ("581", "Tempo Pascal", "pela ressurreicao do seu filho unico, vos deu"),
    ("581", "Ascensão do Senhor", "filho unigenito hoje subiu"),
    ("582", "Espírito Santo", "deus, o pai das luzes"),
    ("583", "Tempo Comum I", "ele vos mostre a sua face e se compadeca"),
    ("583", "Tempo Comum II", "a paz de deus, que supera todo entendimento"),
    ("583", "Tempo Comum III", "deus todo-poderoso vos abencoe na sua bondade"),
    ("584", "Tempo Comum IV", "deus de toda consolacao disponha"),
    ("584", "Tempo Comum V", "vos livre sempre de toda adversidade"),
    ("585", "Tempo Comum VI", "vos abencoe com toda bencao celeste"),
    ("585", "Bem-aventurada Virgem Maria", "pelo filho da virgem maria, quis salvar"),
    ("586", "Santos Pedro e Paulo", "que vos deu por fundamento aquela fe"),
    ("586", "Santos Apóstolos", "que vos firmou na fe apostolica"),
    ("587", "Na festa de um Santo", "hoje nos reuniu para celebrar a festa"),
    ("587", "Todos os Santos", "deus, gloria e exultacao dos santos"),
    ("588", "Dedicação de Igreja", "hoje vos reuniu para a dedicacao"),
    ("588", "Celebração pelos Fiéis Defuntos", "na ressurreicao do seu filho deu aos que creem"),
)


def read_blessing(text):
    """Bênção indicada no folheto: None ou {"page": impressa, "text": (página, nome)}.

    Vale para a Bênção Solene e para a Oração sobre o povo (Quaresma). "Bênção
    final" sem página nem convite ("Inclinai-vos para receber a bênção") é a
    bênção simples: não conta."""
    joined = re.sub(r"(?<=[^\W\d_])-[ \t]*\n\s*", "", text)      # "BÊN-\nÇÃO FINAL"
    lines = [norm(line) for line in joined.splitlines() if line.strip()]
    for idx, line in enumerate(lines):
        named = "bencao solene" in line or "oracao sobre o povo" in line
        final = bool(re.search(r"\bbencao final\b", line))
        if not (named or final) or len(line) > 160:
            continue
        excerpt = " ".join(lines[idx:idx+3])
        numbered = re.search(r"\bp(?:ag)?\.?\s*\d{3}\b", excerpt)
        spoken = leaflet_compact(" ".join(lines[idx:idx+14]))
        by_text = next(((page, name) for page, name, words in BLESSING_OPENINGS
                        if leaflet_compact(words) in spoken), None)
        if not (named or numbered or by_text or "inclinaivospararecebera" in spoken):
            continue
        return {"page": _valid_blessing_page(excerpt) if numbered else None, "text": by_text}
    return None


def ato_replacement(text, cal):
    """Linha da Fita 1 quando a Missa não tem Ato Penitencial, ou None.

    - Quarta-feira de Cinzas: o Missal o omite (p. 163).
    - Domingo de Ramos com a bênção dos ramos: omitem-se os Ritos Iniciais (p. 223).
    - Folheto que traz o Rito da Aspersão no lugar dele (ex.: Páscoa de 2026)."""
    rows = [str(r[0]) for r in (cal.get(1) or {}).get("details", [])]
    if lc.ATO_OMITIDO_CINZAS in rows:
        return next(r for r in cal[1]["details"] if str(r[0]) == lc.ATO_OMITIDO_CINZAS)
    n = norm(_flat_leaflet_text(text))
    if "Com procissão ou entrada solene" in rows and re.search(r"bencao dos ramos", n):
        return ["Ato Penitencial — substituído pela bênção dos ramos",
                "Com a procissão ou a entrada solene não se faz: depois dela, reza-se logo a Coleta (pág. 223 a 225)."]
    if re.search(r"rito d[aeo] (?:bencao e )?aspersao d[ae] agua|bencao e aspersao da agua", n):
        return ["Ato Penitencial — substituído pela aspersão da água",
                "Rito da Aspersão da água, no lugar do Ato Penitencial (pág. 1224 a 1227)."]
    return None


def _other_rows(tape, *prefixes):
    """Linhas da fita que continuam valendo com o folheto (ex.: páginas de
    cada Missa do Natal), menos as que começam com os rótulos dados."""
    return [list(r) for r in (tape or {}).get("details", [])
            if isinstance(r, list) and len(r) >= 2 and not str(r[0]).startswith(prefixes)]


def update_entry_verified(entry, text, url):
    """Aplica ao dia o que foi lido no folheto, parte por parte.

    - Parte lida com segurança: entra como oficial.
    - Parte que esta leitura não reconheceu: fica como estava, se já tinha sido
      conferida antes; senão, continua a sugestão do Missal, marcada como tal.
    - Parte que o dia não tem (Tríduo Pascal): segue o Missal, nunca o folheto."""
    snapshot = json.dumps(entry, ensure_ascii=False, sort_keys=True)
    cal = calendar_tapes(entry)
    tapes = {t["n"]: t for t in entry["tapes"]}
    for n, tape in cal.items():
        if absent_part(tape) and tapes[n] != tape:
            tapes[n].clear()
            tapes[n].update(tape)
    absent = {n for n, t in tapes.items() if absent_part(t)}

    saud, ato = leaflet_initial_choices(text)
    own_preface = (cal[3]["title"], cal[3]["page"]) if str((cal.get(3) or {}).get("title", "")).startswith("Prefácio próprio") else None
    pref, oe = leaflet_oe_prefacio(text, own_preface)
    acl = detect_acclamation(text)
    printed = leaflet_mass_pages(text)
    blessing = read_blessing(text)
    replaced_ato = None if ato else ato_replacement(text, cal)

    before = {n for n in entry.get("officialVerifiedParts") or [] if isinstance(n, int)}
    read = {n for n, ok in ((1, saud and (ato or replaced_ato)), (3, pref), (4, oe)) if ok} - absent
    if before - absent and not read:
        print("[folheto] Leitura sem partes reconhecidas; mantendo o que já estava conferido:", url)
        return fill_folheto_gaps(entry)

    def keep(n):
        return n in before and tapes[n].get("verifiedByFolheto")

    # Fita 1 — Ritos Iniciais
    t1 = tapes[1]
    if 1 in absent:
        pass
    elif 1 in read:
        if replaced_ato:
            ato_row = list(replaced_ato)
        else:
            ato_row = ["Ato Penitencial — " + ato, LEAFLET_ATO_OPENINGS[ato]]
            for row in t1.get("details", []):
                # Mantém a transcrição já conferida da mesma fórmula.
                if (isinstance(row, list) and len(row) >= 2
                        and str(row[0]).startswith("Ato Penitencial — " + ato.split(",")[0])
                        and leaflet_compact(str(row[1])).startswith(leaflet_compact(LEAFLET_ATO_OPENINGS[ato]))
                        and " • sugestão" not in str(row[0])):
                    ato_row = [str(row[0]), str(row[1])]
                    break
        t1["details"] = [["Saudação " + saud, LEAFLET_OPENINGS[saud]], ato_row] \
            + _other_rows(cal.get(1), "Saudação", "Ato Penitencial")
        if ato and re.search(r"(substituido\s+pelo|ser\s+feito\s+o)\s+rito\s+d[ae]\s+aspersao", norm(_flat_leaflet_text(text))):
            t1["details"].append(["Se houver aspersão", "O folheto permite trocar o Ato Penitencial pelo Rito da "
                                  "Aspersão da água — pág. 1224 a 1227."])
        t1["verifiedByFolheto"] = True
        t1.pop("notIndicated", None)
        t1.pop("suggestion", None)
    elif not keep(1) and not _keep_as_suggestion(t1):
        t1["details"] = [
            ["Saudação — a conferir", "Não identificada com segurança na leitura do folheto."],
            ["Ato Penitencial — a conferir", "Não identificado com segurança na leitura do folheto."],
        ]
        t1.pop("verifiedByFolheto", None)

    # Fita 2 — Missa do dia. O cabeçalho do folheto traz as páginas do formulário
    # ("Missal Romano, p.170-171"): a primeira precisa ser a página do calendário.
    t2 = tapes[2]
    registered_page = str(t2.get("page", "")).strip()
    options = [int(x) for x in re.findall(r"\d{2,4}", registered_page)]
    same_as_calendar = str((cal.get(2) or {}).get("page")) == registered_page
    masses = _other_rows(cal.get(2), "Formulário") if same_as_calendar else []
    # A primeira página impressa é sempre a das orações (antífona ou coleta), a mesma
    # regra do site: igual em 73 de 73 folhetos de 2025 e 2026. Por isso nenhuma
    # diferença passa em silêncio, nem de uma página só: em 22/12/2026 o site ficou
    # algumas horas com a página do título em 42 santos, e a tolerância que havia aqui
    # ("827 em vez de 826") escondia justamente esse erro.
    own_mass = [int(x) for r in masses if str(r[0]) == "Missa" for x in re.findall(r"\d{2,4}", str(r[1]))]
    hit = next((x for x in options + own_mass if printed and x == printed[0]), None)
    if hit is None and options and detect_missal_page(text) == registered_page:
        hit = options[0]
    span = "" if not printed else str(printed[0]) if printed[0] == printed[1] else f"{printed[0]} a {printed[1]}"
    t2.pop("folhetoPageMismatch", None)
    if hit is not None:
        t2["details"] = masses + [["Formulário", "Página da Missa indicada e conferida no folheto oficial"
                                   + (f" (pág. {span})." if span else ".")]]
        t2["verifiedByFolheto"] = True
        for flag in ("suggestion", "pageUnverified", "folhetoPageNotSpecified"):
            t2.pop(flag, None)
    elif keep(2):
        pass
    elif formulary_page_confirmed_in_missal(entry, registered_page):
        # A página vem do índice do Missal, mesmo que o folheto não a imprima.
        t2["details"] = masses + [["Referência do Missal", (
            "Página" + ("s " if "/" in registered_page else " ") + registered_page
            + (" confirmadas" if "/" in registered_page else " confirmada") + " no índice do Missal Romano CNBB 2023.")]]
        if printed and not (entry_day(entry) and (entry_day(entry).month, entry_day(entry).day) == (12, 24)):
            # Folheto e calendário discordam: mostra os dois e avisa no GitHub.
            t2["details"].append(["Atenção", f"O folheto imprime a pág. {span} para esta Missa. Conferir antes da celebração."])
            t2["folhetoPageMismatch"] = span
        for flag in ("verifiedByFolheto", "pageUnverified", "suggestion"):
            t2.pop(flag, None)
        t2["folhetoPageNotSpecified"] = True
    else:
        t2["details"] = [["Página", "A página da Missa ainda não foi confirmada nem no "
                          "índice do Missal nem na leitura do folheto. Conferir."]]
        t2.pop("verifiedByFolheto", None)
        t2.pop("folhetoPageNotSpecified", None)
        t2["pageUnverified"] = True
        t2["suggestion"] = True

    # Fita 3 — Prefácio
    t3 = tapes[3]
    if 3 in absent:
        pass
    elif pref:
        t3["title"], t3["page"] = pref[0], pref[1]
        t3["details"] = [["Indicação", "Prefácio indicado no folheto oficial"]]
        if len(pref) > 2 and pref[2]:
            t3["details"].append(["Atenção", pref[2]])
        t3["verifiedByFolheto"] = True
        for flag in ("notIndicated", "suggestion", "fromMissal"):
            t3.pop(flag, None)
    elif not keep(3) and not _keep_as_suggestion(t3):
        t3.update({
            "title": "Prefácio — não identificado no folheto", "page": "—",
            "notIndicated": True,
            "details": [["Indicação", "Prefácio não identificado com segurança no PDF."]],
        })
        t3.pop("verifiedByFolheto", None)

    # Fita 4 — Oração Eucarística e aclamação
    t4 = tapes[4]
    if 4 in absent:
        pass
    elif oe:
        t4["title"], t4["page"] = oe[0], oe[1]
        if oe[1] == "564":
            acl = "Tudo isto é mistério da fé!"      # a única da Oração Eucarística V (p. 566)
        if acl:
            response = response_for_acclamation(acl)
            t4["details"] = [["Aclamação", acl]] + ([["Resposta", response]] if response else [])
        elif not (keep(4) and any(str(r[0]) == "Aclamação" for r in t4.get("details", []))):
            # O folheto traz a Oração, mas não a aclamação: só ela fica como sugestão.
            t4["details"] = [["Aclamação", "Mistério da fé! • sugestão"],
                             ["Resposta", response_for_acclamation("Mistério da fé!")]]
        t4["details"] = [r for r in t4["details"] if str(r[0]) != "Atenção"]
        if len(oe) > 2 and oe[2]:
            t4["details"].append(["Atenção", oe[2]])
        t4["verifiedByFolheto"] = True
        t4.pop("notIndicated", None)
        t4.pop("suggestion", None)
    elif not keep(4) and not _keep_as_suggestion(t4):
        t4.update({
            "title": "Oração Eucarística — não identificada no folheto",
            "page": "—", "notIndicated": True,
            "details": [["Indicação", "Oração Eucarística não identificada com segurança no PDF."]],
        })
        t4.pop("verifiedByFolheto", None)

    # Fita 5 — Bênção Solene ou Oração sobre o povo. Se o folheto a cita, a
    # indicação é oficial; sem número impresso, vale a página que o formulário do
    # dia traz no Missal ou, na falta dela, a da bênção pelo texto.
    t5 = tapes[5]
    own = cal.get(5) or {}
    if 5 in absent:
        pass
    elif blessing:
        by_text = blessing["text"]
        page = blessing["page"] or (own.get("page") if own.get("fromMissal") else None) \
            or (by_text and by_text[0]) or own.get("page") or t5.get("page")
        title = lc.blessing_title(page, entry_day(entry)) if cal else "Bênção Solene — conforme o folheto"
        if by_text and by_text[0] == page:
            title = "Bênção Solene — " + by_text[1]
        what = "Oração sobre o povo" if "sobre o povo" in title else "Bênção Solene"
        t5.update({"page": page, "title": title, "verifiedByFolheto": True,
                   "details": [["Indicação", what + " indicada no folheto oficial."]]})
        for flag in ("pageSuggestion", "suggestion", "notIndicated", "fromMissal"):
            t5.pop(flag, None)
        if page == "133":                 # Natal: cada Missa traz a mesma bênção no fim do seu formulário
            t5["details"].append(["Missas da Noite e da Aurora", "A mesma bênção está nas págs. 129 e 131."])
        if not blessing["page"]:
            t5["details"].append(["Página", "O folheto não imprime o número; esta é a página do Missal para esta bênção."
                                  if by_text or own.get("fromMissal") else
                                  "O folheto não imprime o número; página sugerida pelo tempo litúrgico."])
            if not (by_text or own.get("fromMissal")):
                t5["pageSuggestion"] = True
    elif not keep(5):
        # O folheto pode omitir a bênção, mas a Fita 5 continua: fica a do Missal, como sugestão.
        if own:
            t5["page"], t5["title"] = own["page"], own["title"]
        t5.update({"suggestion": True, "details": [
            ["Indicação", "O folheto não indica bênção solene específica."],
            ["Sugestão", ("Bênção indicada pelo próprio Missal para este dia; uso facultativo." if own.get("fromMissal")
                          else "Bênção sugerida pelo tempo litúrgico ou pela celebração; uso facultativo.")]]})
        for flag in ("verifiedByFolheto", "pageSuggestion", "notIndicated"):
            t5.pop(flag, None)

    verified = sorted(n for n, t in tapes.items() if t.get("verifiedByFolheto"))
    entry["officialVerifiedParts"] = verified
    formulary_known = 2 in verified or (
        bool(t2.get("folhetoPageNotSpecified")) and formulary_page_confirmed_in_missal(entry, t2.get("page")))
    entry["officialLeafletApplied"] = leaflet_required_parts(entry) <= set(verified) and formulary_known
    entry["ritesPendingOfficial"] = 1 not in absent and not t1.get("verifiedByFolheto", False)
    entry["source"] = "Folheto oficial O Povo de Deus • Arquidiocese de Brasília"
    entry["folhetoUrl"] = url
    fill_folheto_gaps(entry)
    return json.dumps(entry, ensure_ascii=False, sort_keys=True) != snapshot


def christmas_eve_merge(entry, url):
    """24/12: o dia tem a Missa da manhã (Advento) e, à tarde/noite, a do Natal.

    O folheto traz só uma delas: quase sempre a Missa da Noite de Natal
    ("NATAL Noite", pág. 128, e não a da Vigília, pág. 126); quando 24/12 cai no
    domingo, a do 4º Domingo do Advento. Sem este ajuste, o prefácio e a bênção
    do folheto apagavam os da outra Missa. Aqui o dia continua mostrando as duas
    lado a lado, e a que tem folheto segue o folheto."""
    day = entry_day(entry)
    if not day or (day.month, day.day) != (12, 24):
        return False
    name = norm(unquote(url).rsplit("/", 1)[-1])
    natal, vigil = "natal" in name, "vigilia" in name
    if not natal and day.weekday() != 6:
        return False
    night = natal and not vigil
    tapes = {t.get("n"): t for t in entry.get("tapes", [])}
    t2, t3, t4, t5 = tapes[2], tapes[3], tapes[4], tapes[5]
    before = json.dumps(entry, ensure_ascii=False, sort_keys=True)
    when = "Noite de Natal" if night else "Vigília do Natal"

    def has(tape, label):
        return any(isinstance(r, list) and r and str(r[0]) == label for r in tape.get("details", []))

    if night:
        morning = str(t2.get("page", "")).split("/")[0].strip()
        t2.update({"page": f"{morning} / 128", "title": "24 de dezembro — manhã / Noite de Natal",
                   "verifiedByFolheto": True, "details": [
                       ["Manhã", f"Missa do dia 24 de dezembro — pág. {morning}"],
                       [when, "Missa da Noite — pág. 128 (a do folheto deste dia)"],
                       ["Vigília do Natal", "Se à tarde for celebrada a Missa da Vigília: pág. 126"]]})
        for flag in ("folhetoPageNotSpecified", "folhetoPageMismatch", "pageUnverified", "suggestion"):
            t2.pop(flag, None)
        entry["officialVerifiedParts"] = sorted({2, *(entry.get("officialVerifiedParts") or [])})
    # Título e observação dizem a mesma coisa que as páginas: com o folheto da
    # Noite, "Vigília do Natal" ao lado da pág. 128 levaria à Missa errada.
    motor = lc.build_entry(day)
    if night:
        entry["celebration"] = motor["celebration"].replace("Vigília do Natal", "Noite de Natal")
        entry["liturgicalNote"] = motor["liturgicalNote"].replace(
            "Tarde/noite: Vigília de Natal, cor branca.",
            "Noite: Missa da Noite de Natal, a do folheto, cor branca. "
            "Se à tarde for celebrada a Missa da Vigília: pág. 126.")
    else:
        entry["celebration"], entry["liturgicalNote"] = motor["celebration"], motor["liturgicalNote"]
    if "/" not in str(t3.get("page", "")):
        read = [str(t3.get("title", "")).strip(), str(t3.get("page", "")).strip()]
        morning = ["Prefácio do Advento II", "453"] if natal else read
        evening = read if natal else ["Prefácio do Natal do Senhor I", "455"]
        mark = " (indicado no folheto)" if t3.get("verifiedByFolheto") else " (sugestão)"
        t3["page"] = f"{morning[1]} / {evening[1]}"
        t3["title"] = f"{morning[0]} / {evening[0]}"
        t3["details"] = [["Manhã", f"{morning[0]} — pág. {morning[1]}" + ("" if natal else mark)],
                         [when, f"{evening[0]} — pág. {evening[1]}" + (mark if natal else "")],
                         ["Uso", "Escolher conforme a Missa celebrada."]]
    # Bênção: a da Missa da Noite está no fim do próprio formulário (pág. 129); é
    # a mesma da pág. 579, que serve para a Vigília.
    pages = "578 / 129" if night else "578 / 579"
    if str(t5.get("page", "")).strip() != pages or not has(t5, when):
        read = t5.get("verifiedByFolheto")
        said = "(o folheto indica a bênção solene)"
        t5.update({"page": pages, "title": "Bênção Solene — Advento / Natal", "details": [
            ["Manhã", "Bênção do Advento — pág. 578 " + (said if read and not natal else "(sugestão)")],
            [when, "Bênção solene do Natal — pág. " + ("129, no fim da Missa da Noite; a mesma da pág. 579 " if night else "579 ")
             + (said if read and natal else "(sugestão)")]]})
        t5.pop("pageSuggestion", None)
    other = "Manhã" if natal else when
    if t4.get("verifiedByFolheto") and not has(t4, other):
        t4.setdefault("details", []).append(
            [other, ("Na Missa da manhã" if natal else "Na Missa da Vigília do Natal")
             + ", a Oração Eucarística é de livre escolha (sugestão: III, pág. 545)."])
    if json.dumps(entry, ensure_ascii=False, sort_keys=True) == before:
        return False
    entry["quick"] = quick_from_tapes(entry["tapes"])
    return True


def update_entry(entry, text, url):
    """Aplicação segura, incluindo quando o PDF não traz todas as indicações.

    (A versão antiga, sem verificação, foi removida em 22/12/2026: não era usada.)"""
    changed = update_entry_verified(entry, text, url)
    if christmas_eve_merge(entry, url):
        changed = True
    return changed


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
    # OCR consome recursos: só relê folhetos de datas próximas.
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    def nearby(key):
        return -14 <= (date.fromisoformat(key) - today).days <= 35

    # Só o arquivo mais novo de cada data (a Arquidiocese reenvia folhetos
    # corrigidos) e só o da Missa do dia.
    chosen = []
    for url in newest_leaflets(pdfs):
        kind = leaflet_kind(url, date.fromisoformat(leaflet_date_from_filename(url)))
        if kind == "dia" or (kind == "natal" and date.fromisoformat(leaflet_date_from_filename(url)).weekday() != 6):
            chosen.append(url)
        elif nearby(leaflet_date_from_filename(url)):
            print(f"[folheto] não é o da Missa do dia ({kind}); ignorado: {url}")
    replaced = {(leaflet_date_from_filename(u), leaflet_variant(u)): u for u in chosen}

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
        if entry.get("ritesPendingOfficial") and nearby(key):
            known_url = (entry.get("folhetoDesktopUrl") or entry.get("folhetoUrl")
                         or entry.get("folhetoMobileUrl"))
            if not known_url or known_url in chosen or (key, leaflet_variant(known_url)) in replaced:
                continue                  # será lido logo abaixo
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

    for url in chosen:
        if url in seen:
            continue
        seen.add(url)
        filename_key = leaflet_date_from_filename(url)
        if not filename_key or filename_key not in data:
            continue
        if only and filename_key not in only:
            continue
        if not nearby(filename_key):
            continue
        try:
            entry = data[filename_key]
            if leaflet_variant(url) == "mobile" and entry.get("folhetoDesktopUrl") and leaflet_complete(entry):
                # O PDF de impressão já confirmou tudo: a versão de celular entra
                # só como link, sem gastar tempo lendo 15 páginas de novo.
                print("[folheto] versão de celular só como link; o PDF de impressão já confirmou o dia:", filename_key)
                if entry.get("folhetoMobileUrl") != url:
                    entry["folhetoMobileUrl"] = url
                    changed_any = True
                if date.fromisoformat(filename_key).weekday() == 6:
                    discovered_leaflets.setdefault(filename_key, {})["mobile"] = url
                continue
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
