import csv
import logging
import os
import re
from pathlib import Path
from typing import Iterable

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".txt", ".md", ".rst", ".csv", ".pdf", ".docx", ".xlsx", ".xls", ".pptx"}

try:
    from markitdown import MarkItDown
except ImportError:  # pragma: no cover - optional dependency for document conversion
    MarkItDown = None


def _normalize_text(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in (text or "").splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def extract_text(file_path: str) -> str:
    """Return normalized text from a supported document format."""
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Formato no compatible: {suffix or '(sin extensión)'}.")
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    if suffix in {".txt", ".md", ".rst"}:
        return _normalize_text(path.read_text(encoding="utf-8", errors="ignore"))

    if suffix == ".csv":
        rows = []
        with path.open("r", encoding="utf-8", errors="ignore", newline="") as handle:
            reader = csv.reader(handle)
            for row in reader:
                rows.append(" | ".join(row))
        return _normalize_text("\n".join(rows))

    if suffix == ".pdf":
        if MarkItDown is not None:
            try:
                result = MarkItDown().convert(str(path))
                text = getattr(result, "text_content", None) or ""
                if text:
                    return _normalize_text(text)
            except Exception as exc:
                logger.debug("MarkItDown no pudo extraer texto de %s; se usará pypdf: %s", path.name, exc)

        try:
            from pypdf import PdfReader
        except Exception as exc:  # pragma: no cover - optional dependency fallback
            raise ValueError("PDF extraction requires markitdown or pypdf to be installed.") from exc

        pages = []
        reader = PdfReader(str(path))
        for page in reader.pages:
            text = page.extract_text() or ""
            if text:
                pages.append(text)
        return _normalize_text("\n".join(pages))

    if suffix in {".docx", ".xlsx", ".xls", ".pptx"}:
        if MarkItDown is None:
            raise ValueError(f"Para extraer {suffix}, instala la dependencia markitdown.")
        try:
            result = MarkItDown().convert(str(path))
            text = getattr(result, "text_content", None) or ""
        except Exception as exc:
            raise ValueError(f"No se pudo extraer texto de {path.name}: {exc}") from exc
        if not text.strip():
            raise ValueError(f"No se encontró texto analizable en {path.name}.")
        return _normalize_text(text)


def _spreadsheet_sections(path: Path) -> list[dict] | None:
    if path.suffix.lower() == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError:
            return None

        workbook = load_workbook(path, read_only=True, data_only=False)
        sections = []
        for sheet in workbook.worksheets:
            rows = [
                (row_number, ["" if value is None else str(value).strip() for value in row])
                for row_number, row in enumerate(sheet.iter_rows(values_only=True), start=1)
            ]
            rows = [(row_number, row) for row_number, row in rows if any(row)]
            if not rows:
                continue
            headers = [value or f"Columna {index + 1}" for index, value in enumerate(rows[0][1])]
            lines = [" | ".join(headers)]
            for row_number, row in rows[1:]:
                cells = [
                    f"{headers[index]}={value}"
                    for index, value in enumerate(row)
                    if value and index < len(headers)
                ]
                if cells:
                    lines.append(f"Fila {row_number}: " + " | ".join(cells))
            sections.append({
                "text": "\n".join(lines),
                "location": {
                    "sheet": sheet.title,
                    "row_start": rows[1][0] if len(rows) > 1 else rows[0][0],
                    "row_end": rows[-1][0],
                },
            })
        return sections

    try:
        import xlrd
    except ImportError:
        return None

    workbook = xlrd.open_workbook(str(path), on_demand=True)
    sections = []
    for sheet in workbook.sheets():
        rows = [
            (row_number + 1, [str(value).strip() for value in sheet.row_values(row_number)])
            for row_number in range(sheet.nrows)
        ]
        rows = [(row_number, row) for row_number, row in rows if any(row)]
        if not rows:
            continue
        headers = [value or f"Columna {index + 1}" for index, value in enumerate(rows[0][1])]
        lines = [" | ".join(headers)]
        for row_number, row in rows[1:]:
            cells = [
                f"{headers[index]}={value}"
                for index, value in enumerate(row)
                if value and index < len(headers)
            ]
            if cells:
                lines.append(f"Fila {row_number}: " + " | ".join(cells))
        sections.append({
            "text": "\n".join(lines),
            "location": {
                "sheet": sheet.name,
                "row_start": rows[1][0] if len(rows) > 1 else rows[0][0],
                "row_end": rows[-1][0],
            },
        })
    return sections


def _csv_sections(path: Path, chunk_chars: int = 500) -> list[dict]:
    with path.open("r", encoding="utf-8", errors="ignore", newline="") as handle:
        rows = list(csv.reader(handle))
    if not rows:
        return []

    headers = [value.strip() or f"Columna {index + 1}" for index, value in enumerate(rows[0])]
    header_line = " | ".join(headers)
    sections = []
    current_lines = [header_line]
    current_start = None
    current_end = None
    for row_number, row in enumerate(rows[1:], start=2):
        cells = [
            f"{headers[index]}={value.strip()}"
            for index, value in enumerate(row)
            if value.strip() and index < len(headers)
        ]
        if not cells:
            continue
        line = f"Fila {row_number}: " + " | ".join(cells)
        if len(current_lines) > 1 and sum(map(len, current_lines)) + len(line) > chunk_chars:
            sections.append({
                "text": "\n".join(current_lines),
                "location": {"row_start": current_start, "row_end": current_end},
            })
            current_lines = [header_line]
            current_start = None
        current_lines.append(line)
        current_start = row_number if current_start is None else current_start
        current_end = row_number
    if len(current_lines) > 1:
        sections.append({
            "text": "\n".join(current_lines),
            "location": {"row_start": current_start, "row_end": current_end},
        })
    return sections


def _presentation_sections(path: Path) -> list[dict] | None:
    try:
        from pptx import Presentation
    except ImportError:
        return None

    presentation = Presentation(str(path))
    sections = []
    for slide_number, slide in enumerate(presentation.slides, start=1):
        parts = []
        for shape in slide.shapes:
            if getattr(shape, "has_table", False):
                parts.extend(
                    " | ".join(cell.text.strip() for cell in row.cells)
                    for row in shape.table.rows
                )
            elif getattr(shape, "has_text_frame", False):
                text = shape.text.strip()
                if text:
                    parts.append(text)
        text = _normalize_text("\n".join(parts))
        if text:
            sections.append({
                "text": text,
                "location": {"slide": slide_number},
            })
    return sections


def _pdf_sections(path: Path) -> list[dict]:
    try:
        from pypdf import PdfReader
    except ImportError:
        text = extract_text(str(path))
        return [{"text": text, "location": {}}] if text else []

    reader = PdfReader(str(path))
    sections = []
    pages_needing_ocr = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = _normalize_text(page.extract_text() or "")
        if text:
            sections.append({"text": text, "location": {"page": page_number}})
        else:
            pages_needing_ocr.append(page_number - 1)

    if pages_needing_ocr and os.getenv("DAIKOKU_ENABLE_OCR", "").strip().lower() in {"1", "true", "yes"}:
        try:
            import pypdfium2
            import pytesseract
        except ImportError as exc:
            raise ValueError(
                "El OCR está habilitado, pero faltan pypdfium2 o pytesseract."
            ) from exc

        document = pypdfium2.PdfDocument(str(path))
        language = os.getenv("DAIKOKU_OCR_LANG", "spa+eng")
        for page_index in pages_needing_ocr:
            image = document[page_index].render(scale=2).to_pil()
            text = _normalize_text(pytesseract.image_to_string(image, lang=language))
            if text:
                sections.append({
                    "text": text,
                    "location": {"page": page_index + 1},
                })

    if not sections:
        fallback_text = extract_text(str(path))
        if fallback_text:
            sections.append({"text": fallback_text, "location": {}})
    return sections


def extract_document_sections(file_path: str) -> list[dict]:
    """Extract text sections with locations suitable for source citations."""
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _pdf_sections(path)
    if suffix == ".csv":
        return _csv_sections(path)
    if suffix in {".xlsx", ".xls"}:
        sections = _spreadsheet_sections(path)
        if sections is not None:
            return sections
    if suffix == ".pptx":
        sections = _presentation_sections(path)
        if sections is not None:
            return sections

    text = extract_text(file_path)
    return [{"text": text, "location": {}}] if text else []


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[str]:
    if not text:
        return []

    normalized = re.sub(r"\s+", " ", (text or "")).strip()
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", normalized) if part.strip()]
    if not sentences:
        return []

    chunks: list[str] = []
    current = ""
    overlap_chars = max(0, min(overlap, chunk_size // 2))

    for sentence in sentences:
        candidate = (current + " " + sentence).strip() if current else sentence
        if len(candidate) <= chunk_size:
            current = candidate
            continue

        if current:
            chunks.append(current)
            if overlap_chars > 0:
                current = current[-overlap_chars:]
            else:
                current = ""

        if len(sentence) <= chunk_size:
            current = sentence
        else:
            words = sentence.split()
            long_chunk = ""
            for word in words:
                next_chunk = f"{long_chunk} {word}".strip()
                if len(next_chunk) <= chunk_size:
                    long_chunk = next_chunk
                else:
                    if long_chunk:
                        chunks.append(long_chunk)
                        if overlap_chars > 0:
                            long_chunk = long_chunk[-overlap_chars:]
                    long_chunk = word
            if long_chunk:
                current = long_chunk

    if current:
        chunks.append(current)

    return [chunk for chunk in chunks if chunk]


def load_documents(paths: Iterable[str], chunk_size: int = 500, overlap: int = 80) -> list[str]:
    documents: list[str] = []
    for file_path in paths:
        try:
            extracted = extract_text(file_path)
            documents.extend(chunk_text(extracted, chunk_size=chunk_size, overlap=overlap))
        except (FileNotFoundError, OSError, ValueError) as exc:
            logger.warning("No se pudo procesar el documento %s: %s", file_path, exc)
    return documents


def chunk_text_with_metadata(
    text: str,
    source: str = "inline_document",
    chunk_size: int = 500,
    overlap: int = 80,
    location: dict | None = None,
) -> list[dict]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0:
        raise ValueError("overlap must be zero or greater")

    chunks = chunk_text(text, chunk_size=chunk_size, overlap=overlap)
    normalized = re.sub(r"\s+", " ", str(text or "")).strip()
    cursor = 0
    output = []

    for chunk_id, chunk in enumerate(chunks):
        start = normalized.find(chunk, cursor)
        if start < 0:
            start = cursor
        end = start + len(chunk)
        metadata = {
            "source": source,
            "title": source,
            "chunk_id": chunk_id,
            "document_type": "text",
            "chunk_size": chunk_size,
            "overlap": overlap,
            "char_start": start,
            "char_end": end,
        }
        if location:
            metadata["location"] = dict(location)
        output.append({
            "text": chunk,
            "metadata": metadata,
        })
        cursor = max(start + 1, end - overlap)

    return output
