"""Mirror the PDF files in the cited gadepall/cbse-papers GitHub archive for local reference."""

import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote

import fitz
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "EDUCATION_DATA" / "CBSE" / "COMMUNITY_ARCHIVES" / "gadepall_cbse_papers"
MANIFEST = ROOT / "EDUCATION_DATA" / "METADATA" / "cbse_github_archive_manifest.json"
API = "https://api.github.com/repos/gadepall/cbse-papers/git/trees/main?recursive=1"


def main() -> None:
    response = requests.get(API, timeout=30)
    response.raise_for_status()
    files = [x for x in response.json()["tree"] if x["path"].lower().endswith(".pdf")]
    prior = {}
    if MANIFEST.exists():
        try:
            prior = {r["source_path"]: r for r in json.loads(MANIFEST.read_text(encoding="utf-8"))}
        except Exception:
            prior = {}
    records = dict(prior)
    lock = threading.Lock()

    def save() -> None:
        with lock:
            MANIFEST.parent.mkdir(parents=True, exist_ok=True)
            MANIFEST.write_text(json.dumps(list(records.values()), indent=2, ensure_ascii=False), encoding="utf-8")

    def download(item: dict) -> dict:
        relative = item["path"]
        dest = OUT_ROOT.joinpath(*Path(relative).parts)
        source_url = "https://raw.githubusercontent.com/gadepall/cbse-papers/main/" + quote(relative, safe="/")
        if dest.exists() and prior.get(relative, {}).get("status") == "VERIFIED":
            return prior[relative]
        dest.parent.mkdir(parents=True, exist_ok=True)
        temp = dest.with_suffix(dest.suffix + ".part")
        try:
            r = requests.get(source_url, stream=True, timeout=(20, 90), verify=False)
            if r.status_code != 200:
                return {"source_path": relative, "source_url": source_url, "local_path": str(dest), "status": "FAILED", "error": f"HTTP {r.status_code}"}
            h = hashlib.sha256()
            total = 0
            with temp.open("wb") as out:
                for block in r.iter_content(1024 * 1024):
                    if block:
                        out.write(block)
                        h.update(block)
                        total += len(block)
            if total != item["size"]:
                raise ValueError(f"Size mismatch: {total}/{item['size']}")
            if temp.read_bytes()[:4] != b"%PDF":
                raise ValueError("Invalid PDF signature")
            with fitz.open(temp) as pdf:
                pages = pdf.page_count
                if not pages:
                    raise ValueError("PDF has no pages")
            temp.replace(dest)
            return {"source_path": relative, "source_url": source_url, "local_path": str(dest), "status": "VERIFIED", "bytes": total, "sha256": h.hexdigest(), "page_count": pages, "repository": "gadepall/cbse-papers", "license_code": "GPL-3.0 (repository metadata; PDF content attribution remains to original rights holder)"}
        except Exception as error:
            return {"source_path": relative, "source_url": source_url, "local_path": str(dest), "status": "FAILED", "error": repr(error)}
        finally:
            if temp.exists() and prior.get(relative, {}).get("status") != "VERIFIED":
                temp.unlink(missing_ok=True)

    print(f"CBSE community archive PDFs queued: {len(files)} ({sum(x['size'] for x in files) / 1e6:.1f} MB)", flush=True)
    counts = {"VERIFIED": 0, "FAILED": 0}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(download, item): item for item in files}
        for index, future in enumerate(as_completed(futures), start=1):
            record = future.result()
            records[record["source_path"]] = record
            counts[record["status"]] += 1
            if record["status"] == "FAILED":
                print(f"FAILED {record['source_path']}: {record.get('error')}", flush=True)
            if index % 10 == 0 or index == len(files):
                save()
                print(f"CBSE PDFs complete: {index}/{len(files)} verified={counts['VERIFIED']} failed={counts['FAILED']}", flush=True)
    save()


if __name__ == "__main__":
    main()
