import csv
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


def parse_ncert_textbook_js():
    html = Path("scratch/phase1_html/OFF_02.html").read_text(encoding="utf-8", errors="replace")
    # Extract the entire change() and change1() functions
    m = re.search(r"function\s+change\s*\(.*?</script>", html, re.S)
    js = m.group(0) if m else html

    # Parse class -> subjects in change()
    # Parse (class, subject) -> books in change1()
    books = []
    cur_class = None
    cur_subj = None
    temp_titles = {}
    for line in js.splitlines():
        s = line.strip()
        if not s or s.startswith("//") or s.startswith("/*") or s.startswith("*"):
            continue
        mc = re.search(r'tclass\.value\s*==\s*(\d+).*?tsubject\.options\[sind\]\.text\s*==\s*"([^"]+)"', s)
        if mc:
            cur_class = int(mc.group(1))
            cur_subj = mc.group(2).strip()
            temp_titles = {}
            continue
        mt = re.search(r'tbook\.options\[(\d+)\]\.text\s*=\s*"([^"]*)"', s)
        if mt and cur_class is not None:
            idx = int(mt.group(1))
            txt = mt.group(2).strip()
            if idx > 0 and txt and "Select Book" not in txt:
                temp_titles[idx] = txt
            continue
        mv = re.search(r'tbook\.options\[(\d+)\]\.value\s*=\s*"([^"]*)"', s)
        if mv and cur_class is not None:
            idx = int(mv.group(1))
            val = mv.group(2).strip()
            if idx > 0 and "textbook.htm?" in val:
                mcode = re.search(r"textbook\.htm\?([a-z0-9]+)=0-(\d+)", val, re.I)
                code = mcode.group(1) if mcode else ""
                ch_count = int(mcode.group(2)) if mcode else None
                books.append({
                    "class": cur_class,
                    "subject": cur_subj,
                    "book_title": temp_titles.get(idx, ""),
                    "book_code": code,
                    "chapter_count": ch_count,
                    "value": val,
                })
    return books


def parse_ncert_exemplar():
    r = requests.get("https://ncert.nic.in/exemplar-problems.php?ln=en", headers=HEADERS, timeout=25, verify=False)
    soup = BeautifulSoup(r.text, "lxml")
    pdfs = []
    for a in soup.find_all("a", href=True):
        if "exemplarproblem" in a["href"].lower():
            pdfs.append({
                "text": " ".join(a.get_text(" ", strip=True).split()),
                "url": urljoin("https://ncert.nic.in/exemplar-problems.php", a["href"]),
            })
    return pdfs


def parse_ncert_ldd_details():
    out = {}
    for slug in ["index.php?ln=en", "about_ncert.php?ln=en", "lib_ncert.php?ln=en", "archive.php?ln=en", "opac.php?ln=en", "contact.php?ln=en"]:
        u = f"https://ncert.nic.in/ldd/{slug}"
        try:
            r = requests.get(u, headers=HEADERS, timeout=20, verify=False)
            soup = BeautifulSoup(r.text, "lxml")
            # extract main content text
            main = soup.find("div", class_=re.compile("content|main|container", re.I)) or soup.body
            txt = " ".join(main.get_text(" ", strip=True).split()) if main else ""
            out[slug] = {"status": r.status_code, "text": txt[1200:4500]}
        except Exception as e:
            out[slug] = {"error": str(e)}
    return out


def parse_cbse_qps():
    r = requests.get("https://www.cbse.gov.in/cbsenew/question-paper.html", headers=HEADERS, timeout=25, verify=False)
    soup = BeautifulSoup(r.text, "lxml")
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "question-paper/" in href.lower() or href.lower().endswith((".pdf", ".zip", ".rar")):
            links.append({
                "text": " ".join(a.get_text(" ", strip=True).split()),
                "url": urljoin("https://www.cbse.gov.in/cbsenew/question-paper.html", href),
            })
    years = Counter()
    for it in links:
        m = re.search(r"question-paper/(\d{4})", it["url"])
        if m:
            years[m.group(1)] += 1
    return {"total_links": len(links), "by_year": dict(sorted(years.items())), "sample": links[:20]}


def parse_nta_and_jeemain():
    out = {}
    for u in [
        "https://nta.gov.in/documents/?type=answer-key",
        "https://nta.gov.in/documents/?exam=jee",
        "https://jeemain.nta.nic.in/public-notices/",
        "https://jeemain.nta.nic.in/previous-year-question-papers/",
        "https://jeemain.nta.nic.in/archive/",
        "https://jeemain.nta.nic.in/question-papers-2024/",
        "https://jeemain.nta.nic.in/question-papers-2023/",
        "https://jeemain.nta.nic.in/2025-archive/",
        "https://jeemain.nta.nic.in/2024-archive/",
    ]:
        try:
            r = requests.get(u, headers=HEADERS, timeout=20, verify=False)
            soup = BeautifulSoup(r.text, "lxml")
            pdfs = [urljoin(u, a["href"]) for a in soup.find_all("a", href=True) if ".pdf" in a["href"].lower()]
            out[u] = {"status": r.status_code, "title": soup.title.string.strip() if soup.title and soup.title.string else "", "pdf_count": len(pdfs), "sample_pdfs": pdfs[:10]}
        except Exception as e:
            out[u] = {"error": str(e)}
    return out


def parse_smartailabs():
    out = {}
    for slug in ["jee_main", "jee_advanced"]:
        u = f"https://smartailabs.in/previous-year-papers/{slug}/"
        r = requests.get(u, headers=HEADERS, timeout=20, verify=False)
        soup = BeautifulSoup(r.text, "lxml")
        pdfs = [{"text": " ".join(a.get_text(" ", strip=True).split()), "url": urljoin(u, a["href"])}
                for a in soup.find_all("a", href=True) if ".pdf" in a["href"].lower()]
        out[slug] = {"total_pdfs": len(pdfs), "pdfs": pdfs}
    return out


def parse_aglasem_years():
    u = "https://admission.aglasem.com/jee-main-previous-year-question-papers/"
    r = requests.get(u, headers=HEADERS, timeout=20, verify=False)
    soup = BeautifulSoup(r.text, "lxml")
    links = [{"text": " ".join(a.get_text(" ", strip=True).split()), "href": a["href"]}
             for a in soup.find_all("a", href=True) if "jee-main" in a["href"].lower() or "aieee" in a["href"].lower()]
    return {"status": r.status_code, "links": links[:60]}


def parse_aldtor_manifests():
    base = Path("scratch/repos_meta/Aldtor__Jee")
    out = {}
    for rel in [
        "JEE_Main_PYQ_Archive/manifest.csv",
        "JEE_Advanced_PYQ_Archive/jee_advanced_manifest.csv",
        "audit/jee_main_coverage_matrix.csv",
        "audit/jee_advanced_coverage_matrix.csv",
    ]:
        p = base / rel
        if p.exists():
            with p.open("r", encoding="utf-8", errors="replace") as f:
                rows = list(csv.DictReader(f))
            out[rel] = {"row_count": len(rows), "columns": list(rows[0].keys()) if rows else [], "sample": rows[:5]}
            if "year" in (rows[0] if rows else {}):
                out[rel]["by_year"] = dict(Counter(r.get("year", "") for r in rows))
            if "document_type" in (rows[0] if rows else {}):
                out[rel]["by_doc_type"] = dict(Counter(r.get("document_type", "") for r in rows))
    return out


def main():
    res = {
        "ncert_books": parse_ncert_textbook_js(),
        "ncert_exemplar_count": len(parse_ncert_exemplar()),
        "ncert_ldd": parse_ncert_ldd_details(),
        "cbse_qps": parse_cbse_qps(),
        "nta_jeemain": parse_nta_and_jeemain(),
        "smartailabs": parse_smartailabs(),
        "aglasem_jeemain": parse_aglasem_years(),
        "aldtor_manifests": parse_aldtor_manifests(),
    }
    Path("scratch/phase1_2_complete.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"NCERT books parsed: {len(res['ncert_books'])}")
    print(f"NCERT exemplar PDFs: {res['ncert_exemplar_count']}")
    print(f"CBSE QP years: {res['cbse_qps']['by_year']}")
    print(f"Smartailabs JEE Main PDFs: {res['smartailabs']['jee_main']['total_pdfs']}, JEE Adv PDFs: {res['smartailabs']['jee_advanced']['total_pdfs']}")


if __name__ == "__main__":
    main()
