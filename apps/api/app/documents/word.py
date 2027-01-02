"""Read Word paragraphs and table cells in order without opening embedded resources."""

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from defusedxml import ElementTree as xml

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
WORD = (
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "http://purl.oclc.org/ooxml/wordprocessingml/main",
)


def read_part(package, path, limit):
    info = package.getinfo(path)
    if info.file_size > limit:
        raise ValueError("oversized XML")
    with package.open(info) as part:
        data = part.read(limit + 1)
    if len(data) > limit:
        raise ValueError("oversized XML")
    return data


def extract_word(raw):
    if not raw.startswith(b"PK\x03\x04"):
        raise ValueError("not a DOCX package")
    with ZipFile(BytesIO(raw)) as package:
        items = package.infolist()
        if len(items) > 2048 or sum(i.file_size for i in items) > 100 * 1024**2:
            raise ValueError("oversized package")
        seen = set()
        for item in items:
            name = item.filename.lower()
            if (name in seen or name.endswith("vbaproject.bin") or item.flag_bits & 1
                    or item.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                raise ValueError("unsupported package")
            seen.add(name)
        types = xml.fromstring(
            read_part(package, "[Content_Types].xml", 512 * 1024), forbid_dtd=True
        )
        if not any(
            part.get("PartName") == "/word/document.xml"
            and part.get("ContentType") == DOCX + ".main+xml"
            for part in types.findall(f"{{{PACKAGE}/content-types}}Override")
        ):
            raise ValueError("not a Word document")
        rels = xml.fromstring(
            read_part(package, "_rels/.rels", 512 * 1024), forbid_dtd=True
        )
        if not any(
            rel.get("Target", "").lstrip("/") == "word/document.xml"
            and rel.get("Type", "").endswith("/officeDocument")
            and rel.get("TargetMode", "Internal") == "Internal"
            for rel in rels.findall(f"{{{PACKAGE}/relationships}}Relationship")
        ):
            raise ValueError("missing Word relationship")
        document = read_part(package, "word/document.xml", 12 * 1024**2)

    # Only the document body is indexed. Ignore comments, deleted runs, field
    # instructions and relationships to external resources. DOCX has no fixed pages.
    events = xml.iterparse(BytesIO(document), events=("start", "end"), forbid_dtd=True)
    _, root = next(events)
    ns = next((f"{{{uri}}}" for uri in WORD if root.tag == f"{{{uri}}}document"), None)
    if not ns:
        raise ValueError("missing Word root")
    body = False
    skipped = depth = length = 0
    pieces = []
    for event, node in events:
        tag = node.tag.removeprefix(ns) if node.tag.startswith(ns) else ""
        if event == "start":
            depth += 1
            if depth > 128:
                raise ValueError("nested XML")
            if tag == "body" and depth == 1:
                body = True
            if tag in ("del", "moveFrom"):
                skipped += 1
            continue
        depth -= 1
        if tag == "body" and depth == 0:
            body = False
        if body and not skipped:
            value = ""
            if tag == "t":
                value = node.text or ""
            elif tag in ("br", "cr", "p", "tr"):
                value = "\n"
            elif tag in ("tab", "tc"):
                value = "\t"
            if tag in ("tc", "tr") and pieces and pieces[-1] in ("\t", "\n"):
                pieces.pop()
                length -= 1
            if value:
                length += len(value)
                if length > 200001:
                    raise OverflowError("Word text exceeds 200000 characters")
                pieces.append(value)
        if tag in ("del", "moveFrom"):
            skipped -= 1
        node.clear()
    return "".join(pieces).strip()
