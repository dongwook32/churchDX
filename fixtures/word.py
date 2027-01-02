"""Fictional Word document for isolated tests."""

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_docx(doctype="", marker=""):
    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_DEFLATED) as package:
        package.writestr(
            "[Content_Types].xml",
            f"""<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
              <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
              <Default Extension="xml" ContentType="application/xml"/>
              <Override PartName="/word/document.xml" ContentType="{DOCX_MIME}.main+xml"/>
            </Types>""",
        )
        package.writestr(
            "_rels/.rels",
            """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
              <Relationship Id="rId1" Target="word/document.xml"
                Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/>
            </Relationships>""",
        )
        package.writestr(
            "word/document.xml",
            f"""{doctype}<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
              <w:body>
                <w:p><w:r><w:t>가상</w:t></w:r><w:r><w:t>안내문</w:t></w:r></w:p>
                <w:p><w:r><w:t>토요일 모임{marker}</w:t></w:r></w:p>
                <w:tbl>
                  <w:tblPr/><w:tblGrid><w:gridCol w:w="2000"/><w:gridCol w:w="2000"/></w:tblGrid>
                  <w:tr>
                    <w:tc><w:p><w:r><w:t>장소</w:t></w:r></w:p></w:tc>
                    <w:tc><w:p><w:r><w:t>교육관</w:t></w:r></w:p></w:tc>
                  </w:tr>
                </w:tbl>
              </w:body>
            </w:document>""",
        )
    return buf.getvalue()
