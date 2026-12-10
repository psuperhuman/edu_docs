"""Download/extract NCERT chapter-PDF bundles from the cited GitHub release snapshots."""

import hashlib
import json
import re
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path, PurePosixPath

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "EDUCATION_DATA" / "NCERT" / "GITHUB_SNAPSHOTS"
MANIFEST = ROOT / "EDUCATION_DATA" / "METADATA" / "ncert_github_snapshot_manifest.json"
REPO = "nit-in/download_ncert_books"
API_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=100"
CHUNK_SIZE = 1024 * 1024
MAX_RETRIES = 4


def safe_extract(archive: Path, destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        bad = zf.testzip()
        if bad:
            raise zipfile.BadZipFile(f"CRC failure: {bad}")
        pdfs = []
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            member = PurePosixPath(name)
            if member.is_absolute() or ".." in member.parts:
                raise ValueError(f"Unsafe archive path: {info.filename}")
            if not info.is_dir() and member.suffix.lower() == ".pdf":
                pdfs.append(info)
        if not pdfs:
            raise zipfile.BadZipFile("No PDF files in book bundle")
        for info in pdfs:
            relative = PurePosixPath(info.filename.replace("\\", "/"))
            # GitHub bundles include colon characters in some book titles;
            # Windows rejects those as path components. Keep the extracted
            # names readable while mapping those characters to underscores.
            safe_parts = [re.sub(r'[<>:"|?*]', "_", part).rstrip(" .") for part in relative.parts]
            target = destination.joinpath(*safe_parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as dst:
                while block := src.read(CHUNK_SIZE):
                    dst.write(block)
        return len(pdfs)


def get_assets() -> list[dict]:
    response = requests.get(API_URL, headers={"Accept": "application/vnd.github+json"}, timeout=30)
    response.raise_for_status()
    releases = response.json()
    allowed_tags = set()
    for class_num in range(1, 13):
        allowed_tags.update({f"class_{class_num}", f"class_{class_num}_2023-24", f"class_{class_num}_2025-26"})
    allowed_tags.add("class_11_12_2025-26")

    assets = []
    for release in releases:
        tag = release["tag_name"]
        if tag not in allowed_tags:
            continue
        if tag.endswith("_2025-26"):
            edition = "2025-26"
        elif tag.endswith("_2023-24"):
            edition = "2023-24"
        else:
            edition = "2022-23"
        for asset in release["assets"]:
            name = asset["name"]
            if not name.startswith("NCERT_CLASS_") or not name.lower().endswith(".zip"):
                continue
            match = re.match(r"NCERT_CLASS_(\d+)(?:_(\d+))?", name)
            class_num = int(match.group(1)) if match else None
            assets.append({
                "edition": edition,
                "tag": tag,
                "class": class_num,
                "name": name,
                "size": asset["size"],
                "url": asset["browser_download_url"],
                "asset_id": asset["id"],
                "digest": asset.get("digest"),
            })
    return assets


def main() -> None:
    assets = get_assets()
    previous = {}
    if MANIFEST.exists():
        try:
            previous = {r["asset_id"]: r for r in json.loads(MANIFEST.read_text(encoding="utf-8"))}
        except Exception:
            previous = {}

    records = dict(previous)
    write_lock = threading.Lock()

    def save() -> None:
        with write_lock:
            MANIFEST.parent.mkdir(parents=True, exist_ok=True)
            MANIFEST.write_text(json.dumps(list(records.values()), indent=2, ensure_ascii=False), encoding="utf-8")

    def process(asset: dict) -> tuple[dict, str]:
        edition_root = OUT_ROOT / asset["edition"] / (f"CLASS_{asset['class']:02d}" if asset["class"] else "SHARED")
        archive = edition_root / asset["name"]
        extracted = edition_root / archive.stem
        prior = previous.get(asset["asset_id"], {})
        if archive.exists() and prior.get("status") in ("VERIFIED", "EMPTY_BUNDLE") and extracted.exists():
            return prior, "skipped"

        part = archive.with_suffix(archive.suffix + ".part")
        archive.parent.mkdir(parents=True, exist_ok=True)
        error = None
        for attempt in range(1, MAX_RETRIES + 1):
            start = part.stat().st_size if part.exists() else 0
            headers = {"Range": f"bytes={start}-"} if start else {}
            try:
                with requests.get(asset["url"], headers=headers, stream=True, timeout=(20, 120), verify=False) as response:
                    if response.status_code == 416 and part.exists() and part.stat().st_size == asset["size"]:
                        pass
                    elif response.status_code not in (200, 206):
                        error = f"HTTP {response.status_code}"
                        time.sleep(attempt)
                        continue
                    else:
                        if response.status_code == 206:
                            content_range = response.headers.get("Content-Range", "")
                            match = re.match(r"bytes\s+(\d+)-", content_range, re.I)
                            if not match or int(match.group(1)) != start:
                                error = f"Bad Content-Range: {content_range!r}"
                                part.unlink(missing_ok=True)
                                time.sleep(attempt)
                                continue
                            mode = "ab" if start else "wb"
                        else:
                            mode = "wb"
                        with part.open(mode) as stream:
                            for block in response.iter_content(CHUNK_SIZE):
                                if block:
                                    stream.write(block)
                if part.exists() and part.stat().st_size == asset["size"]:
                    error = None
                    break
                error = f"Size mismatch: {part.stat().st_size if part.exists() else 0}/{asset['size']} bytes"
            except Exception as exception:
                error = repr(exception)
            time.sleep(attempt)

        rec = dict(asset)
        rec.update({"local_archive": str(archive), "local_directory": str(extracted), "attempt_error": error})
        if not part.exists() or part.stat().st_size != asset["size"]:
            rec.update({"status": "FAILED", "error": error, "pdf_count": 0})
            return rec, "failed"

        try:
            digest = hashlib.sha256()
            with part.open("rb") as stream:
                for block in iter(lambda: stream.read(CHUNK_SIZE), b""):
                    digest.update(block)
            if asset.get("digest") and asset["digest"].startswith("sha256:"):
                if digest.hexdigest() != asset["digest"].split(":", 1)[1]:
                    raise ValueError("GitHub SHA-256 digest mismatch")
            with zipfile.ZipFile(part) as zf:
                bad = zf.testzip()
                if bad:
                    raise zipfile.BadZipFile(f"CRC failure: {bad}")
            part.replace(archive)
            pdf_count = safe_extract(archive, extracted)
            rec.update({"status": "VERIFIED", "sha256": digest.hexdigest(), "pdf_count": pdf_count, "error": None})
            return rec, "verified"
        except Exception as exception:
            if isinstance(exception, zipfile.BadZipFile) and str(exception) == "No PDF files in book bundle":
                rec.update({"status": "EMPTY_BUNDLE", "error": str(exception), "pdf_count": 0})
                return rec, "empty"
            rec.update({"status": "CORRUPTED", "error": repr(exception), "pdf_count": 0})
            return rec, "corrupted"

    print(f"NCERT GitHub release assets queued: {len(assets)}; compressed size {sum(a['size'] for a in assets) / 1e9:.1f} GB", flush=True)
    counts = {"verified": 0, "failed": 0, "corrupted": 0, "empty": 0, "skipped": 0}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(process, asset): asset for asset in assets}
        for index, future in enumerate(as_completed(futures), start=1):
            asset = futures[future]
            try:
                record, status = future.result()
            except Exception as exception:
                record = dict(asset, status="FAILED", error=repr(exception), pdf_count=0)
                status = "failed"
            records[asset["asset_id"]] = record
            counts[status] += 1
            if status in ("failed", "corrupted"):
                print(f"{status.upper()}: {asset['edition']} {asset['name']}: {record.get('error')}", flush=True)
            if index % 10 == 0 or index == len(assets):
                save()
                print(f"assets complete: {index}/{len(assets)}; verified={counts['verified']} failed={counts['failed']} corrupted={counts['corrupted']}", flush=True)
    save()
    print(f"Done. Manifest: {MANIFEST}", flush=True)


if __name__ == "__main__":
    main()
