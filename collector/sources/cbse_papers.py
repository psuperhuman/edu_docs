import re
import zipfile
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from collector.config import CBSE_DIR
from collector.http_client import PoliteHTTPClient
from collector.pdf_utils import inspect_pdf

CBSE_QP_URL = "https://www.cbse.gov.in/cbsenew/question-paper.html"
CBSE_SQP_ARCHIVE_URL = "https://cbseacademic.nic.in/sqp_archive.html"

CORE_SUBJECT_TOKENS = [
    "physics", "chemistry", "math", "science", "biology", "computer_science",
    "computer science", "english_core", "english core", "englishl", "englishcomm",
    "socialscience", "social_science", "applied_math", "appliedmath",
]


def is_core_subject(text_or_url: str) -> bool:
    low = text_or_url.lower()
    if any(bad in low for bad in ["home_science", "homescience", "political", "physical_education", "music", "dance"]):
        return False
    return any(tok in low for tok in CORE_SUBJECT_TOKENS)


def infer_subject(name: str) -> str:
    low = name.lower()
    if "physics" in low:
        return "Physics"
    if "chemistry" in low:
        return "Chemistry"
    if "applied" in low and "math" in low:
        return "Applied Mathematics"
    if "math" in low:
        return "Mathematics"
    if "biology" in low:
        return "Biology"
    if "computer" in low or low.startswith("cs_"):
        return "Computer Science"
    if "social" in low:
        return "Social Science"
    if "science" in low:
        return "Science"
    if "english" in low:
        return "English"
    return "Other"


def discover_cbse_board_qps(client: PoliteHTTPClient) -> list[dict]:
    resp = client.get(CBSE_QP_URL)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    docs = []
    seen = set()

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if "question-paper/" not in href.lower():
            continue
        url = urljoin(CBSE_QP_URL, href)
        if url in seen or not is_core_subject(url):
            continue
        seen.add(url)

        m = re.search(r"question-paper/(\d{4}(?:-COMPTT)?)/(X|XII)/([^/]+)$", url, re.I)
        if not m:
            continue
        year_tag, cls_roman, fname = m.group(1), m.group(2).upper(), m.group(3)
        year_num = int(year_tag[:4])
        is_comptt = "COMPTT" in year_tag.upper()
        cls_dir = "CLASS_10" if cls_roman == "X" else "CLASS_12"
        subj = infer_subject(fname)
        dest = CBSE_DIR / cls_dir / str(year_num) / ("COMPARTMENT" if is_comptt else "MAIN") / fname
        docs.append({
            "exam": f"CBSE_{cls_dir}",
            "historical_exam_name": f"CBSE Class {cls_roman} {'Compartment' if is_comptt else 'Board'} Exam",
            "year": year_num,
            "session": "Compartment" if is_comptt else "Main",
            "shift": None,
            "paper": f"Class {cls_roman}",
            "subject": subj,
            "language": "English",
            "document_type": "BOARD_QUESTION_PAPER_BUNDLE" if fname.lower().endswith(".zip") else "BOARD_QUESTION_PAPER",
            "source_level": "LEVEL_1",
            "source_name": "CBSE Official Portal (cbse.gov.in)",
            "source_url": url,
            "original_filename": fname,
            "local_path": dest,
            "permissions_status": "PUBLIC_OFFICIAL_REFERENCE",
        })
    return docs


def discover_cbse_sqps(client: PoliteHTTPClient) -> list[dict]:
    resp = client.get(CBSE_SQP_ARCHIVE_URL)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    subpages = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if "SQP_CLASS" in href.upper() and href.lower().endswith(".html"):
            subpages.append(urljoin(CBSE_SQP_ARCHIVE_URL, href))

    docs = []
    seen = set()
    for sp in sorted(set(subpages)):
        m_sp = re.search(r"SQP_(CLASSX(?:II)?)_(\d{4})[-_](\d{2,4})", sp, re.I)
        if not m_sp:
            continue
        cls_raw, y1 = m_sp.group(1).upper(), int(m_sp.group(2))
        cls_label = "CLASS_12" if "XII" in cls_raw else "CLASS_10"
        cls_roman = "XII" if "XII" in cls_raw else "X"
        try:
            r = client.get(sp)
            if r.status_code != 200:
                continue
        except Exception:
            continue
        s = BeautifulSoup(r.text, "lxml")
        for a in s.find_all("a", href=True):
            href = a["href"].strip()
            if ".pdf" not in href.lower():
                continue
            url = urljoin(sp, href)
            if url in seen or not is_core_subject(url):
                continue
            seen.add(url)
            fname = Path(href).name
            is_ms = bool(re.search(r"(?:^|[-_\s])ms(?:[-_\s\.]|$)|marking", fname, re.I))
            dtype = "MARKING_SCHEME" if is_ms else "SAMPLE_PAPER"
            base_dir = CBSE_DIR / ("MARKING_SCHEMES" if is_ms else "SAMPLE_PAPERS") / cls_label / str(y1)
            docs.append({
                "exam": f"CBSE_{cls_label}",
                "historical_exam_name": f"CBSE Class {cls_roman} {'Marking Scheme' if is_ms else 'Sample Paper'} {y1}-{y1+1}",
                "year": y1,
                "session": f"{y1}-{str(y1+1)[-2:]}",
                "shift": None,
                "paper": f"Class {cls_roman}",
                "subject": infer_subject(fname),
                "language": "English",
                "document_type": dtype,
                "source_level": "LEVEL_1",
                "source_name": "CBSE Academic Unit (cbseacademic.nic.in)",
                "source_url": url,
                "original_filename": fname,
                "local_path": base_dir / fname,
                "permissions_status": "PUBLIC_OFFICIAL_REFERENCE",
            })
    return docs


def collect_cbse(client: PoliteHTTPClient, limit_qps: int | None = None, limit_sqps: int | None = None) -> list[dict]:
    qps = discover_cbse_board_qps(client)
    sqps = discover_cbse_sqps(client)
    if limit_qps is not None:
        qps = qps[:limit_qps]
    if limit_sqps is not None:
        sqps = sqps[:limit_sqps]

    results = []
    for d in qps + sqps:
        dest: Path = d["local_path"]
        dl = client.download_file(d["source_url"], dest)
        rec = dict(d)
        rec["local_path"] = str(dest)
        rec["local_abs_path"] = str(dest)
        rec["checksum_sha256"] = dl.get("sha256", "")
        rec["file_size_bytes"] = dl.get("bytes", 0)
        rec["http_status"] = dl.get("http_status")

        if dl["status"] in ("DOWNLOADED", "SKIPPED_EXISTS"):
            if dest.suffix.lower() == ".zip":
                extract_dir = dest.parent / dest.stem
                extract_dir.mkdir(parents=True, exist_ok=True)
                extracted_pdfs = []
                try:
                    with zipfile.ZipFile(dest, "r") as zf:
                        zf.extractall(extract_dir)
                    extracted_pdfs = list(extract_dir.rglob("*.pdf"))
                    rec["pdf_valid"] = len(extracted_pdfs) > 0
                    rec["page_count"] = len(extracted_pdfs)
                    rec["text_extractable"] = True
                    rec["ocr_required"] = False
                    rec["pdf_title"] = f"ZIP Archive ({len(extracted_pdfs)} PDFs)"
                    rec["pdf_creation_date"] = ""
                    rec["download_status"] = "VERIFIED" if extracted_pdfs else "CORRUPTED"
                    rec["qa_error"] = None if extracted_pdfs else "No PDFs inside ZIP"
                except Exception as e:
                    rec["pdf_valid"] = False
                    rec["page_count"] = 0
                    rec["text_extractable"] = False
                    rec["ocr_required"] = False
                    rec["pdf_title"] = ""
                    rec["pdf_creation_date"] = ""
                    rec["download_status"] = "CORRUPTED"
                    rec["qa_error"] = str(e)
            else:
                qa = inspect_pdf(dest)
                rec["pdf_valid"] = qa.get("valid", False)
                rec["page_count"] = qa.get("page_count", 0)
                rec["text_extractable"] = qa.get("text_extractable", False)
                rec["ocr_required"] = qa.get("ocr_required", False)
                rec["pdf_title"] = qa.get("pdf_title", "")
                rec["pdf_creation_date"] = qa.get("pdf_creation_date", "")
                rec["download_status"] = "VERIFIED" if qa.get("valid") else "CORRUPTED"
                rec["qa_error"] = qa.get("error")
        else:
            rec["pdf_valid"] = False
            rec["page_count"] = 0
            rec["text_extractable"] = False
            rec["ocr_required"] = False
            rec["pdf_title"] = ""
            rec["pdf_creation_date"] = ""
            rec["download_status"] = "UNAVAILABLE" if dl.get("http_status") == 404 else "MISSING"
            rec["qa_error"] = dl.get("error")
        results.append(rec)
    return results
