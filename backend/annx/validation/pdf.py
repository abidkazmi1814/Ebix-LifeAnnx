"""A minimal text-only PDF writer (PDF 1.4, built-in Helvetica), so generating documents needs no extra package.

Enough for the prototype's pre-filled forms and reports: a title, headings and wrapped text lines over as many pages
as needed. Characters outside Latin-1 are replaced.
"""

import textwrap

PAGE_W, PAGE_H, MARGIN, LEADING = 612, 792, 54, 14
WRAP = 92
REPLACE = {"–": "-", "—": "-", "“": '"', "”": '"', "’": "'", "‘": "'", "≤": "<=", "≥": ">=", "✓": "x", "·": "-"}


def _text(s: str) -> str:
    for a, b in REPLACE.items():
        s = s.replace(a, b)
    s = s.encode("latin-1", "replace").decode("latin-1")
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build(title: str, blocks: list[tuple[str, str]], footer: str = "") -> bytes:
    """blocks: (style, text) with style "h" (heading), "p" (paragraph, wrapped) or "kv" ("Label: value")."""
    lines: list[tuple[str, int, str]] = [("F2", 16, title), ("F1", 10, "")]
    for style, text in blocks:
        if style == "h":
            lines += [("F1", 10, ""), ("F2", 12, text)]
        else:
            for part in textwrap.wrap(text, WRAP) or [""]:
                lines.append(("F1", 10, part))
    per_page = (PAGE_H - 2 * MARGIN) // LEADING - 2
    pages = [lines[i:i + per_page] for i in range(0, len(lines), per_page)] or [[]]

    objects: list[bytes] = []
    font1 = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    font2 = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    objects += [b"", b"", font1, font2]  # 1 catalog, 2 pages: filled below
    page_ids = []
    for n, page in enumerate(pages, 1):
        ops = ["BT", f"{MARGIN} {PAGE_H - MARGIN} Td", f"{LEADING} TL"]
        for font, size, text in page:
            ops += [f"/{font} {size} Tf", f"({_text(text)}) Tj", "T*"]
        ops += ["ET", "BT", "/F1 8 Tf", f"{MARGIN} {MARGIN - 20} Td",
                f"({_text(f'{footer}  Page {n} of {len(pages)}'.strip())}) Tj", "ET"]
        stream = "\n".join(ops).encode("latin-1")
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        content_id = len(objects)
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R "
                       b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>" % (PAGE_W, PAGE_H, content_id))
        page_ids.append(len(objects))
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % i for i in page_ids), len(page_ids))

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)
