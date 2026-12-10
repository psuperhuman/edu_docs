import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collector.config import ensure_directory_tree
from collector.http_client import PoliteHTTPClient
from collector.sources.jee_advanced import collect_jee_advanced
from collector.sources.jee_main_nta import collect_jee_main
from collector.sources.cbse_papers import collect_cbse
from collector.sources.ncert_catalogue import (
    extract_checklist_metadata,
    parse_ncert_textbooks_live,
    verify_priority_ncert_urls,
)


def main():
    ensure_directory_tree()
    client = PoliteHTTPClient(rate_limit=0.4, respect_robots=True)

    print("=== PILOT 1: JEE Advanced (2007, 2024, 2026 sample) ===")
    ja_res = collect_jee_advanced(client, limit=6, years_filter={2007, 2024, 2026})
    for r in ja_res:
        print(" ", r["year"], r["paper"], r["document_type"], r["download_status"], r["page_count"], "pages")

    print("=== PILOT 2: JEE Main NTA (sample 4 docs) ===")
    jm_res = collect_jee_main(client, limit=4)
    for r in jm_res:
        print(" ", r["year"], r["session"], r["shift"], r["document_type"], r["download_status"], r["page_count"], "pages")

    print("=== PILOT 3: CBSE Board QPs + SQP/MS (sample 2+2) ===")
    cbse_res = collect_cbse(client, limit_qps=2, limit_sqps=2)
    for r in cbse_res:
        print(" ", r["exam"], r["year"], r["subject"], r["document_type"], r["download_status"], r["page_count"], "pages")

    print("=== PILOT 4: NCERT Catalogue & Checklist Metadata ===")
    books = parse_ncert_textbooks_live(client)
    books = verify_priority_ncert_urls(client, books, max_checks=10)
    checked = [b for b in books if b.get("http_status") is not None]
    print("  Total live NCERT books:", len(books), "| Priority HEAD checked:", len(checked), "| 200 OK:", sum(1 for b in checked if b["http_status"] == 200))
    checklists = extract_checklist_metadata(client, Path("scratch/ncert_meta"))
    print("  Checklists extracted:", list(checklists.keys()))

    pilot_out = {
        "jee_advanced": ja_res,
        "jee_main": jm_res,
        "cbse": cbse_res,
        "ncert_checked_sample": checked[:10],
        "checklists": checklists,
    }
    Path("scratch/pilot_results.json").write_text(json.dumps(pilot_out, indent=2, default=str), encoding="utf-8")
    print("Pilot complete! Saved scratch/pilot_results.json")


if __name__ == "__main__":
    main()
