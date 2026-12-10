import json
import re
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import fitz
from collector.http_client import PoliteHTTPClient

NCERT_TEXTBOOK_EN = "https://ncert.nic.in/textbook.php?ln=en"
NCERT_EXEMPLAR_EN = "https://ncert.nic.in/exemplar-problems.php?ln=en"
NCERT_CHECKLIST_URL = "https://ncert.nic.in/uploads/publication/Checklist_Textbooks_UN416.pdf"
NCERT_NEP_LIST_URL = "https://ncert.nic.in/uploads/publication/NEP_Books_2020.pdf"


def detect_language_from_code(book_code: str, title: str, subject: str) -> str:
    low_t = (title + " " + subject).lower()
    if "(urdu)" in low_t or "urdu" in subject.lower() or "riazi" in low_t or "hisab" in low_t or "tabiy" in low_t or "keemiya" in low_t:
        return "Urdu"
    # NCERT 4-char code convention: 2nd char e=English, h=Hindi, u=Urdu, s=Sanskrit
    if len(book_code) >= 2:
        c2 = book_code[1].lower()
        if c2 == "e":
            return "English"
        if c2 == "h":
            return "Hindi"
        if c2 == "u":
            return "Urdu"
        if c2 == "s":
            return "Sanskrit"
    return "English"


def infer_curriculum(class_num: int, book_code: str, book_title: str, subject: str) -> str:
    # NEP 2020 / NCF-SE 2023 new textbooks rolled out in phases (2023-2026)
    new_nep_titles = {
        "mridang", "sarangi", "joyful", "veena", "poorvi", "santoor",
        "ganita prakash", "curiosity", "exploring society", "kaushal bodh",
        "khel yatra", "kriti", "malhar", "deepakam", "bansuri",
    }
    low = book_title.lower()
    if any(t in low for t in new_nep_titles) or class_num in (1, 2, 3, 4, 5, 6, 7, 8) and book_code.endswith("4"):
        return "NEP_2020_NCF_SE_2023"
    return "NCF_2005_RATIONALIZED_2023"


def parse_ncert_textbooks_live(client: PoliteHTTPClient) -> list[dict]:
    r = client.get(NCERT_TEXTBOOK_EN)
    r.raise_for_status()
    books = []
    cur_class = None
    cur_subj = None
    titles = {}

    for line in r.text.splitlines():
        s = line.strip()
        if not s or s.startswith("//") or s.startswith("/*") or s.startswith("*"):
            continue
        mc = re.search(r'tclass\.value\s*==\s*(\d+).*?tsubject\.options\[sind\]\.text\s*==\s*"([^"]+)"', s)
        if mc:
            cur_class = int(mc.group(1))
            cur_subj = mc.group(2).strip()
            titles = {}
            continue
        mt = re.search(r'tbook\.options\[(\d+)\]\.text\s*=\s*"([^"]*)"', s)
        if mt and cur_class is not None:
            idx = int(mt.group(1))
            txt = mt.group(2).strip()
            if idx > 0 and txt and "Select" not in txt:
                titles[idx] = txt
            continue
        mv = re.search(r'tbook\.options\[(\d+)\]\.value\s*=\s*"([^"]*)"', s)
        if mv and cur_class is not None:
            idx = int(mv.group(1))
            val = mv.group(2).strip()
            mcode = re.search(r"textbook\.(?:php|htm)\?([a-z0-9]+)=0-(\d+)", val, re.I)
            if mcode:
                code = mcode.group(1)
                ch_count = int(mcode.group(2))
                title = titles.get(idx, "")
                lang = detect_language_from_code(code, title, cur_subj)
                curr = infer_curriculum(cur_class, code, title, cur_subj)
                books.append({
                    "class": cur_class,
                    "subject": cur_subj,
                    "book_name": title,
                    "book_code": code,
                    "edition_year": 2025 if "NEP_2020" in curr else 2023,
                    "publication_year": 2025 if "NEP_2020" in curr else 2006,
                    "reprint_year": 2025,
                    "curriculum": curr,
                    "language": lang,
                    "chapter_count": ch_count,
                    "source_name": "NCERT Official Textbook Portal (ncert.nic.in)",
                    "source_url": f"https://ncert.nic.in/textbook.php?{code}=0-{ch_count}",
                    "prelims_url": f"https://ncert.nic.in/textbook/pdf/{code}ps.pdf",
                    "complete_zip_url": f"https://ncert.nic.in/textbook/pdf/{code}dd.zip",
                    "edition_verified": False,
                    "permissions_status": "REQUIRES_PERMISSION",
                    "download_status": "REQUIRES_PERMISSION",
                })
    return books


def parse_ncert_exemplar_live(client: PoliteHTTPClient) -> list[dict]:
    r = client.get(NCERT_EXEMPLAR_EN)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    entries = []
    seen = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if "exemplarproblem" not in href.lower():
            continue
        url = urljoin(NCERT_EXEMPLAR_EN, href)
        if url in seen:
            continue
        seen.add(url)
        m = re.search(r"exemplarproblem/class([IVX]+)/([^/]+)/([^/]+)$", url, re.I)
        cls_roman = m.group(1).upper() if m else ""
        roman_map = {"VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}
        cls_num = roman_map.get(cls_roman)
        subj_raw = m.group(2) if m else ""
        fname = m.group(3) if m else Path(url).name
        lang = "Hindi" if "hindi" in subj_raw.lower() else "English"
        subj = re.sub(r"\(hindi\)", "", subj_raw, flags=re.I).strip()
        entries.append({
            "class": cls_num,
            "subject": f"{subj} (Exemplar)",
            "book_name": f"NCERT Exemplar Problems Class {cls_roman} {subj}",
            "book_code": fname[:5],
            "edition_year": 2009,
            "publication_year": 2009,
            "reprint_year": None,
            "curriculum": "NCF_2005",
            "language": lang,
            "chapter_count": 1,
            "source_name": "NCERT Exemplar Portal (ncert.nic.in)",
            "source_url": url,
            "prelims_url": url,
            "complete_zip_url": "",
            "edition_verified": True,
            "permissions_status": "REQUIRES_PERMISSION",
            "download_status": "REQUIRES_PERMISSION",
        })
    return entries


def extract_checklist_metadata(client: PoliteHTTPClient, scratch_dir: Path) -> dict:
    """Check public NCERT publication checklists via HEAD (and download only if <= 5 MB)."""
    info = {}
    for label, url in [("checklist_un416", NCERT_CHECKLIST_URL), ("nep_books_2020", NCERT_NEP_LIST_URL)]:
        st, hdrs = client.head(url, timeout=10)
        clen = int(hdrs.get("Content-Length") or hdrs.get("content-length") or 0)
        entry = {"http_status": st, "content_length": clen, "url": url}
        if st == 200 and 0 < clen <= 5_000_000:
            dest = scratch_dir / f"{label}.pdf"
            dl = client.download_file(url, dest, timeout=25)
            if dl["status"] in ("DOWNLOADED", "SKIPPED_EXISTS") and dest.exists():
                doc = fitz.open(str(dest))
                pages_text = [doc.load_page(i).get_text("text") for i in range(min(5, doc.page_count))]
                entry["pages"] = doc.page_count
                entry["sha256"] = dl["sha256"]
                entry["sample_text"] = "\n".join(pages_text)[:3000]
                doc.close()
        info[label] = entry
    return info


def verify_priority_ncert_urls(client: PoliteHTTPClient, books: list[dict], max_checks: int = 35) -> list[dict]:
    """Verify live availability of Priority Class 9-12 Physics/Chem/Math/Science prelims PDFs via HEAD without redistributing."""
    priority_subjects = {"physics", "chemistry", "mathematics", "science", "ganita", "bhautiki", "rasayan"}
    checked = 0
    for b in books:
        cls = b["class"]
        subj_low = b["subject"].lower()
        if cls in (9, 10, 11, 12) and any(p in subj_low for p in priority_subjects) and b["language"] in ("English", "Hindi"):
            if checked < max_checks:
                st, hdrs = client.head(b["prelims_url"], timeout=8)
                b["http_status"] = st
                b["content_length"] = hdrs.get("Content-Length") or hdrs.get("content-length")
                b["edition_verified"] = (st == 200)
                checked += 1
            else:
                b["http_status"] = None
                b["content_length"] = None
        else:
            b["http_status"] = None
            b["content_length"] = None
    return books
