"""Download chapter-level NCERT Exemplar PDFs listed by the official portal."""

import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collector.http_client import PoliteHTTPClient
from collector.pdf_utils import inspect_pdf


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "scratch" / "phase4_collection_results.json"
OUT_ROOT = ROOT / "EDUCATION_DATA" / "NCERT" / "EXEMPLAR"
MANIFEST = ROOT / "EDUCATION_DATA" / "METADATA" / "ncert_exemplar_download_manifest.json"


def slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_") or "OTHER"


def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    old = {}
    if MANIFEST.exists():
        try:
            old = {r["source_url"]: r for r in json.loads(MANIFEST.read_text(encoding="utf-8"))}
        except Exception:
            old = {}
    client = PoliteHTTPClient(rate_limit=0.4, respect_robots=True)
    records = []
    for index, item in enumerate(data["ncert_exemplar"], start=1):
        class_num = int(item["class"])
        filename = Path(item["source_url"].split("?")[0]).name
        dest = OUT_ROOT / f"CLASS_{class_num:02d}" / slug(item["subject"]) / filename
        prior = old.get(item["source_url"], {})
        if prior.get("download_status") == "VERIFIED" and dest.exists():
            records.append(prior)
            continue
        result = client.download_file(item["source_url"], dest, timeout=45)
        rec = dict(item)
        rec.update({"local_path": str(dest), "http_status": result.get("http_status"), "file_size_bytes": result.get("bytes", 0), "sha256": result.get("sha256", "")})
        if result.get("status") not in ("DOWNLOADED", "SKIPPED_EXISTS"):
            rec.update({"download_status": "FAILED", "error": result.get("error", result.get("status")), "page_count": 0})
        else:
            qa = inspect_pdf(dest)
            if qa.get("valid"):
                rec.update({"download_status": "VERIFIED", "error": None, "page_count": qa.get("page_count", 0), "text_extractable": qa.get("text_extractable", False)})
            else:
                rec.update({"download_status": "CORRUPTED", "error": qa.get("error"), "page_count": 0})
        records.append(rec)
        if index % 10 == 0:
            MANIFEST.parent.mkdir(parents=True, exist_ok=True)
            MANIFEST.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
            verified = sum(r["download_status"] == "VERIFIED" for r in records)
            print(f"Exemplar records: {index}/{len(data['ncert_exemplar'])}; verified={verified}", flush=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"NCERT Exemplar acquisition complete: {sum(r['download_status'] == 'VERIFIED' for r in records)}/{len(records)} verified", flush=True)


if __name__ == "__main__":
    main()
