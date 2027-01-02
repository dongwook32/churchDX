"""Format validation and text extraction. No external converters or network calls."""

import re
from base64 import b64encode
from struct import unpack_from
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from defusedxml import ElementTree as xml
from striprtf.striprtf import rtf_to_text

from .legacy import hwp_lines, open_ole, word_text, xls_lines
from .word import DOCX, extract_word, read_part

MIME = {
    "pdf": "application/pdf",
    "txt": "text/plain",
    "docx": DOCX,
    "doc": "application/msword",
    "hwp": "application/x-hwp",
    "hwpx": "application/hwp+zip",
    "odt": "application/vnd.oasis.opendocument.text",
    "ods": "application/vnd.oasis.opendocument.spreadsheet",
    "odp": "application/vnd.oasis.opendocument.presentation",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "rtf": "application/rtf",
    "csv": "text/csv",
    "tsv": "text/tab-separated-values",
    "md": "text/markdown",
    "markdown": "text/markdown",
    "log": "text/plain",
}
LIMIT = 200000


def plain(raw):
    if raw.startswith((b"%PDF", b"PK\x03\x04", b"\xd0\xcf\x11\xe0", b"MZ")):
        raise ValueError("binary file")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp949")
    if re.search(r"[\x00-\x08\x0e-\x1f]", text):
        raise ValueError("binary data")
    return text


def workbook_lines(raw):
    from openpyxl import load_workbook

    book = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        for sheet in book.worksheets:
            if sheet.sheet_state != "visible":
                continue
            yield sheet.title
            if (sheet.max_row or 0) * (sheet.max_column or 0) > 2_000_000:
                raise ValueError("too many cells")
            for row in sheet.iter_rows(values_only=True):
                yield "\t".join("" if cell is None else str(cell) for cell in row)
    finally:
        book.close()


def hangul_blocks(events):
    line, cells = [], []
    depth = row = 0
    cell = None
    for event, node in events:
        tag = node.tag.rsplit("}", 1)[-1]
        if event == "start":
            if tag == "tbl":
                depth += 1
                if depth == 1:
                    if line:
                        yield "".join(line)
                        line.clear()
                    row = 0
            elif depth == 1 and tag == "tc":
                cell = [row, len(cells), 1, 1, []]
            continue
        if tag == "t":
            line.append(node.text or "")
        elif tag in ("tab", "lineBreak"):
            line.append("\t" if tag == "tab" else "\n")
        elif tag == "p":
            if cell is None:
                yield "".join(line)
            else:
                cell[4].append("".join(line))
            line.clear()
        elif depth == 1 and cell is not None:
            if tag == "cellAddr":
                cell[0] = int(node.get("rowAddr", row))
                cell[1] = int(node.get("colAddr", cell[1]))
            elif tag == "cellSpan":
                cell[2] = int(node.get("colSpan", "1"))
                cell[3] = int(node.get("rowSpan", "1"))
            elif tag == "tc":
                cells.append(cell)
                cell = None
                if len(cells) > 20000:
                    raise ValueError("too many cells")
        if tag == "tr" and depth == 1:
            row += 1
        if tag == "tbl":
            depth -= 1
            if depth == 0 and cells:
                yield cells
                cells = []
        node.clear()
    if line:
        yield "".join(line)


def hangul_image(raw, ext):
    # The optional first-page PNG is independent of the searchable text.
    # Never return arbitrary package entries, XML or external links.
    limit = 2 * 1024**2
    try:
        if ext == "hwpx":
            with ZipFile(BytesIO(raw)) as package:
                data = read_part(package, "Preview/PrvImage.png", limit)
        else:
            with open_ole(raw) as package:
                if package.get_size("PrvImage") > limit:
                    return None
                data = package.openstream("PrvImage").read(limit)
        if data.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"):
            width, height = unpack_from(">II", data, 16)
            if 0 < width <= 4096 and 0 < height <= 4096 and width * height <= 8000000:
                return b64encode(data).decode("ascii")
    except Exception:
        # Missing or unreadable thumbnail must not prevent a valid upload.
        return None


def xml_lines(package, path, ext):
    data = read_part(package, path, 12 * 1024**2)
    events = xml.iterparse(BytesIO(data), events=("start", "end"), forbid_dtd=True)
    _, root = next(events)
    if ext == "hwpx" and not root.tag.endswith("}sec"):
        raise ValueError("invalid Hangul section")
    if ext == "hwpx":
        yield from hangul_blocks(events)
        return
    if ext == "pptx" and not root.tag.endswith("}sld"):
        raise ValueError("invalid slide")
    if ext == "pptx" and root.get("show") == "0":
        return
    if ext.startswith("od"):
        if not root.tag.endswith("}document-content"):
            raise ValueError("invalid OpenDocument")
        for event, node in events:
            if event == "end" and node.tag.endswith(("}p", "}h")):
                yield "".join(node.itertext())
                node.clear()
        return
    line = []
    for event, node in events:
        if event != "end":
            continue
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "t":
            line.append(node.text or "")
        elif tag in ("tab", "lineBreak", "br"):
            line.append("\t" if tag == "tab" else "\n")
        elif tag == "p":
            yield "".join(line)
            line.clear()
        node.clear()
    if line:
        yield "".join(line)


def package_lines(raw, ext):
    if not raw.startswith(b"PK\x03\x04"):
        raise ValueError("not a ZIP document")
    with ZipFile(BytesIO(raw)) as package:
        items = package.infolist()
        if len(items) > 2048 or sum(i.file_size for i in items) > 48 * 1024**2:
            raise ValueError("oversized archive")
        names = set()
        for item in items:
            name = item.filename.lower()
            if (name in names or item.flag_bits & 1 or name.endswith("vbaproject.bin")
                    or item.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                raise ValueError("unsupported package")
            names.add(name)
        if ext.startswith("od"):
            if read_part(package, "mimetype", 128).strip() != MIME[ext].encode():
                raise ValueError("wrong document type")
            yield from xml_lines(package, "content.xml", ext)
            return
        if ext == "hwpx":
            if "contents/content.hpf" not in names and "version.xml" not in names:
                raise ValueError("not a Hangul document")
            pattern = r"Contents/section(\d+)\.xml"
        else:
            types = xml.fromstring(read_part(package, "[Content_Types].xml", 512*1024), forbid_dtd=True)
            if not any(t.get("ContentType") == MIME[ext] + ".main+xml" for t in types):
                raise ValueError("invalid office type")
            if ext == "xlsx":
                yield from workbook_lines(raw)
                return
            pattern = r"ppt/slides/slide(\d+)\.xml"
        paths = sorted((int(m[1]), p) for p in package.namelist()
                       if (m := re.fullmatch(pattern, p, re.I)))
        if not paths:
            raise ValueError("no sections")
        for _, path in paths:
            yield from xml_lines(package, path, ext)


def table_rows(cells):
    rows = {}
    for row, col, width, height, lines in sorted(cells, key=lambda cell: cell[:2]):
        rows.setdefault(row, []).append({
            "text": "\n".join(lines).strip(),
            "cols": max(1, min(128, width)),
            "rows": max(1, min(512, height)),
        })
    return list(rows.values())


def extract_text(raw, ext, layout=None):
    if ext == "docx":
        return extract_word(raw)
    if ext == "doc":
        return word_text(raw)
    if ext == "rtf":
        if not raw.startswith(b"{\\rtf") or b"\\objdata" in raw.lower():
            raise ValueError("invalid RTF")
        return rtf_to_text(raw.decode("latin1"))
    if MIME[ext].startswith("text/"):
        return plain(raw)
    if ext == "hwp":
        lines = hwp_lines(raw)
    elif ext == "xls":
        lines = xls_lines(raw)
    else:
        lines = package_lines(raw, ext)
    out = []
    length = 0
    for block in lines:
        if isinstance(block, list):
            rows = table_rows(block)
            if layout is not None:
                layout.append(rows)
            line = "\n".join("\t".join(c["text"].replace("\n", " ") for c in row) for row in rows)
        else:
            line = block.strip(" \r\n")
            if layout is not None and line.strip():
                layout.append(line)
        if line.strip():
            length += len(line) + 1
            if length > LIMIT + 1:
                raise OverflowError()
            out.append(line)
    return "\n".join(out)
