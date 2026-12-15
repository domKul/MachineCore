import html
import posixpath
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
OFFICE_PREVIEW_TYPES = {DOCX_CONTENT_TYPE, XLSX_CONTENT_TYPE}

MAX_ARCHIVE_ENTRIES = 2_000
MAX_ARCHIVE_EXPANDED_BYTES = 50 * 1024 * 1024
MAX_ARCHIVE_ENTRY_BYTES = 20 * 1024 * 1024
MAX_XML_BYTES = 10 * 1024 * 1024
MAX_PREVIEW_CHARS = 200_000


class DocumentPreviewError(Exception):
    """The uploaded document cannot be rendered within the safe preview limits."""


def _read_xml(archive: ZipFile, name: str) -> ET.Element:
    try:
        info = archive.getinfo(name)
    except KeyError as error:
        raise DocumentPreviewError from error
    if info.file_size > MAX_XML_BYTES:
        raise DocumentPreviewError
    try:
        payload = archive.read(name)
        try:
            xml_text = payload.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise DocumentPreviewError from error
        if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml_text, flags=re.IGNORECASE):
            raise DocumentPreviewError
        return ET.fromstring(xml_text)
    except (BadZipFile, ET.ParseError) as error:
        raise DocumentPreviewError from error


def _validate_archive(archive: ZipFile) -> None:
    entries = archive.infolist()
    if len(entries) > MAX_ARCHIVE_ENTRIES:
        raise DocumentPreviewError
    expanded_size = 0
    for entry in entries:
        expanded_size += entry.file_size
        if entry.file_size > MAX_ARCHIVE_ENTRY_BYTES or expanded_size > MAX_ARCHIVE_EXPANDED_BYTES:
            raise DocumentPreviewError


def _docx_text(archive: ZipFile) -> list[str]:
    root = _read_xml(archive, "word/document.xml")
    word_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs = []
    total_chars = 0
    for paragraph in root.iter(f"{word_ns}p"):
        text = "".join(node.text or "" for node in paragraph.iter(f"{word_ns}t"))
        if text.strip():
            remaining_chars = MAX_PREVIEW_CHARS - total_chars
            paragraphs.append(text[:remaining_chars])
            total_chars += min(len(text), remaining_chars)
            if total_chars >= MAX_PREVIEW_CHARS:
                break
    return paragraphs


def _xlsx_text(archive: ZipFile) -> list[tuple[str, list[list[str]]]]:
    workbook = _read_xml(archive, "xl/workbook.xml")
    relationships = _read_xml(archive, "xl/_rels/workbook.xml.rels")
    office_ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rel_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    package_rel_ns = "{http://schemas.openxmlformats.org/package/2006/relationships}"
    relationship_targets = {}
    for relationship in relationships.iter(f"{package_rel_ns}Relationship"):
        if relationship.get("TargetMode") == "External":
            continue
        target = relationship.get("Target", "")
        path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(
            posixpath.join("xl", target)
        )
        if path.startswith("xl/worksheets/") and ".." not in path.split("/"):
            relationship_targets[relationship.get("Id", "")] = path

    shared_strings = []
    try:
        shared_root = _read_xml(archive, "xl/sharedStrings.xml")
    except DocumentPreviewError:
        shared_root = None
    if shared_root is not None:
        for item in shared_root.iter(f"{office_ns}si"):
            shared_strings.append(
                "".join(node.text or "" for node in item.iter(f"{office_ns}t"))[:MAX_PREVIEW_CHARS]
            )
            if len(shared_strings) >= 20_000:
                break

    sheets = []
    for sheet in workbook.iter(f"{office_ns}sheet"):
        if len(sheets) >= 20:
            break
        target = relationship_targets.get(sheet.get(f"{rel_ns}id", ""))
        if not target:
            continue
        root = _read_xml(archive, target)
        rows = []
        remaining_chars = MAX_PREVIEW_CHARS
        for row in root.iter(f"{office_ns}row"):
            values = []
            for cell in list(row)[:50]:
                if cell.tag != f"{office_ns}c":
                    continue
                cell_type = cell.get("t")
                value_node = cell.find(f"{office_ns}v")
                if cell_type == "inlineStr":
                    value = "".join(
                        node.text or "" for node in cell.iter(f"{office_ns}t")
                    )
                elif value_node is None:
                    value = ""
                else:
                    value = value_node.text or ""
                    if cell_type == "s":
                        try:
                            value = shared_strings[int(value)]
                        except (ValueError, IndexError):
                            value = ""
                value = value[: min(2_000, remaining_chars)]
                remaining_chars -= len(value)
                values.append(value)
                if remaining_chars <= 0:
                    break
            if any(values):
                rows.append(values)
            if len(rows) >= 200 or remaining_chars <= 0:
                break
        sheets.append((sheet.get("name") or f"Arkusz {len(sheets) + 1}", rows))
    if not sheets:
        raise DocumentPreviewError
    return sheets


def _render_docx(archive: ZipFile) -> str:
    paragraphs = _docx_text(archive)
    if not paragraphs:
        paragraphs = ["Dokument nie zawiera tekstu do wyświetlenia."]
    return "".join(f"<p>{html.escape(paragraph)}</p>" for paragraph in paragraphs)


def _render_xlsx(archive: ZipFile) -> str:
    sheets = _xlsx_text(archive)
    rendered = []
    for name, rows in sheets:
        rendered.append(f"<h2>{html.escape(name)}</h2>")
        rendered.append('<div class="table-wrap"><table>')
        if not rows:
            rendered.append("<tbody><tr><td>Pusty arkusz</td></tr></tbody>")
        else:
            for row in rows:
                rendered.append("<tr>")
                rendered.extend(f"<td>{html.escape(value)}</td>" for value in row)
                rendered.append("</tr>")
        rendered.append("</table></div>")
    return "".join(rendered)


def render_office_preview(path: Path, content_type: str, file_name: str) -> str:
    try:
        with ZipFile(path) as archive:
            _validate_archive(archive)
            if content_type == DOCX_CONTENT_TYPE:
                content = _render_docx(archive)
            else:
                content = _render_xlsx(archive)
    except Exception as error:
        raise DocumentPreviewError from error

    title = html.escape(file_name)
    return (
        "<!doctype html><html lang=\"pl\"><head><meta charset=\"utf-8\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{title}</title>"
        "<style>body{font:15px/1.6 system-ui,sans-serif;margin:24px;color:#18212b}"
        "h1{font-size:20px;overflow-wrap:anywhere}h2{font-size:16px;margin-top:24px}"
        ".table-wrap{overflow:auto}table{border-collapse:collapse;min-width:100%}"
        "td{border:1px solid #cbd5e1;padding:6px 9px;white-space:pre-wrap;overflow-wrap:anywhere}"
        "</style></head><body><h1>"
        f"{title}</h1>{content}</body></html>"
    )


def render_preview_error(file_name: str) -> str:
    title = html.escape(file_name)
    return (
        "<!doctype html><html lang=\"pl\"><head><meta charset=\"utf-8\">"
        "<title>Brak podglądu</title>"
        "<style>body{font:15px/1.6 system-ui,sans-serif;margin:24px;color:#18212b}</style>"
        "</head><body><h1>Nie można wyświetlić dokumentu</h1>"
        f"<p>Plik „{title}” jest uszkodzony lub przekracza limity bezpiecznego podglądu.</p>"
        "<p>Pobierz plik, aby otworzyć go w odpowiednim programie.</p></body></html>"
    )
