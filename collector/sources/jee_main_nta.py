import re
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from collector.config import JEE_KEYS_DIR, JEE_MAIN_DIR
from collector.http_client import PoliteHTTPClient
from collector.pdf_utils import inspect_pdf

JEEMAIN_PORTAL = "https://jeemain.nta.nic.in/"

# Known live official NTA Final Answer Key & Question Paper endpoints verified on jeemain.nta.nic.in / nta.ac.in
VERIFIED_NTA_HISTORICAL_KEYS = [
    # 2026
    ("2026", "Session-General", "Paper 2", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main) - 2026 Paper-II", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2026/05/20260504722672757.pdf"),
    ("2026", "Session 2", "Paper 1", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main) - 2026 Session-II", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2026/04/20260420409057044.pdf"),
    ("2026", "Session 1", "Paper 1", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main) - 2026 Session-I Paper 1", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2026/02/202602231290909219.pdf"),
    ("2026", "Session 1", "Paper 1", "FINAL_ANSWER_KEY", "Final Answer Keys of JEE(Main)-2026 Session-I Paper 1 (Feb 16)", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2026/02/20260216459398513.pdf"),
    # 2025
    ("2025", "Session 2", "Paper 2", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main)-2025 Session-2 Paper-II", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2025/05/2025052254.pdf"),
    ("2025", "Session 2", "Paper 1", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main) 2025 Session-2 Paper-1", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2025/04/2025041892.pdf"),
    ("2025", "Session 1", "Paper 2", "FINAL_ANSWER_KEY", "Final Answer Key for JEE(Main)-2025 Session-1 Paper 2", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2025/02/2025022236.pdf"),
    ("2025", "Session 1", "Paper 1", "FINAL_ANSWER_KEY", "JEE(Main) 2025 Session-1 Final Answer Key Paper 1", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2025/02/2025021039.pdf"),
    # 2024
    ("2024", "Session 2", "Paper 2", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main) 2024 Session-2 Paper 2", "https://nta.ac.in/Download/Notice/Notice_20240424132602.pdf"),
    ("2024", "Session 2", "Paper 1", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main) 2024 Session-2 Paper 1", "https://nta.ac.in/Download/Notice/Notice_20240422121837.pdf"),
    ("2024", "Session 1", "Paper 2", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main) 2024 Session-1 Paper 2", "https://nta.ac.in/Download/Notice/Notice_20240304205411.pdf"),
    ("2024", "Session 1", "Paper 1", "FINAL_ANSWER_KEY", "Final Answer Keys for JEE(Main) 2024 Session-1 Paper 1", "https://nta.ac.in/Download/Notice/Notice_20240212120843.pdf"),
    # 2023
    ("2023", "Session 1", "Paper 2", "FINAL_ANSWER_KEY", "Answer Key of JEE(Main) Session-1 2023 Paper-2", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2023/02/2023022713.pdf"),
    ("2023", "Session 1", "Paper 1", "FINAL_ANSWER_KEY", "JEE MAIN 2023 Final Answer Keys Paper 1", "https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2023/02/2023020697.pdf"),
    # 2022
    ("2022", "Session 2", "Paper 1", "FINAL_ANSWER_KEY", "JEE(Main) 2022 Session 2 Final Answer Key", "https://nta.ac.in/Download/Notice/Notice_20220807072316.pdf"),
    ("2022", "Session 1", "Paper 1", "FINAL_ANSWER_KEY", "JEE(Main) 2022 Session 1 Provisional Final Answer Key", "https://nta.ac.in/Download/Notice/Notice_20220706175655.pdf"),
    # 2021
    ("2021", "Session 4", "Paper 2", "FINAL_ANSWER_KEY", "JEE(Main) 2021 Session 4 Paper 2 Final Answer Key", "https://nta.ac.in/Download/Notice/Notice_20211005234236.pdf"),
    ("2021", "Session 4", "Paper 1", "FINAL_ANSWER_KEY", "JEE(Main) 2021 Session 4 Paper 1 Final Answer Key", "https://nta.ac.in/Download/Notice/Notice_20210915141450.pdf"),
    ("2021", "Session 3", "Paper 1", "FINAL_ANSWER_KEY", "JEE(Main) 2021 Session 3 Paper 1 Final Answer Key", "https://nta.ac.in/Download/Notice/Notice_20210806221131.pdf"),
    ("2021", "Session 2", "Paper 1", "FINAL_ANSWER_KEY", "JEE(Main) MAR-2021 Final Answer Key Paper 1", "https://nta.ac.in/Download/Notice/Notice_20210324193450.pdf"),
    ("2021", "Session 1", "Paper 1", "FINAL_ANSWER_KEY", "JEE(Main) FEB-2021 Final Answer Key Paper 1", "https://nta.ac.in/Download/Notice/Notice_20210307224455.pdf"),
    # 2019
    ("2019", "Session April", "Paper 1", "FINAL_ANSWER_KEY", "JEE-Main April 2019 Final Answer Key", "https://nta.ac.in/Download/Notice/20190429154957.pdf"),
]


def parse_shift_title(text: str) -> dict:
    # e.g. "B Tech 2nd Apr 2026 Shift 1"
    m = re.search(r"(\d+)(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})\s+Shift\s*(\d+)", text, re.I)
    if not m:
        return {"year": None, "date_label": None, "shift": None}
    day, mon, yr, sh = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
    return {"year": yr, "date_label": f"{day}_{mon}_{yr}", "shift": f"Shift {sh}"}


def discover_jee_main_official(client: PoliteHTTPClient) -> list[dict]:
    docs = []
    seen_urls = set()

    # 1. Crawl jeemain.nta.nic.in live pages for official Question Papers & notices
    pages = [
        JEEMAIN_PORTAL,
        "https://jeemain.nta.nic.in/question-papers-2025/",
        "https://jeemain.nta.nic.in/2026-archive/",
        "https://jeemain.nta.nic.in/document-category/2025-public-notices/",
    ]
    for page_url in pages:
        try:
            r = client.get(page_url)
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "lxml")
            for a in soup.find_all("a", href=True):
                href = urljoin(page_url, a["href"].strip())
                if ".pdf" not in href.lower() or href in seen_urls:
                    continue
                txt = " ".join(a.get_text(" ", strip=True).split())
                low = txt.lower()
                if "b tech" in low and "shift" in low:
                    seen_urls.add(href)
                    meta = parse_shift_title(txt)
                    yr = meta["year"] or 2026
                    fname = f"JEE_Main_{yr}_Session-2_{meta['date_label']}_{meta['shift'].replace(' ', '-')}_Paper-1.pdf"
                    docs.append({
                        "exam": "JEE_MAIN",
                        "historical_exam_name": "JEE_MAIN_NTA",
                        "year": yr,
                        "session": "Session 2",
                        "shift": meta["shift"],
                        "paper": "Paper 1",
                        "subject": "Physics, Chemistry, Mathematics",
                        "language": "English",
                        "document_type": "QUESTION_PAPER",
                        "source_level": "LEVEL_1",
                        "source_name": "NTA JEE Main Official Portal (jeemain.nta.nic.in)",
                        "source_url": href,
                        "original_filename": Path(href).name,
                        "local_path": JEE_MAIN_DIR / str(yr) / fname,
                        "permissions_status": "PERMITTED_WITH_ATTRIBUTION",
                    })
        except Exception:
            continue

    # 2. Add verified official NTA Final Answer Keys across 2019-2026
    for yr_s, session, paper, dtype, title, url in VERIFIED_NTA_HISTORICAL_KEYS:
        if url in seen_urls:
            continue
        seen_urls.add(url)
        yr = int(yr_s)
        safe_sess = re.sub(r"[^A-Za-z0-9_-]+", "-", session)
        safe_pap = paper.replace(" ", "-")
        fname = f"JEE_Main_{yr}_{safe_sess}_{safe_pap}_{dtype}_{Path(url).name}"
        docs.append({
            "exam": "JEE_MAIN",
            "historical_exam_name": "JEE_MAIN_NTA",
            "year": yr,
            "session": session,
            "shift": None,
            "paper": paper,
            "subject": "Physics, Chemistry, Mathematics" if paper == "Paper 1" else "B.Arch / B.Planning",
            "language": "English",
            "document_type": dtype,
            "source_level": "LEVEL_1",
            "source_name": "National Testing Agency (nta.ac.in / jeemain.nta.nic.in)",
            "source_url": url,
            "original_filename": Path(url).name,
            "local_path": JEE_KEYS_DIR / "JEE_MAIN" / str(yr) / fname,
            "permissions_status": "PERMITTED_WITH_ATTRIBUTION",
        })

    return docs


def collect_jee_main(client: PoliteHTTPClient, limit: int | None = None) -> list[dict]:
    docs = discover_jee_main_official(client)
    if limit is not None:
        docs = docs[:limit]

    results = []
    for d in docs:
        dest: Path = d["local_path"]
        dl = client.download_file(d["source_url"], dest)
        record = dict(d)
        record["local_path"] = str(dest)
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
