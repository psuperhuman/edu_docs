import json
from collections import Counter, defaultdict
from pathlib import Path


def analyze_alok_rs():
    base = Path("scratch/repos/alok-rs__NCERT-Books-Bulk-Downloader/NCERT-Books-Bulk-Downloader-main")
    files = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in base.iterdir() if p.is_file()}
    urls = [line.strip() for line in files.get("urls.txt", "").splitlines() if line.strip()]
    return {
        "files": list(files.keys()),
        "urls_count": len(urls),
        "sample_urls": urls[:15],
        "readme": files.get("README.md", ""),
        "generateURLs_py": files.get("generateURLs.py", ""),
        "downloadBooks_sh": files.get("downloadBooks.sh", ""),
        "source_js": files.get("source.js", "")[:1500],
    }


def analyze_nit_in():
    base = Path("scratch/repos/nit-in__download_ncert_books/download_ncert_books-master")
    spider = (base / "ncertbooks/spiders/ncert.py").read_text(encoding="utf-8", errors="replace")
    settings = (base / "ncertbooks/settings.py").read_text(encoding="utf-8", errors="replace")
    readme = (base / "README.md").read_text(encoding="utf-8", errors="replace")
    workflows = sorted([p.name for p in (base / ".github/workflows").glob("*.yml")])
    wf_sample = {}
    for name in ["class_11.yml", "class_11_2023-24.yml", "class_11_2025-26.yml"]:
        p = base / ".github/workflows" / name
        if p.exists():
            wf_sample[name] = p.read_text(encoding="utf-8", errors="replace")
    return {
        "readme": readme,
        "spider_ncert_py": spider,
        "settings_py": settings,
        "workflows": workflows,
        "workflow_samples": wf_sample,
    }


def analyze_avallark():
    tree = json.loads(Path("scratch/repos_meta/avallark__NCERT-TextBooks_tree.json").read_text(encoding="utf-8"))
    by_top = Counter()
    pdfs = [t["path"] for t in tree if t["path"].lower().endswith(".pdf")]
    by_class_dir = defaultdict(list)
    for p in pdfs:
        parts = p.split("/")
        by_top[parts[0]] += 1
        key = "/".join(parts[:2]) if len(parts) > 1 else parts[0]
        by_class_dir[key].append(p)
    readme_p = Path("scratch/repos_meta/avallark__NCERT-TextBooks/README.md")
    return {
        "total_blobs": len(tree),
        "total_pdfs": len(pdfs),
        "top_dir_pdf_counts": dict(by_top),
        "class_dir_pdf_counts": {k: len(v) for k, v in sorted(by_class_dir.items())},
        "readme": readme_p.read_text(encoding="utf-8", errors="replace") if readme_p.exists() else "",
    }


def analyze_aldtor():
    tree = json.loads(Path("scratch/repos_meta/Aldtor__Jee_tree.json").read_text(encoding="utf-8"))
    top_counts = Counter()
    ext_by_top = defaultdict(Counter)
    years_found = defaultdict(set)
    for t in tree:
        p = t["path"]
        parts = p.split("/")
        top = parts[0]
        top_counts[top] += 1
        ext = Path(p).suffix.lower() or "(no_ext)"
        ext_by_top[top][ext] += 1
        for part in parts:
            if part.isdigit() and 2005 <= int(part) <= 2027:
                years_found[top].add(part)
    meta_dir = Path("scratch/repos_meta/Aldtor__Jee")
    readmes = {str(p.relative_to(meta_dir)): p.read_text(encoding="utf-8", errors="replace")[:1500]
               for p in sorted(meta_dir.rglob("*.md"))}
    py_files = [str(p.relative_to(meta_dir)) for p in sorted(meta_dir.rglob("*.py"))]
    csv_files = [str(p.relative_to(meta_dir)) for p in sorted(meta_dir.rglob("*.csv"))]
    sample_json_contents = {}
    for p in list(sorted(meta_dir.rglob("*.json")))[:3] + list(sorted(meta_dir.rglob("*.jsonl")))[:3]:
        sample_json_contents[str(p.relative_to(meta_dir))] = p.read_text(encoding="utf-8", errors="replace")[:2000]
    return {
        "total_blobs": len(tree),
        "top_counts": dict(top_counts),
        "ext_by_top": {k: dict(v) for k, v in ext_by_top.items()},
        "years_by_top": {k: sorted(v) for k, v in years_found.items()},
        "py_files": py_files,
        "csv_files": csv_files,
        "readmes_keys": list(readmes.keys()),
        "root_readme": readmes.get("README.md", ""),
        "sample_jsons": sample_json_contents,
    }


def analyze_raydas():
    base = Path("scratch/repos/raydas970-hub__jee-main-pyq/jee-main-pyq-main")
    readme = (base / "README.md").read_text(encoding="utf-8", errors="replace")
    schema = (base / "SCHEMA.md").read_text(encoding="utf-8", errors="replace") if (base / "SCHEMA.md").exists() else ""
    lic = (base / "LICENSE").read_text(encoding="utf-8", errors="replace")[:400] if (base / "LICENSE").exists() else ""
    json_stats = {}
    all_q_texts = []
    for jp in sorted(base.rglob("*.json")):
        raw = jp.read_text(encoding="utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except Exception as e:
            json_stats[str(jp.relative_to(base))] = {"parse_error": str(e), "raw_snippet": raw[:500]}
            continue
        if isinstance(data, dict):
            keys = list(data.keys())
            q_count = sum(len(v) for v in data.values() if isinstance(v, list))
            sample = None
            for v in data.values():
                if isinstance(v, list) and v:
                    sample = v[0]
                    for item in v:
                        if isinstance(item, dict):
                            all_q_texts.append(item.get("question") or item.get("questionText") or json.dumps(item)[:150])
                    break
        elif isinstance(data, list):
            keys = ["(list)"]
            q_count = len(data)
            sample = data[0] if data else None
            for item in data:
                if isinstance(item, dict):
                    all_q_texts.append(item.get("question") or item.get("questionText") or json.dumps(item)[:150])
        else:
            keys, q_count, sample = [], 0, None
        json_stats[str(jp.relative_to(base))] = {"top_keys": keys[:10], "question_count": q_count, "sample": sample}
    dup_count = len(all_q_texts) - len(set(all_q_texts))
    return {
        "readme": readme,
        "schema": schema,
        "license_snippet": lic,
        "json_stats": json_stats,
        "total_questions": len(all_q_texts),
        "duplicate_question_texts": dup_count,
    }


def analyze_nitish():
    base = Path("scratch/repos/nitish-bhai__JEE-MAINS-CONTENT/JEE-MAINS-CONTENT-main")
    readme = (base / "README.md").read_text(encoding="utf-8", errors="replace")
    jp = base / "JEE-Main-2025-Question-Paper-with-Solution-22th-Jan-2025-Shift-2-PDF.json"
    raw = jp.read_text(encoding="utf-8", errors="replace")
    try:
        data = json.loads(raw)
    except Exception as e:
        return {"readme": readme, "file": jp.name, "parse_error": str(e), "raw_snippet": raw[:500]}
    if isinstance(data, list):
        q_count = len(data)
        sample = data[:2]
        texts = [json.dumps(x.get("question", x)) for x in data if isinstance(x, dict)]
    elif isinstance(data, dict):
        q_count = sum(len(v) for v in data.values() if isinstance(v, list))
        sample = {k: (v[:1] if isinstance(v, list) else v) for k, v in list(data.items())[:5]}
        texts = []
    else:
        q_count, sample, texts = 0, None, []
    return {
        "readme": readme,
        "file": jp.name,
        "type": type(data).__name__,
        "question_count": q_count,
        "duplicate_texts": len(texts) - len(set(texts)),
        "sample": sample,
    }


def main():
    report = {
        "alok_rs": analyze_alok_rs(),
        "nit_in": analyze_nit_in(),
        "avallark": analyze_avallark(),
        "aldtor": analyze_aldtor(),
        "raydas": analyze_raydas(),
        "nitish": analyze_nitish(),
    }
    Path("scratch/phase2_repo_analysis.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved scratch/phase2_repo_analysis.json")


if __name__ == "__main__":
    main()
