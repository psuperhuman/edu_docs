"""Download and safely extract NCERT complete-book ZIPs from the live official catalogue."""

import json
import hashlib
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import collector.http_client as http_client
from collector.http_client import PoliteHTTPClient


ROOT = Path(__file__).resolve().parent.parent
SOURCE_MANIFEST = ROOT / "scratch" / "phase4_collection_results.json"
OUT_ROOT = ROOT / "EDUCATION_DATA" / "NCERT" / "LIVE_CATALOG_2026"
MANIFEST = ROOT / "EDUCATION_DATA" / "METADATA" / "ncert_live_download_manifest.json"


def safe_extract(archive: Path, destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        bad_member = zf.testzip()
        if bad_member:
            raise zipfile.BadZipFile(f"CRC validation failed: {bad_member}")
        pdf_members = []
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            member = PurePosixPath(name)
            if member.is_absolute() or ".." in member.parts:
                raise ValueError(f"Unsafe ZIP member path: {info.filename}")
            if not info.is_dir() and member.suffix.lower() == ".pdf":
                pdf_members.append(info)
        if not pdf_members:
            raise zipfile.BadZipFile("No PDFs in complete-book archive")
        for info in pdf_members:
            target = destination.joinpath(*PurePosixPath(info.filename.replace("\\", "/")).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as dst:
                while chunk := src.read(1024 * 1024):
                    dst.write(chunk)
        return len(pdf_members)


def download_valid_zip(client: PoliteHTTPClient, url: str, archive: Path) -> dict:
    """Fetch a complete response, validate it, then atomically publish the ZIP."""
    response = client.get(url, timeout=120)
    if response.status_code != 200:
        return {"status": "FAILED", "http_status": response.status_code, "error": f"HTTP {response.status_code}"}
    data = response.content
    if not data.startswith(b"PK\x03\x04"):
        return {"status": "CORRUPTED", "http_status": response.status_code, "error": f"Not a ZIP: {data[:16]!r}"}
    temp = archive.with_suffix(archive.suffix + ".validated-part")
    temp.parent.mkdir(parents=True, exist_ok=True)
    temp.write_bytes(data)
    try:
        with zipfile.ZipFile(temp) as zf:
            bad_member = zf.testzip()
            if bad_member:
                raise zipfile.BadZipFile(f"CRC validation failed: {bad_member}")
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    temp.replace(archive)
    return {
        "status": "DOWNLOADED",
        "http_status": response.status_code,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def main() -> None:
    source = json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8"))
    seen: set[tuple[int, str]] = set()
    records = []
    previous = {}
    if MANIFEST.exists():
        try:
            previous = {(r["class"], r["book_code"]): r for r in json.loads(MANIFEST.read_text(encoding="utf-8"))}
        except Exception:
            previous = {}

    client = PoliteHTTPClient(rate_limit=0.4, respect_robots=True)
    http_client.MAX_RETRIES = 2
    catalog = [r for r in source["ncert_books"] if 1 <= int(r["class"]) <= 12]
    total_books = len({(int(r["class"]), r["book_code"]) for r in catalog})
    for item in catalog:
        key = (int(item["class"]), item["book_code"])
        if key in seen:
            continue
        seen.add(key)
        class_dir = OUT_ROOT / f"CLASS_{key[0]:02d}"
        subject = re.sub(r"[^A-Za-z0-9_-]+", "_", item["subject"]).strip("_") or "OTHER"
        book_dir = class_dir / subject / key[1]
        archive = book_dir / f"{key[1]}_complete.zip"
        extracted = book_dir / "chapters"
        rec = dict(item)
        rec.update({"local_archive": str(archive), "local_directory": str(extracted)})

        old = previous.get(key, {})
        if archive.exists() and old.get("download_status") == "VERIFIED" and extracted.exists():
            records.append(old)
            continue

        if archive.exists() and old.get("download_status") != "VERIFIED":
            archive.replace(archive.with_suffix(archive.suffix + ".unverified"))

        print(f"Downloading class {key[0]} {item['book_code']} ({item['language']})", flush=True)
        result = download_valid_zip(client, item["complete_zip_url"], archive)
        rec.update({"http_status": result.get("http_status"), "file_size_bytes": result.get("bytes", 0), "sha256": result.get("sha256", "")})
        if result.get("status") not in ("DOWNLOADED", "SKIPPED_EXISTS"):
            status = "CORRUPTED" if result.get("status") == "CORRUPTED" else "FAILED"
            rec.update({"download_status": status, "error": result.get("error", result.get("status")), "pdf_count": 0})
            print(f"  FAILED: {rec['error']}", flush=True)
        else:
            try:
                count = safe_extract(archive, extracted)
                rec.update({"download_status": "VERIFIED", "pdf_count": count, "error": None})
                archive.with_suffix(archive.suffix + ".unverified").unlink(missing_ok=True)
            except Exception as error:
                rec.update({"download_status": "CORRUPTED", "pdf_count": 0, "error": str(error)})
                print(f"  CORRUPTED: {error}", flush=True)
        records.append(rec)
        if len(records) % 10 == 0:
            MANIFEST.parent.mkdir(parents=True, exist_ok=True)
            MANIFEST.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
            verified = sum(r["download_status"] == "VERIFIED" for r in records)
            print(f"catalogue entries processed: {len(records)}/{total_books}; verified={verified}", flush=True)

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"NCERT live catalogue download complete: {len(records)} books, {sum(r['pdf_count'] for r in records)} chapter PDFs", flush=True)
    print(f"Manifest: {MANIFEST}", flush=True)


if __name__ == "__main__":
    main()
