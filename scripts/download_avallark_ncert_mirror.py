"""Save the historical class 8–12 PDFs published in avallark/NCERT-TextBooks."""

import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote

import fitz
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "EDUCATION_DATA" / "NCERT" / "COMMUNITY_ARCHIVES" / "avallark_NCERT_TextBooks"
MANIFEST = ROOT / "EDUCATION_DATA" / "METADATA" / "ncert_avallark_archive_manifest.json"
API = "https://api.github.com/repos/avallark/NCERT-TextBooks/git/trees/master?recursive=1"


def main() -> None:
    response = requests.get(API, timeout=30)
    response.raise_for_status()
    assets = [x for x in response.json()["tree"] if x["path"].lower().endswith(".pdf")]
    old = {}
    if MANIFEST.exists():
        try:
            old = {r["source_path"]: r for r in json.loads(MANIFEST.read_text(encoding="utf-8"))}
        except Exception:
            old = {}
    records = dict(old)
    lock = threading.Lock()

    def save() -> None:
        with lock:
            MANIFEST.parent.mkdir(parents=True, exist_ok=True)
            MANIFEST.write_text(json.dumps(list(records.values()), indent=2, ensure_ascii=False), encoding="utf-8")

    def fetch(asset: dict) -> dict:
        rel = asset["path"]
        dest = OUT_ROOT.joinpath(*Path(rel).parts)
        if dest.exists() and old.get(rel, {}).get("status") == "VERIFIED":
            return old[rel]
        url = "https://raw.githubusercontent.com/avallark/NCERT-TextBooks/master/" + quote(rel, safe="/")
        part = dest.with_suffix(dest.suffix + ".part")
        dest.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(1, 4):
            try:
                r = requests.get(url, timeout=(20, 120), verify=False)
                if r.status_code != 200:
                    raise ValueError(f"HTTP {r.status_code}")
                if len(r.content) != asset["size"] or not r.content.startswith(b"%PDF"):
                    raise ValueError(f"Invalid PDF response: {len(r.content)}/{asset['size']} bytes")
                part.write_bytes(r.content)
                with fitz.open(part) as doc:
                    pages = doc.page_count
                    if pages < 1:
                        raise ValueError("PDF has no pages")
                sha = hashlib.sha256(r.content).hexdigest()
                part.replace(dest)
                return {"source_path": rel, "source_url": url, "local_path": str(dest), "bytes": len(r.content), "sha256": sha, "page_count": pages, "status": "VERIFIED", "repository": "avallark/NCERT-TextBooks"}
            except Exception as error:
                part.unlink(missing_ok=True)
                if attempt == 3:
                    return {"source_path": rel, "source_url": url, "local_path": str(dest), "status": "FAILED", "error": repr(error), "repository": "avallark/NCERT-TextBooks"}
                time.sleep(attempt)

    print(f"Historical NCERT mirror PDFs queued: {len(assets)} ({sum(x['size'] for x in assets) / 1e9:.2f} GB)", flush=True)
    counts = {"VERIFIED": 0, "FAILED": 0}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(fetch, asset) for asset in assets]
        for index, future in enumerate(as_completed(futures), start=1):
            record = future.result()
            records[record["source_path"]] = record
            counts[record["status"]] += 1
            if record["status"] == "FAILED":
                print(f"FAILED {record['source_path']}: {record.get('error')}", flush=True)
            if index % 10 == 0 or index == len(assets):
                save()
                print(f"Historical mirror PDFs complete: {index}/{len(assets)} verified={counts['VERIFIED']} failed={counts['FAILED']}", flush=True)
    save()


if __name__ == "__main__":
    main()
