import json
import os
import time
import urllib.parse
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

SOURCES = [
    # Official
    ("OFF_01", "JEE Advanced Official Archive", "https://jeeadv.ac.in/archive.html", "LEVEL_1"),
    ("OFF_02", "NCERT Official Textbook Portal", "https://ncert.nic.in/textbook.php", "LEVEL_1"),
    ("OFF_03", "NCERT Publications Catalogue", "https://ncert.nic.in/list-publication.php", "LEVEL_1"),
    ("OFF_04", "NCERT Library & Documentation Division", "https://ncert.nic.in/ldd/", "LEVEL_1"),
    ("OFF_05", "NCERT OPAC", "https://webopac.ncert.gov.in/", "LEVEL_1"),
    ("OFF_06", "NTA JEE Main (nta.gov.in)", "https://nta.gov.in/exams/jee/", "LEVEL_1"),
    ("OFF_06B", "NTA Downloads (nta.ac.in)", "https://www.nta.ac.in/Downloads", "LEVEL_1"),
    ("OFF_06C", "JEE Main Official Portal", "https://jeemain.nta.nic.in/", "LEVEL_1"),
    ("OFF_07", "CBSE Official", "https://www.cbse.gov.in/", "LEVEL_1"),
    ("OFF_08", "CBSE Academic", "https://cbseacademic.nic.in/", "LEVEL_1"),
    # Secondary
    ("SEC_09", "StudiesToday", "https://www.studiestoday.com/", "LEVEL_3"),
    ("SEC_10", "AglaSem Admission", "https://admission.aglasem.com/", "LEVEL_3"),
    ("SEC_11", "Careers360 Engineering", "https://engineering.careers360.com/", "LEVEL_3"),
    ("SEC_12", "Prepp.in", "https://prepp.in/", "LEVEL_3"),
    ("SEC_13", "Resonance EduZone", "https://www.resonance.ac.in/eduzone/", "LEVEL_2"),
    ("SEC_14", "Smartailabs Previous Year Papers", "https://smartailabs.in/previous-year-papers/", "LEVEL_3"),
]


def check_robots(base_url: str):
    parsed = urllib.parse.urlparse(base_url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        r = requests.get(robots_url, headers=HEADERS, timeout=15, verify=False)
        return {
            "robots_url": robots_url,
            "status": r.status_code,
            "snippet": r.text[:600] if r.status_code == 200 else "",
        }
    except Exception as e:
        return {"robots_url": robots_url, "status": f"ERR: {e}", "snippet": ""}


def probe_url(sid, name, url, level):
    info = {
        "id": sid,
        "name": name,
        "url": url,
        "level": level,
    }
    info["robots"] = check_robots(url)
    try:
        r = requests.get(url, headers=HEADERS, timeout=20, allow_redirects=True, verify=False)
        info["status_code"] = r.status_code
        info["final_url"] = r.url
        info["content_type"] = r.headers.get("Content-Type", "")
        info["content_length"] = len(r.content)
        soup = BeautifulSoup(r.text, "lxml")
        info["title"] = soup.title.string.strip() if soup.title and soup.title.string else ""
        links = soup.find_all("a", href=True)
        info["total_links"] = len(links)
        pdf_links = [a["href"] for a in links if ".pdf" in a["href"].lower()]
        info["pdf_links_count"] = len(pdf_links)
        info["sample_pdf_links"] = pdf_links[:10]
        # Look for copyright / terms / archive / jee / ncert links
        interesting = []
        for a in links:
            txt = " ".join(a.get_text(" ", strip=True).split())
            href = a["href"]
            low = (txt + " " + href).lower()
            if any(k in low for k in ["copyright", "terms", "disclaimer", "privacy", "archive", "jee", "aieee", "ncert", "exemplar", "question", "sample", "previous"]):
                interesting.append({"text": txt[:80], "href": href[:150]})
        info["interesting_links_count"] = len(interesting)
        info["sample_interesting_links"] = interesting[:25]
        # Check for captcha / cloudflare markers
        low_html = r.text.lower()
        info["has_cloudflare_marker"] = any(m in low_html for m in ["cf-browser-verification", "just a moment...", "attention required! | cloudflare", "turnstile"])
        info["has_captcha_marker"] = any(m in low_html for m in ["recaptcha", "hcaptcha", "g-recaptcha"])
        # Save raw HTML for deeper local inspection
        raw_dir = Path("scratch/phase1_html")
        raw_dir.mkdir(parents=True, exist_ok=True)
        (raw_dir / f"{sid}.html").write_text(r.text, encoding="utf-8", errors="replace")
    except Exception as e:
        info["error"] = str(e)
    return info


def main():
    results = []
    for sid, name, url, level in SOURCES:
        print(f"Probing {sid}: {url}")
        res = probe_url(sid, name, url, level)
        results.append(res)
        print(f"  -> status={res.get('status_code', res.get('error'))}, title={res.get('title', '')[:60]}, pdfs={res.get('pdf_links_count', 0)}")
        time.sleep(0.5)
    out = Path("scratch/phase1_probe_results.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved results to {out}")


if __name__ == "__main__":
    main()
