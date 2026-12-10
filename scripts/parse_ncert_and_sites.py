import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36"}


def parse_ncert_catalog():
    r = requests.get("https://ncert.nic.in/textbook.php?ln=en", headers=HEADERS, timeout=25, verify=False)
    html = r.text
    Path("scratch/phase1_html/OFF_02_en.html").write_text(html, encoding="utf-8", errors="replace")

    books = []
    cur_class = None
    cur_subj = None
    titles = {}
    for line in html.splitlines():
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
            mcode = re.search(r'textbook\.(?:php|htm)\?([a-z0-9]+)=0-(\d+)', val, re.I)
            if mcode:
                books.append({
                    "class": cur_class,
                    "subject": cur_subj,
                    "book_title": titles.get(idx, ""),
                    "book_code": mcode.group(1),
                    "chapter_count": int(mcode.group(2)),
                    "complete_zip_url": f"https://ncert.nic.in/textbook/pdf/{mcode.group(1)}dd.zip",
                    "prelims_pdf_url": f"https://ncert.nic.in/textbook/pdf/{mcode.group(1)}ps.pdf",
                })
    Path("scratch/ncert_live_catalog.json").write_text(json.dumps(books, indent=2, ensure_ascii=False), encoding="utf-8")
    print("NCERT live books parsed:", len(books), dict(sorted(Counter(b["class"] for b in books).items())))
    return books


def extract_clean_text(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=20, verify=False)
        soup = BeautifulSoup(r.text, "lxml")
        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()
        txt = " ".join(soup.get_text(" ", strip=True).split())
        return {"status": r.status_code, "url": r.url, "text": txt[:5000]}
    except Exception as e:
        return {"error": str(e)}


def check_sample_pages():
    pages = {
        "ncert_ldd_lib": "https://ncert.nic.in/ldd/lib_ncert.php?ln=en",
        "ncert_ldd_archive": "https://ncert.nic.in/ldd/archive.php?ln=en",
        "ncert_ldd_opac": "https://ncert.nic.in/ldd/opac.php?ln=en",
        "ncert_ldd_index": "https://ncert.nic.in/ldd/index.php?ln=en",
        "ncert_privacy": "https://ncert.nic.in/privacy-policy.php?ln=en",
        "ncert_list_pub": "https://ncert.nic.in/list-publication.php?ln=en",
        "nta_copyright": "https://nta.gov.in/policies/copyright/",
        "nta_terms": "https://nta.gov.in/policies/terms/",
        "aglasem_2024": "https://admission.aglasem.com/jee-main-2024-question-paper/",
        "aglasem_2015": "https://admission.aglasem.com/jee-main-2015-question-papers/",
        "aglasem_terms": "https://aglasem.com/terms-and-conditions",
        "studiestoday_ncert_12": "https://www.studiestoday.com/ncert-books-class-12-physics",
        "studiestoday_cbse_12": "https://www.studiestoday.com/question-papers/67/cbse.html",
        "smartailabs_terms": "https://smartailabs.in/terms.html",
    }
    res = {}
    for k, u in pages.items():
        res[k] = extract_clean_text(u)
        # Also extract PDF/download links for aglasem & studiestoday
        if k.startswith(("aglasem_20", "studiestoday_")):
            try:
                r = requests.get(u, headers=HEADERS, timeout=20, verify=False)
                s = BeautifulSoup(r.text, "lxml")
                dl_links = [
                    {"text": " ".join(a.get_text(" ", strip=True).split())[:80], "href": urljoin(r.url, a["href"])}
                    for a in s.find_all("a", href=True)
                    if any(w in a["href"].lower() for w in [".pdf", "download", "drive.google", "aglasem", "question-paper"])
                ]
                res[k]["sample_links"] = dl_links[:30]
            except Exception:
                pass
    Path("scratch/phase1_text_audit.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved scratch/phase1_text_audit.json")


if __name__ == "__main__":
    parse_ncert_catalog()
    check_sample_pages()
