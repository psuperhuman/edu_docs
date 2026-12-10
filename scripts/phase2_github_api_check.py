import json
from pathlib import Path
import requests

REPOS = [
    ("NCERT", "alok-rs/NCERT-Books-Bulk-Downloader"),
    ("NCERT", "nit-in/download_ncert_books"),
    ("NCERT", "avallark/NCERT-TextBooks"),
    ("JEE", "Aldtor/Jee"),
    ("JEE", "raydas970-hub/jee-main-pyq"),
    ("JEE", "nitish-bhai/JEE-MAINS-CONTENT"),
]

HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "EduDataCollectionInspector/1.0",
}


def main():
    out = []
    for cat, slug in REPOS:
        url = f"https://api.github.com/repos/{slug}"
        r = requests.get(url, headers=HEADERS, timeout=20)
        if r.status_code != 200:
            out.append({"category": cat, "repo": slug, "status": r.status_code, "error": r.text[:300]})
            continue
        meta = r.json()
        branch = meta.get("default_branch", "main")
        tree_url = f"https://api.github.com/repos/{slug}/git/trees/{branch}?recursive=1"
        tr = requests.get(tree_url, headers=HEADERS, timeout=30)
        tree_data = tr.json() if tr.status_code == 200 else {"error": tr.text[:300]}
        files = [item for item in tree_data.get("tree", []) if item.get("type") == "blob"]
        ext_counts = {}
        for f in files:
            p = f["path"]
            ext = Path(p).suffix.lower() or "(no_ext)"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1
        out.append({
            "category": cat,
            "repo": slug,
            "status": 200,
            "size_kb": meta.get("size"),
            "default_branch": branch,
            "license": (meta.get("license") or {}).get("spdx_id"),
            "license_name": (meta.get("license") or {}).get("name"),
            "updated_at": meta.get("updated_at"),
            "description": meta.get("description"),
            "truncated_tree": tree_data.get("truncated", False),
            "total_files": len(files),
            "ext_counts": ext_counts,
            "sample_paths": [f["path"] for f in files[:60]],
        })
        print(f"{slug}: size={meta.get('size')} KB, license={(meta.get('license') or {}).get('spdx_id')}, files={len(files)}, exts={ext_counts}")

    Path("scratch").mkdir(exist_ok=True)
    Path("scratch/phase2_github_meta.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
