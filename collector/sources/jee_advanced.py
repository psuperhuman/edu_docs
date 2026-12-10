import re
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from collector.config import JEE_ADV_DIR, JEE_KEYS_DIR
from collector.http_client import PoliteHTTPClient
from collector.pdf_utils import inspect_pdf

ARCHIVE_URL = "https://jeeadv.ac.in/archive.html"
SUPPLEMENTAL_2026_KEYS = [
    {
        "year": 2026,
        "paper": "Paper 1",
        "language": "English",
        "document_type": "FINAL_ANSWER_KEY",
        "url": "https://jeeadv.ac.in/documents/p1_solutions_final.pdf",
        "filename": "JEE_Advanced_2026_Paper-1_Final-Answer-Key.pdf",
    },
    {
        "year": 2026,
        "paper": "Paper 2",
        "language": "English",
        "document_type": "FINAL_ANSWER_KEY",
        "url": "https://jeeadv.ac.in/documents/p2_solutions_final.pdf",
        "filename": "JEE_Advanced_2026_Paper-2_Final-Answer-Key.pdf",
    },
    {
        "year": 2026,
        "paper": "Paper 1",
        "language": "English",
        "document_type": "PROVISIONAL_ANSWER_KEY",
        "url": "https://jeeadv.ac.in/documents/p1_provisional_keys.pdf",
        "filename": "JEE_Advanced_2026_Paper-1_Provisional-Answer-Key.pdf",
    },
    {
        "year": 2026,
        "paper": "Paper 2",
        "language": "English",
        "document_type": "PROVISIONAL_ANSWER_KEY",
        "url": "https://jeeadv.ac.in/documents/p2_provisional_keys.pdf",
        "filename": "JEE_Advanced_2026_Paper-2_Provisional-Answer-Key.pdf",
    },
]


def discover_jee_advanced_docs(client: PoliteHTTPClient) -> list[dict]:
    resp = client.get(ARCHIVE_URL)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    docs = []
    seen_urls = set()

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if ".pdf" not in href.lower():
            continue
        full_url = urljoin(ARCHIVE_URL, href)
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        fname = Path(href).name
        m_qp = re.match(r"(\d{4})_([12])(?:_(English|Hindi))?\.pdf$", fname, re.I)
        m_aat = re.match(r"AAT-(\d{4})\.pdf$", fname, re.I)
        if m_qp:
            year = int(m_qp.group(1))
            paper_num = int(m_qp.group(2))
            lang = m_qp.group(3).capitalize() if m_qp.group(3) else "Bilingual"
            doc_type = "QUESTION_PAPER"
            exam_hist = "IIT-JEE" if year <= 2012 else "JEE_ADVANCED"
            out_name = f"JEE_Advanced_{year}_Paper-{paper_num}_{lang}.pdf"
            dest = JEE_ADV_DIR / str(year) / out_name
            paper_label = f"Paper {paper_num}"
        elif m_aat:
            year = int(m_aat.group(1))
            lang = "English"
            doc_type = "AAT_QUESTION_PAPER"
            exam_hist = "JEE_ADVANCED"
            out_name = f"JEE_Advanced_{year}_AAT.pdf"
            dest = JEE_ADV_DIR / str(year) / out_name
            paper_label = "AAT"
        else:
            continue

        docs.append({
            "exam": "JEE_ADVANCED",
            "historical_exam_name": exam_hist,
            "year": year,
            "session": None,
            "shift": None,
            "paper": paper_label,
            "subject": "Physics, Chemistry, Mathematics" if paper_label != "AAT" else "Architecture Aptitude",
            "language": lang,
            "document_type": doc_type,
            "source_level": "LEVEL_1",
            "source_name": "JEE Advanced Official Archive (jeeadv.ac.in)",
            "source_url": full_url,
            "original_filename": fname,
            "local_path": dest,
            "permissions_status": "PUBLIC_OFFICIAL_REFERENCE",
        })

    # Add 2026 official answer key endpoints if live
    for item in SUPPLEMENTAL_2026_KEYS:
        docs.append({
            "exam": "JEE_ADVANCED",
            "historical_exam_name": "JEE_ADVANCED",
            "year": item["year"],
            "session": None,
            "shift": None,
            "paper": item["paper"],
            "subject": "Physics, Chemistry, Mathematics",
            "language": item["language"],
            "document_type": item["document_type"],
            "source_level": "LEVEL_1",
            "source_name": "JEE Advanced Official Portal (jeeadv.ac.in)",
            "source_url": item["url"],
            "original_filename": Path(item["url"]).name,
            "local_path": JEE_KEYS_DIR / "JEE_ADVANCED" / str(item["year"]) / item["filename"],
            "permissions_status": "PUBLIC_OFFICIAL_REFERENCE",
        })

    return docs


def collect_jee_advanced(client: PoliteHTTPClient, limit: int | None = None, years_filter: set[int] | None = None) -> list[dict]:
    docs = discover_jee_advanced_docs(client)
    if years_filter:
        docs = [d for d in docs if d["year"] in years_filter]
    if limit is not None:
        docs = docs[:limit]

    results = []
    for d in docs:
        dest: Path = d["local_path"]
        dl = client.download_file(d["source_url"], dest)
        record = dict(d)
        record["local_path"] = str(dest.relative_to(dest.parents[3])) if "EDUCATION_DATA" in str(dest) else str(dest)
        record["local_abs_path"] = str(dest)
        record["checksum_sha256"] = dl.get("sha256", "")
        record["file_size_bytes"] = dl.get("bytes", 0)
        record["http_status"] = dl.get("http_status")

        if dl["status"] in ("DOWNLOADED", "SKIPPED_EXISTS"):
            qa = inspect_pdf(dest)
            record["pdf_valid"] = qa.get("valid", False)
            record["page_count"] = qa.get("page_count", 0)
            record["text_extractable"] = qa.get("text_extractable", False)
            record["ocr_required"] = qa.get("ocr_required", False)
            record["pdf_title"] = qa.get("pdf_title", "")
            record["pdf_creation_date"] = qa.get("pdf_creation_date", "")
            record["download_status"] = "VERIFIED" if qa.get("valid") else "CORRUPTED"
            record["qa_error"] = qa.get("error")
        else:
            record["pdf_valid"] = False
            record["page_count"] = 0
            record["text_extractable"] = False
            record["ocr_required"] = False
            record["pdf_title"] = ""
            record["pdf_creation_date"] = ""
            record["download_status"] = "UNAVAILABLE" if dl.get("http_status") == 404 else "MISSING"
            record["qa_error"] = dl.get("error")
        results.append(record)
    return results
