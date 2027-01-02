from base64 import b64decode
from io import BytesIO
from zipfile import ZipFile
from zlib import decompress

from app.documents.formats import MIME

# Synthetic OLE streams (pycfb and xlwt), compressed to avoid binary dependencies.
TEXT = "푸른별모임 장소는 교육관입니다"
OLE = {
    "doc": (
        "eJy7cF7wwcKNUg8Z0IAdAzPDv/+cDGxIYoxAzA7jCED4IPzv////MOH/o2BIgb9ADIo/ZmDcsQAxKxCz"
        "QeP03wC7bRTQHoDyLxMQo8c/KJ9zADEnEHMBMTcQ8wAxLxDzATE/pAhgEARiISAWBmIRIBYFYjEgFgdi"
        "CSCWBGIpIJYGYhkglgViOSCWH01jgwK8WXoQvegnGwhSzaRRgApEB9oBo2CYgoorFTuP7Fmxq+W4AsPS"
        "4z0Hp2xSYAhYq3icYW3r8RObnmziHWgHjoJRMApoBpgEoAxo5c0yYC4ZBQMBghjygbCEQYHBlSEPSBcx"
        "VJKkX4yBlRHWlmQiUg9InQMHhG3AEMKQyJDEkMOQSpK9MMAHNA25PUuMHgUGRIsqHOj7IoYUBhcgncxQ"
        "ypALdAcoHIgFUgxMjKA+FCn2gwEH0SppCgB38Ghl"
    ),
    "hwp": (
        "eJy7cF7wwcKNUg8Z0IAdAzPDv/+cDGxIYoxAzAzjCED4IPzv////MOH/o2BIgb9A/A+KWaBxOQpGDgDl"
        "XyZovoalg1EwcoBHeICCS35yaW5qXomCW2ZOKnpFwMDAyogpNmwAoxrDzf/ODApMFVcqdh7Zs2JXy3EF"
        "hqXHew5O2aTAELBW8TjD2tbjJzY92cQ70C6lDQhiyAfCEgYFBleGPCBdxFBJkn4xYPKApSVmwsrBAFTe"
        "OEATlRPQ9hSgnSEMqQwVQPtJBULAFgjMfiaSdTMwBAPtTQbamwl0Rx6DARn2MzEi5ydi9IDqWW0o2w1o"
        "cw7QDR5AnAgMiVRgDJACxID2g4KSFPvBYDhn6lFANAAAMbryrw=="
    ),
    "xls": (
        "eJztWE1oE0EU/mabtElI001NhVYoa8GqbS/ixUu7KmhPlujFIoKmNgdpSSV4qF6strlVEPSieClU0EOr"
        "5qBWe7AgpAexoqIgCIl68yQoeGizvvc2q6k/0Bxaf5hvmW9e3szb95J5M5mZpwvR/MTtpgJ+QBeqUHSC"
        "qC7TKSpB74MJanccFr06QMXR+KcQDNBAVvvxoPZxDY8hj3cBBm755oiBt1QO4wR6hlJJaw2xW2JIKI6h"
        "k1jhKmkiaJSo6oWPCa8Tvik9Z4V3iua8cCf1zatDWLB72naUsrjXaJG2CPi9d8XmtWi2oQHznMVnLii3"
        "rx+70scTg39nQ7MvjEnQuHUnU8l0YjCPGA3gJD47FvDJm6kPLa1fW70C6b8s19f8Qn/R8AEjcI5KgmcQ"
        "xpMqbjHU+Mve3CLaZcnlYkINvxieeTR7/f5YzsK13PjcpayF+NTGHKYyufns+2yIurmz2Vw2m2sly8PE"
        "/agTOSq5btJ6vXjj47N9fXH7iGhGZAV3HW7i0ODgLFuQceRbi8ttYtEufE7eukHkJuEYZSjVrfGGkrB3"
        "VPqMSWsr+dkueG5vLpO3kJz5sP9ec+advZXk6e7C6dj0K3sCLfS/00/2/IyiQ3WoK5cZM7ZXq9Ka8Ea4"
        "8af1IWCYpdgd99dXdVhCSMSocJdRjzvcldaP7whBQ0NDQ0NDQ0ND4/8B7+V508vnDt7x++GeGvj4wPc6"
        "S1SKf/qSQmPVcABD9Jykg+kepKhO41RF+bMefuW9S63QxrsvZBwk72kMoE/iGKjIN4NOfar8+6zY0KzY"
        "1e9Qsf9iJXGusv+vD1TJ1g=="
    ),
}


def sample(ext):
    if ext in OLE:
        return decompress(b64decode(OLE[ext])), TEXT
    if ext == "rtf":
        return b"{\\rtf1\\ansi Meeting place}", "Meeting place"
    if ext == "xlsx":
        from openpyxl import Workbook

        data = BytesIO()
        book = Workbook()
        book.active["B2"] = TEXT
        book.save(data)
        return data.getvalue(), TEXT
    if ext in ("hwpx", "pptx", "odt", "ods", "odp"):
        data = BytesIO()
        with ZipFile(data, "w") as z:
            if ext == "hwpx":
                z.writestr("version.xml", "<version/>")
                z.writestr("mimetype", MIME[ext])
                z.writestr("Contents/section0.xml", f"""<hs:sec xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section"
                     xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph">
                     <hp:p><hp:run><hp:t>{TEXT}</hp:t></hp:run></hp:p>
                     <hp:p><hp:run><hp:tbl>
                       <hp:tr><hp:tc><hp:p><hp:t>예배 순서</hp:t></hp:p><hp:cellSpan colSpan="2" rowSpan="1"/></hp:tc></hp:tr>
                       <hp:tr><hp:tc><hp:p><hp:t>말씀</hp:t></hp:p></hp:tc><hp:tc><hp:p><hp:t>오전 11시</hp:t></hp:p></hp:tc></hp:tr>
                     </hp:tbl></hp:run></hp:p></hs:sec>""")
            elif ext == "pptx":
                z.writestr("[Content_Types].xml", f'<Types><Override ContentType="{MIME[ext]}.main+xml"/></Types>')
                z.writestr("ppt/slides/slide1.xml", f'<p:sld xmlns:p="urn:p" xmlns:a="urn:a"><a:p><a:r><a:t>{TEXT}</a:t></a:r></a:p></p:sld>')
            else:
                z.writestr("mimetype", MIME[ext])
                z.writestr("content.xml", f'<o:document-content xmlns:o="urn:o" xmlns:t="urn:t"><t:p>{TEXT}</t:p></o:document-content>')
        return data.getvalue(), TEXT
    return TEXT.encode("cp949" if ext == "csv" else "utf-16" if ext == "tsv" else "utf-8"), TEXT
