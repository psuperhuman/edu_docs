import json
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36"}


def main():
    out = {}

    # 1. Check jeemain.nta.nic.in public notices pages 1..5 for answer keys / question papers
    jm_pdfs = []
    for pg in range(1, 6):
        u = f"https://jeemain.nta.nic.in/public-notices/page/{pg}/" if pg > 1 else "https://jeemain.nta.nic.in/public-notices/"
        try:
            r = requests.get(u, headers=HEADERS, timeout=20, verify=False)
            if r.status_code != 200:
                break
            soup = BeautifulSoup(r.text, "lxml")
            for a in soup.find_all("a", href=True):
                if ".pdf" in a["href"].lower():
                    txt = " ".join(a.get_text(" ", strip=True).split())
                    if any(k in txt.lower() for k in ["answer key", "question paper", "final", "b tech", "b.tech", "session"]):
                        jm_pdfs.append({"page": pg, "text": txt[:120], "url": a["href"]})
        except Exception as e:
            out[f"jm_page_{pg}_err"] = str(e)
    out["jeemain_public_notices_pdfs"] = jm_pdfs

    # 2. Check nta.gov.in documents JSON/HTML API or static pages
    for u in [
        "https://nta.gov.in/documents/?exam=jee&year=2024",
        "https://nta.gov.in/documents/?exam=jee&year=2023",
        "https://nta.gov.in/exams/jee/",
    ]:
        r = requests.get(u, headers=HEADERS, timeout=20, verify=False)
        soup = BeautifulSoup(r.text, "lxml")
        scripts = [s["src"] for s in soup.find_all("script", src=True)]
        pdfs = [a["href"] for a in soup.find_all("a", href=True) if ".pdf" in a["href"].lower()]
        out[u] = {"status": r.status_code, "pdfs": pdfs[:10], "scripts": scripts[:10]}

    # 3. Check studiestoday Chemistry CBSE papers and NCERT eBooks page
    for u in [
        "https://www.studiestoday.com/question-papers/447/chemistry.html",
        "https://www.studiestoday.com/download-books/67/cbse.html",
        "https://www.studiestoday.com/jee-main-995.html",
    ]:
        r = requests.get(u, headers=HEADERS, timeout=20, verify=False)
        soup = BeautifulSoup(r.text, "lxml")
        links = [{"text": " ".join(a.get_text(" ", strip=True).split())[:90], "href": a["href"]}
                 for a in soup.find_all("a", href=True)
                 if any(k in a["href"].lower() for k in ["chemistry", "physics", "ncert", "jee", "202", "201", ".pdf", "download"])]
        out[u] = {"status": r.status_code, "link_count": len(links), "sample_links": links[:30]}

    # 4. Check Wayback CDX for jeemain.nic.in and aieee.nic.in PDFs (limited to 50 rows each)
    for pattern in ["jeemain.nic.in/webinfo/PDF/*.pdf", "aieee.nic.in/*.pdf", "cbse.nic.in/newsite/*.pdf"]:
        try:
            cdx_url = f"https://web.archive.org/cdx/search/cdx?url={pattern}&output=json&filter=statuscode:200&collapse=urlkey&limit=50"
            r = requests.get(cdx_url, headers=HEADERS, timeout=25)
            out[f"wayback_{pattern}"] = {"status": r.status_code, "rows": r.json()[:25] if r.status_code == 200 else r.text[:300]}
        except Exception as e:
            out[f"wayback_{pattern}"] = {"error": str(e)}

    Path("scratch/phase1_archives_probe.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved scratch/phase1_archives_probe.json")


if __name__ == "__main__":
    main()
