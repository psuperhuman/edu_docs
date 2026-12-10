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
    parse_ncert_exemplar_live,
    parse_ncert_textbooks_live,
    verify_priority_ncert_urls,
)


def main():
    ensure_directory_tree()
    client = PoliteHTTPClient(rate_limit=0.35, respect_robots=True)

    print("=== PHASE 4.1: JEE Advanced Official Archive (2007-2026) ===", flush=True)
    ja_res = collect_jee_advanced(client)
    print(f"  JEE Advanced records: {len(ja_res)}, verified: {sum(1 for r in ja_res if r['download_status'] == 'VERIFIED')}", flush=True)

    print("=== PHASE 4.2: JEE Main NTA Official Papers & Final Answer Keys ===", flush=True)
    jm_res = collect_jee_main(client)
    print(f"  JEE Main records: {len(jm_res)}, verified: {sum(1 for r in jm_res if r['download_status'] == 'VERIFIED')}", flush=True)

    print("=== PHASE 4.3: CBSE Official Board QPs (2022-2026) & SQP/MS (2015-2026) ===", flush=True)
    cbse_res = collect_cbse(client)
    print(f"  CBSE records: {len(cbse_res)}, verified: {sum(1 for r in cbse_res if r['download_status'] == 'VERIFIED')}", flush=True)

    print("=== PHASE 4.4: NCERT Textbook & Exemplar Cataloguing (Permission-Gated) ===", flush=True)
    ncert_books = parse_ncert_textbooks_live(client)
    ncert_books = verify_priority_ncert_urls(client, ncert_books, max_checks=60)
    ncert_exemplar = parse_ncert_exemplar_live(client)
    checklists = extract_checklist_metadata(client, Path("scratch/ncert_meta"))
    print(f"  NCERT textbooks catalogued: {len(ncert_books)}, Exemplar entries: {len(ncert_exemplar)}", flush=True)

    out = {
        "jee_advanced": ja_res,
        "jee_main": jm_res,
        "cbse": cbse_res,
        "ncert_books": ncert_books,
        "ncert_exemplar": ncert_exemplar,
        "ncert_checklists": checklists,
    }
    Path("scratch/phase4_collection_results.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print("Phase 4 complete! Saved scratch/phase4_collection_results.json", flush=True)


if __name__ == "__main__":
    main()
