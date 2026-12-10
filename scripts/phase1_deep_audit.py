import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch(url, timeout=20):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True, verify=False)
        return r.status_code, r.url, r.text, None
    except Exception as e:
        return None, url, "", str(e)


def audit_jee_adv():
    html = Path("scratch/phase1_html/OFF_01.html").read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "lxml")
    items = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if ".pdf" in href.lower():
            items.append({
                "text": " ".join(a.get_text(" ", strip=True).split()),
                "href": urljoin("https://jeeadv.ac.in/archive.html", href),
                "raw_href": href,
            })
    return {"total_pdfs": len(items), "pdfs": items}


def audit_ncert():
    out = {}
    # 1. Inspect textbook.php select options & JS book arrays
    html = Path("scratch/phase1_html/OFF_02.html").read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "lxml")
    selects = {}
    for sel in soup.find_all("select"):
        sid = sel.get("id") or sel.get("name") or "unknown"
        opts = [{"val": o.get("value", ""), "text": o.get_text(strip=True)} for o in sel.find_all("option")]
        selects[sid] = opts
    scripts = [s.string or "" for s in soup.find_all("script") if s.string and ("tbook" in s.string or "Physics" in s.string or "Mathematics" in s.string or "leph" in s.string)]
    out["textbook_selects"] = selects
    out["textbook_js_snippet"] = "\n---\n".join(scripts)[:4000]

    # 2. Check copyright / terms / ldd / exemplar / model question papers
    sub_urls = [
        "https://ncert.nic.in/textbook.php?ln=en",
        "https://ncert.nic.in/exemplar-problems.php?ln=en",
        "https://ncert.nic.in/model-question-papers.php?ln=en",
        "https://ncert.nic.in/ldd/about_ncert.php?ln=en",
        "https://ncert.nic.in/ldd/lib_ncert.php?ln=en",
        "https://ncert.nic.in/ldd/archive.php?ln=en",
        "https://ncert.nic.in/copyright.php",
        "https://ncert.nic.in/disclaimer.php",
        "https://ncert.nic.in/terms-and-conditions.php",
        "http://webopac.ncert.gov.in/",
    ]
    sub_res = {}
    for u in sub_urls:
        st, final_u, txt, err = fetch(u, timeout=25)
        s = BeautifulSoup(txt, "lxml") if txt else None
        pdfs = [urljoin(final_u, a["href"]) for a in s.find_all("a", href=True) if ".pdf" in a["href"].lower()] if s else []
        sub_res[u] = {
            "status": st,
            "final_url": final_u,
            "error": err,
            "title": s.title.string.strip() if s and s.title and s.title.string else "",
            "text_snippet": " ".join(s.get_text(" ", strip=True).split())[:1200] if s else "",
            "pdf_count": len(pdfs),
            "sample_pdfs": pdfs[:15],
        }
        time.sleep(0.3)
    out["sub_pages"] = sub_res
    return out


def audit_nta_jee_main():
    urls = [
        "https://jeemain.nta.nic.in/question-papers-2025/",
        "https://jeemain.nta.nic.in/2026-archive/",
        "https://jeemain.nta.nic.in/sitemap/",
        "https://jeemain.nta.nic.in/document-category/2025-public-notices/",
        "https://nta.gov.in/policies/copyright/",
        "https://nta.gov.in/policies/terms/",
        "https://nta.gov.in/notices/?exam=jee",
    ]
    res = {}
    for u in urls:
        st, final_u, txt, err = fetch(u, timeout=20)
        s = BeautifulSoup(txt, "lxml") if txt else None
        pdfs = [{"text": " ".join(a.get_text(" ", strip=True).split()), "href": urljoin(final_u, a["href"])}
                for a in (s.find_all("a", href=True) if s else []) if ".pdf" in a["href"].lower()]
        links = [{"text": " ".join(a.get_text(" ", strip=True).split())[:80], "href": urljoin(final_u, a["href"])}
                 for a in (s.find_all("a", href=True) if s else []) if any(k in (a.get_text() + a["href"]).lower() for k in ["question", "answer", "paper", "archive", "2024", "2023", "2022", "2021", "2020", "2019", "shift", "session"])]
        res[u] = {
            "status": st,
            "error": err,
            "title": s.title.string.strip() if s and s.title and s.title.string else "",
            "pdf_count": len(pdfs),
            "pdfs": pdfs[:40],
            "relevant_links": links[:40],
            "text_snippet": " ".join(s.get_text(" ", strip=True).split())[:1000] if s else "",
        }
        time.sleep(0.3)
    return res


def audit_cbse():
    urls = [
        "https://www.cbse.gov.in/cbsenew/cbse.html",
        "https://www.cbse.gov.in/cbsenew/question-paper.html",
        "https://cbseacademic.nic.in/sqp_archive.html",
        "https://cbseacademic.nic.in/SQP_CLASSXII_2024-25.html",
        "https://cbseacademic.nic.in/SQP_CLASSX_2024-25.html",
        "https://cbseacademic.nic.in/additionalPQ.html",
        "https://cbseacademic.nic.in/curriculum_archive.html",
    ]
    res = {}
    for u in urls:
        st, final_u, txt, err = fetch(u, timeout=20)
        s = BeautifulSoup(txt, "lxml") if txt else None
        pdfs = [{"text": " ".join(a.get_text(" ", strip=True).split())[:80], "href": urljoin(final_u, a["href"])}
                for a in (s.find_all("a", href=True) if s else []) if ".pdf" in a["href"].lower()]
        links = [{"text": " ".join(a.get_text(" ", strip=True).split())[:80], "href": urljoin(final_u, a["href"])}
                 for a in (s.find_all("a", href=True) if s else []) if any(k in (a.get_text() + a["href"]).lower() for k in ["sqp", "question", "paper", "202", "201", "marking", "class"])]
        res[u] = {
            "status": st,
            "error": err,
            "title": s.title.string.strip() if s and s.title and s.title.string else "",
            "pdf_count": len(pdfs),
            "sample_pdfs": pdfs[:30],
            "relevant_links": links[:40],
        }
        time.sleep(0.3)
    return res


def audit_secondary():
    urls = [
        "https://www.studiestoday.com/jee-main-995.html",
        "https://www.studiestoday.com/download-books/67/cbse.html",
        "https://www.studiestoday.com/question-papers/67/cbse.html",
        "https://www.studiestoday.com/sample-paper/67/cbse.html",
        "https://www.studiestoday.com/ncert-exemplar-problem-solutions-class-6-class-12",
        "https://admission.aglasem.com/jee-main-previous-year-question-papers/",
        "https://admission.aglasem.com/jee-advanced-previous-year-question-papers/",
        "https://engineering.careers360.com/articles/jee-main-question-papers",
        "https://engineering.careers360.com/articles/jee-advanced-previous-year-question-papers",
        "https://prepp.in/jee-main-exam/practice-papers",
        "https://prepp.in/previous-year-papers",
        "https://www.resonance.ac.in/eduzone/edu-intro.aspx",
        "https://www.resonance.ac.in/answer-key-solutions/jee-main-answer-key.aspx",
        "https://www.resonance.ac.in/answer-key-solutions/jee-advanced-answer-key.aspx",
        "https://smartailabs.in/previous-year-papers/jee_main/",
        "https://smartailabs.in/previous-year-papers/jee_advanced/",
        "https://smartailabs.in/terms.html",
    ]
    res = {}
    for u in urls:
        st, final_u, txt, err = fetch(u, timeout=20)
        s = BeautifulSoup(txt, "lxml") if txt else None
        pdfs = [urljoin(final_u, a["href"]) for a in (s.find_all("a", href=True) if s else []) if ".pdf" in a["href"].lower()]
        years_found = sorted(set(re.findall(r"\b(200[7-9]|201[0-9]|202[0-6])\b", txt))) if txt else []
        res[u] = {
            "status": st,
            "final_url": final_u,
            "error": err,
            "title": s.title.string.strip() if s and s.title and s.title.string else "",
            "pdf_count": len(pdfs),
            "sample_pdfs": pdfs[:20],
            "years_mentioned": years_found,
            "text_snippet": " ".join(s.get_text(" ", strip=True).split())[:900] if s else "",
        }
        time.sleep(0.3)
    return res


def main():
    report = {
        "jee_advanced": audit_jee_adv(),
        "ncert": audit_ncert(),
        "nta_jee_main": audit_nta_jee_main(),
        "cbse": audit_cbse(),
        "secondary": audit_secondary(),
    }
    Path("scratch/phase1_deep_audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Done! Saved scratch/phase1_deep_audit.json")


if __name__ == "__main__":
    main()
