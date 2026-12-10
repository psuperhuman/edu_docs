import csv
import json
import re
from pathlib import Path
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36"}


def main():
    out = {}
    # 1. Check nta.gov.in SPA JS for JSON/API endpoints
    try:
        r = requests.get("https://nta.gov.in/assets/index-B2qELEZ2.js", headers=HEADERS, timeout=20, verify=False)
        endpoints = sorted(set(re.findall(r'["\'](/[^"\']*(?:json|api|doc|notice|exam|jee)[^"\']*)["\']', r.text, re.I)))
        urls = sorted(set(re.findall(r'https?://[^\s"\'\`]+', r.text)))
        out["nta_spa_endpoints"] = endpoints[:60]
        out["nta_spa_urls"] = [u for u in urls if "nta" in u.lower() or "s3waas" in u.lower() or "nic.in" in u.lower()][:40]
    except Exception as e:
        out["nta_spa_err"] = str(e)

    # 2. Check Aldtor/Jee manifest.csv full summary
    m_path = Path("scratch/repos_meta/Aldtor__Jee/JEE_Main_PYQ_Archive/manifest.csv")
    if m_path.exists():
        with m_path.open("r", encoding="utf-8", errors="replace") as f:
            rows = list(csv.DictReader(f))
        out["aldtor_jeemain_qps"] = [r for r in rows if r.get("document_type") == "Question-Paper"]
        out["aldtor_jeemain_keys_sample"] = [r for r in rows if r.get("document_type") != "Question-Paper"][:20]

    # 3. Check NCERT LDD staff/contact links
    try:
        r = requests.get("https://ncert.nic.in/ldd/index.php?ln=en", headers=HEADERS, timeout=20, verify=False)
        ldd_links = re.findall(r'href=["\']([^"\']+)["\']', r.text, re.I)
        out["ncert_ldd_links"] = sorted(set([l for l in ldd_links if "ldd" in l or ".php" in l or "mailto" in l or "opac" in l]))[:50]
    except Exception as e:
        out["ncert_ldd_err"] = str(e)

    Path("scratch/phase2_remaining.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved scratch/phase2_remaining.json")


if __name__ == "__main__":
    main()
