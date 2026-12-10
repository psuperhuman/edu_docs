import io
import json
import zipfile
from pathlib import Path
import requests

HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "EduDataCollectionInspector/1.0",
}

SMALL_REPOS = [
    ("alok-rs/NCERT-Books-Bulk-Downloader", "main"),
    ("nit-in/download_ncert_books", "master"),
    ("raydas970-hub/jee-main-pyq", "main"),
    ("nitish-bhai/JEE-MAINS-CONTENT", "main"),
]

LARGE_REPOS = [
    ("avallark/NCERT-TextBooks", "master"),
    ("Aldtor/Jee", "main"),
]


def download_small_zips():
    base = Path("scratch/repos")
    base.mkdir(parents=True, exist_ok=True)
    for slug, branch in SMALL_REPOS:
        target = base / slug.replace("/", "__")
        if target.exists():
            print(f"Already extracted {slug}")
            continue
        zip_url = f"https://github.com/{slug}/archive/refs/heads/{branch}.zip"
        print(f"Downloading {zip_url}")
        r = requests.get(zip_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            zf.extractall(target)
        print(f"  -> extracted to {target}")


def inspect_large():
    base = Path("scratch/repos_meta")
    base.mkdir(parents=True, exist_ok=True)
    for slug, branch in LARGE_REPOS:
        r = requests.get(f"https://api.github.com/repos/{slug}/git/trees/{branch}?recursive=1", headers=HEADERS, timeout=30)
        r.raise_for_status()
        tree = r.json().get("tree", [])
        blobs = [t for t in tree if t.get("type") == "blob"]
        safe = slug.replace("/", "__")
        (base / f"{safe}_tree.json").write_text(json.dumps(blobs, indent=2), encoding="utf-8")
        print(f"{slug}: saved {len(blobs)} blob entries")

        dl_dir = base / safe
        dl_dir.mkdir(parents=True, exist_ok=True)
        for b in blobs:
            p = b["path"]
            ext = Path(p).suffix.lower()
            size = b.get("size", 0)
            if ext in {".md", ".py", ".txt", ".sh", ".js", ".yml", ".csv"} or p in {"README.md", "LICENSE", ".gitignore"}:
                if size <= 500_000:
                    raw_url = f"https://raw.githubusercontent.com/{slug}/{branch}/{p}"
                    dest = dl_dir / p
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    rr = requests.get(raw_url, timeout=20)
                    if rr.status_code == 200:
                        dest.write_bytes(rr.content)
        if slug == "Aldtor/Jee":
            jsons = [b for b in blobs if b["path"].endswith(".json") and b.get("size", 0) < 500_000][:5]
            jsonls = [b for b in blobs if b["path"].endswith(".jsonl") and b.get("size", 0) < 500_000][:5]
            for b in jsons + jsonls:
                p = b["path"]
                raw_url = f"https://raw.githubusercontent.com/{slug}/{branch}/{p}"
                dest = dl_dir / p
                dest.parent.mkdir(parents=True, exist_ok=True)
                rr = requests.get(raw_url, timeout=20)
                if rr.status_code == 200:
                    dest.write_bytes(rr.content)


if __name__ == "__main__":
    download_small_zips()
    inspect_large()
