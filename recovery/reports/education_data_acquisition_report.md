# Education data collection: acquisition and coverage report

**Status checked:** 9 December 2026. The requested period is 2006–2026 inclusive (21 calendar years). This report distinguishes original-source availability from files actually verified locally. Counts in `scratch/phase4_collection_results.json` are the phase-four inventory; acquisition-specific manifests in `EDUCATION_DATA/METADATA/` are the source of truth for bulk-download status.

## What was requested, and what the sources can support

The request combines three different collections: (1) NCERT textbooks for classes 1–12, (2) annual previous-year school examination questions, and (3) optionally JEE question papers. There is no single official archive that supplies an annual question-paper set for every class 1–12 from 2006 through 2026. CBSE public board exams are primarily for classes X and XII; classes 1–9 have school/board-specific assessments. NCERT textbook exercise questions and Exemplar Problems are study questions, not annual past examination papers.

NCERT also does not publish a public, complete annual edition archive for each of the 12 classes from 2006–2026. Its online portal is a live/current catalog. The Library's historical list is bibliographic (titles and publication years), not a digitized collection of every edition. A year printed in a book is not proof of a distinct annual edition. Current live rows contain heuristic edition labels and should be checked against the title/imprint page before treating the label as verified.

## Inventory and files collected

### NCERT textbooks

- The current official NCERT selector was parsed into **1,163 catalog rows**, representing **1,155 class 1–12 rows** and **1,151 distinct class/book-code combinations**. This inventory is in `scratch/phase4_collection_results.json` (`ncert_books`) and the source snapshot `scratch/ncert_live_catalog.json`. It is a current portal catalog, not a set of downloaded PDFs and not a historical edition series.
- Direct bulk ZIP download from NCERT was attempted. NCERT connections terminated during transfer and resumed files failed archive verification; corrupt/incomplete files were removed. Do not count those as acquired.
- Third-party `nit-in/download_ncert_books` has release snapshots labeled **2022–23, 2023–24, and 2025–26**. It advertises 1,266 ZIP assets (~84 GB compressed) across all three. Assets are downloaded with checksum/ZIP validation, then PDFs extracted. The resumable download currently has **947 verified of 1030 processed bundles**; 83 repository release assets are empty folder placeholders with no PDFs, 0 failed and 0 corrupted, and 236 assets remain unprocessed. The live manifest `EDUCATION_DATA/METADATA/ncert_github_snapshot_manifest.json` contains exact per-asset status. The job is active and the compressed release set totals about 84 GB. It does **not** establish editions for 2006–2021, 2024–25, or a 2026–27 archive. These are community bundles, not NCERT releases, and the repository declares no license. Treat them as local reference material.
- `avallark/NCERT-TextBooks` contains only classes 8–12; **293/293 PDFs are now downloaded and PDF-validated** under `EDUCATION_DATA/NCERT/COMMUNITY_ARCHIVES/avallark_NCERT_TextBooks/`. The repository does not establish a reliable edition year for each file, so this is supplementary coverage rather than a historical-year corpus. Manifest: `EDUCATION_DATA/METADATA/ncert_avallark_archive_manifest.json`.
- Current textbook downloads carry NCERT-specific use restrictions. Keep the files locally for reference; do not publish/host/mirror/re-distribute without NCERT permission. Consult the specific terms shown at the NCERT textbook page for the intended use.

### NCERT question/practice materials

- The official NCERT Exemplar portal exposes chapter/unit-level practice questions and solutions, not one question-paper set per year. **546 resource records** are cataloged; the active acquisition status is in `EDUCATION_DATA/METADATA/ncert_exemplar_download_manifest.json`. Verified PDFs are added to `scratch/phase4_collection_results.json` (`ncert_exemplar`) as downloads complete.
- The portal's legacy Exemplar material is often cataloged with 2009 metadata by the existing collector. That date is a collector label and must not be misread as 546 independently dated annual papers. Exemplar is supplementary content, not a proxy for annual school exams.
- NCERT textbook exercise questions are inside the book PDFs when those books are present. There is no separate annual exercise-question archive from 2006–2026.

### CBSE papers

- Official CBSE Previous Years' Question Papers archive: the local phase-four catalog contains recent official board-paper rows for **2022–2026**, primarily classes X and XII. This is the available recent official range captured by the collector, not evidence that every subject/set is present for every year.
- Official CBSE Sample Question Paper archive includes classes X and XII sample papers and marking schemes from academic year **2014–15 onward**. These are practice papers, not actual previous-year board exam papers. Existing CBSE entries and source links are in `scratch/phase4_collection_results.json` (`cbse`).
- Supplementary GitHub repo `gadepall/cbse-papers`: **259/271 PDFs verified; 12 failed validation/download**. Repo tree spans **2006–2025**, but coverage is selected class/subject papers (not complete years or all subjects), and copies are not official CBSE archive files. Files: `EDUCATION_DATA/CBSE/COMMUNITY_ARCHIVES/gadepall_cbse_papers/`; manifest: `EDUCATION_DATA/METADATA/cbse_github_archive_manifest.json`.
- No universal annual previous-paper corpus for classes 1–9 was found. To collect those papers, a particular state board, school, or exam series must be selected.

### JEE papers

- **JEE Advanced / former IIT-JEE:** phase-four inventory has **70 paper records for 2007–2026** (nominally two papers per year; one 2017 PDF has a validation caveat in the source audit). Official archive starts in 2007. 2006 was AIEEE-era, not JEE Advanced. Source URLs and validation details are in the `jee_advanced` array in `scratch/phase4_collection_results.json`.
- **JEE Main:** **147 unique officially sourced, locally verified Paper-I (B.E./B.Tech.) PDFs** added for **2020–2025**, plus **9 official 2026 Session 2 PDFs** already in phase four = **156 unique JEE Main question-paper PDFs** across 2020–2026. The JEE Main manifest includes many language/shift aliases; aliases with identical checksums are not counted twice. There is one unavailable 2022 item, one failed/corrupt 2025 PDF candidate, and 2019 is not exposed in the current NTA question-paper archive. 2013–2019 JEE Main question papers therefore remain a gap in official-source coverage. Detailed URL-level statuses: `EDUCATION_DATA/JEE/JEE_MAIN/jee_main_official_paper_manifest.json`; aggregate report: `EDUCATION_DATA/REPORTS/JEE_MAIN_OFFICIAL_AUDIT/`.
- **AIEEE 2006–2012:** AIEEE is the relevant engineering entrance exam before JEE Main, but this pass did not verify a reliable official downloadable archive for those papers. This remains an optional research gap; do not label JEE Advanced files as AIEEE papers.

## Why the staged JSONs and “diff phases” matter

These JSONs are the audit trail and hand-off format for a collection this broad. Each phase records a different question so that a later phase can add evidence without silently changing the meaning of earlier data:

1. **Phase 1 — source probing:** Which official sites expose links, years, exam types, and file patterns? Probe outputs are under `scratch/phase1_*.json` and `scratch/phase1_html/`.
2. **Phase 2 — repository analysis:** Which GitHub repositories actually contain usable files, what classes/years/licenses do their metadata claim, and which gaps remain? Outputs are under `scratch/phase2_*.json`.
3. **Phase 3 — catalog/normalization:** Source rows are normalized into stable fields (class, year, subject, language, document type, source URL, etc.), making unlike sources comparable. The research and collector outputs preserve where claims came from.
4. **Phase 4 — acquisition and validation:** `scratch/phase4_collection_results.json` records inventory rows and enriches downloaded items with local paths, checksums, HTTP status, PDF validity/page counts, and errors. Separate manifests under `EDUCATION_DATA/METADATA/` track resumable bulk downloads and every failure.
5. **Diffing phases:** Comparing phase snapshots shows what was added, corrected, deduplicated, or newly verified. It prevents a catalog link from being mistaken for a downloaded file, a duplicate URL from inflating paper counts, or a failed PDF from being reported as acquired. Keep each phase's original snapshot and compare by stable source URL/checksum rather than overwriting the source history.

Practical sequence: read the phase-four row; confirm its `source_url`; check `download_status`; then open `local_abs_path`; use `checksum_sha256` to distinguish duplicate copies; consult the acquisition manifest for retries/errors. A source-catalog row alone means “found,” while `VERIFIED` plus a local path/checksum means “downloaded and validated.”

## Recommended next actions

1. Let the large NCERT snapshot job finish or stop it when disk/time limits require; its live manifest gives exact per-asset status. It is currently a large multi-hour download, not a 21-year archive.
2. Decide which board to target for annual class 1–9 papers (for example, a named state board or school). For CBSE, narrow the remaining work to missing class X/XII year-subject-set combinations and source them from official CBSE pages wherever available.
3. If JEE completeness is important, run a separate AIEEE 2006–2012 and JEE Main 2013–2019 archival search, recording nonofficial sources and rights clearly. Current official coverage and the historical exam-name transition should remain separate.
4. For genuinely historical NCERT editions, use NCERT's library bibliography as an index and request/access specific editions from NCERT Library or other authorized collections; don't invent annual versions where no edition exists.
5. Don't upload NCERT textbook bundles or redistribute them. Keep attribution, source URLs, checksums, and permission status with local files.

## Primary sources reviewed

- NCERT textbooks: https://ncert.nic.in/textbook.php?ln=en
- NCERT publications catalogue: https://www.ncert.nic.in/list-publication.php?ln=en
- NCERT 2026 textbook rollout advisory: https://www.ncert.nic.in/pdf/announcement/notices/Advisory_ncertbooks.pdf
- NCERT Library archive bibliography: https://ncert.nic.in/ncertldd/collection/archive.html and https://ncert.nic.in/ncertldd/collection/pdf/archive_eng.pdf
- NCERT Exemplar: https://ncert.nic.in/exemplar-problems.php?ln=en
- CBSE previous papers: https://www.cbse.gov.in/cbsenew/question-paper.html
- CBSE sample-paper archive: https://cbseacademic.nic.in/sqp_archive.html
- NTA downloads: https://nta.ac.in/Downloads
- JEE Main portal: https://jeemain.nta.nic.in/
- JEE Advanced archive: https://jeeadv.ac.in/archive.html
- Community sources: https://github.com/nit-in/download_ncert_books, https://github.com/avallark/NCERT-TextBooks, https://github.com/gadepall/cbse-papers
