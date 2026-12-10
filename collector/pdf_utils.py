from pathlib import Path
import fitz  # PyMuPDF


def inspect_pdf(path: Path) -> dict:
    """Validate PDF integrity, extract metadata, and inspect text extraction quality."""
    if not path.exists():
        return {"valid": False, "error": "File does not exist"}
    size = path.stat().st_size
    if size == 0:
        return {"valid": False, "error": "Zero-byte file", "file_size": 0}

    with path.open("rb") as f:
        header = f.read(8)
    if not header.startswith(b"%PDF-"):
        return {"valid": False, "error": f"Invalid PDF magic header: {header!r}", "file_size": size}

    try:
        doc = fitz.open(str(path))
        page_count = doc.page_count
        meta = doc.metadata or {}
        sample_pages = min(3, page_count)
        extracted_chars = 0
        for i in range(sample_pages):
            extracted_chars += len(doc.load_page(i).get_text("text").strip())
        doc.close()
        text_extractable = extracted_chars >= 50
        return {
            "valid": page_count > 0,
            "file_size": size,
            "page_count": page_count,
            "text_extractable": text_extractable,
            "sample_chars_first_3_pages": extracted_chars,
            "ocr_required": not text_extractable,
            "pdf_title": (meta.get("title") or "").strip(),
            "pdf_author": (meta.get("author") or "").strip(),
            "pdf_creator": (meta.get("creator") or "").strip(),
            "pdf_producer": (meta.get("producer") or "").strip(),
            "pdf_creation_date": (meta.get("creationDate") or "").strip(),
            "error": None if page_count > 0 else "Zero pages",
        }
    except Exception as e:
        return {"valid": False, "file_size": size, "error": str(e)}
