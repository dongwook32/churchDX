"""Read just the current document text from legacy OLE files."""

import re
import zlib
from io import BytesIO
from struct import unpack_from

import olefile


def open_ole(raw):
    if not raw.startswith(olefile.MAGIC):
        raise ValueError("invalid compound file")
    package = olefile.OleFileIO(BytesIO(raw))
    if any(name.lower() in {"vba", "macros", "_vba_project_cur", "encryptedpackage"}
           for parts in package.listdir(streams=True, storages=True) for name in parts):
        package.close()
        raise ValueError("encrypted or macro-enabled")
    return package


def word_text(raw):
    # MS-DOC 97–2003: FIB, CLX and the current main-story piece table.
    with open_ole(raw) as package:
        data = package.openstream("WordDocument").read()
        signature, version = unpack_from("<HH", data)
        flags = unpack_from("<H", data, 10)[0]
        if signature != 0xA5EC or version < 0xC1 or flags & 0x8100:
            raise ValueError("unsupported Word document")
        table = package.openstream("1Table" if flags & 0x200 else "0Table").read()
    count = unpack_from("<I", data, 76)[0]
    if count > 400000:
        raise OverflowError()
    offset, size = unpack_from("<II", data, 418)
    clx = table[offset:offset + size]
    pos = 0
    while clx[pos] == 1:
        pos += 3 + unpack_from("<H", clx, pos + 1)[0]
    length = unpack_from("<I", clx, pos + 1)[0]
    if clx[pos] != 2 or length < 16 or (length - 4) % 12 or pos + 5 + length > len(clx):
        raise ValueError("invalid piece table")
    n = (length - 4) // 12
    start = pos + 5
    pieces = start + (n + 1) * 4
    result = []
    for i in range(n):
        a, b = unpack_from("<II", clx, start + 4 * i)
        if a >= count:
            break
        if b <= a or (not i and a != 0):
            raise ValueError("invalid range")
        fc = unpack_from("<I", clx, pieces + i * 8 + 2)[0]
        compressed = bool(fc & 0x40000000)
        offset = (fc & 0x3FFFFFFF) // (2 if compressed else 1)
        size = (min(count, b) - a) * (1 if compressed else 2)
        if offset < 32 or offset + size > len(data):
            raise ValueError("invalid text range")
        result.append(data[offset:offset + size].decode("cp1252" if compressed else "utf-16le", "replace"))
    text = re.sub(r"\x13[^\x14\x15]*[\x14\x15]", "", "".join(result))
    return re.sub(r"[\x00-\x06\x08\x0e-\x1f]", "", text.replace("\x07", "\t").replace("\r", "\n"))


def paragraph(data):
    # HWP inline and extended controls occupy eight UTF-16 code units.
    out = bytearray()
    pos = 0
    while pos < len(data):
        value = unpack_from("<H", data, pos)[0]
        if value >= 32:
            out.extend(data[pos:pos + 2])
        elif value in (9, 10, 13, 30, 31):
            out.extend({9: b"\t\0", 10: b"\n\0", 13: b"\n\0"}.get(value, b" \0"))
        pos += 16 if 1 <= value <= 9 or value in (11, 12) or 14 <= value <= 23 else 2
    return out.decode("utf-16le").strip()


def hwp_blocks(data):
    # A TABLE record is followed by sibling LIST_HEADER records for the cells.
    # Paragraphs beneath a cell (including nested tables) belong to that cell.
    pos = 0
    table_level = None
    cells = []
    while pos < len(data):
        record = unpack_from("<I", data, pos)[0]
        tag, level, size = record & 1023, (record >> 10) & 1023, record >> 20
        pos += 4
        if size == 0xFFF:
            size = unpack_from("<I", data, pos)[0]
            pos += 4
        if pos + size > len(data):
            raise ValueError("truncated HWP record")
        if table_level is not None and (level < table_level or (level == table_level and tag != 72)):
            if cells:
                yield cells
            cells = []
            table_level = None
        if tag == 77 and table_level is None:
            table_level = level
        elif tag == 72 and table_level == level and size >= 14:
            col, row, width, height = unpack_from("<4H", data, pos + 6)
            cells.append((row, col, width, height, []))
            if len(cells) > 20000:
                raise ValueError("too many cells")
        elif tag == 67:
            text = paragraph(data[pos:pos + size])
            if cells:
                cells[-1][-1].append(text)
            else:
                yield text
        pos += size
    if cells:
        yield cells


def hwp_lines(raw):
    with open_ole(raw) as package:
        header = package.openstream("FileHeader").read()
        flags = unpack_from("<I", header, 36)[0]
        if not header.startswith(b"HWP Document File") or header[35] != 5 or flags & 0x16:
            raise ValueError("unsupported HWP version, script or protected document")
        sections = sorted(
            (int(p[1][7:]), p) for p in package.listdir()
            if len(p) == 2 and p[0] == "BodyText" and re.fullmatch(r"Section\d+", p[1])
        )
        if not sections:
            raise ValueError("no HWP body")
        remaining = 16 * 1024**2
        for _, path in sections:
            data = package.openstream(path).read()
            if flags & 1:
                inflater = zlib.decompressobj(-15)
                data = inflater.decompress(data, remaining + 1)
                if not inflater.eof:
                    raise ValueError("invalid or oversized HWP section")
            remaining -= len(data)
            if remaining < 0:
                raise ValueError("oversized HWP body")
            yield from hwp_blocks(data)


def xls_lines(raw):
    import xlrd

    with open_ole(raw) as package:
        if not (package.exists("Workbook") or package.exists("Book")):
            raise ValueError("invalid Excel workbook")
    with xlrd.open_workbook(file_contents=raw, on_demand=True, ragged_rows=True) as book:
        for i in range(book.nsheets):
            sheet = book.sheet_by_index(i)
            if sheet.visibility == 0:
                yield sheet.name
                for row in sheet.get_rows():
                    yield "\t".join(str(cell.value) for cell in row)
            book.unload_sheet(i)
