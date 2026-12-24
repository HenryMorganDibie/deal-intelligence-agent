"""
Render a country report (the block list country_report.build returns) as a PDF.

reportlab is imported inside render() so the API still starts where it is not installed; callers treat the
ImportError as "PDF export is unavailable here" and fall back to the page and the CSV tables.
"""
from __future__ import annotations

import csv
import html
import io
import re

_B = re.compile(r"(&lt;b&gt;|&lt;/b&gt;)")


_ASCII = {"\u20a6": "N", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2026": "..."}


def _safe(text: str) -> str:
    """The built-in PDF fonts cover Latin-1 only. Map the common outside characters (the naira sign, curly quotes), then
    fold the rest to their nearest Latin letters so no box glyph appears."""
    out = "".join(_ASCII.get(ch, ch) for ch in str(text))
    try:
        out.encode("latin-1")
        return out
    except UnicodeEncodeError:
        import unicodedata
        return "".join(ch if ord(ch) < 256 else unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode() for ch in out)


def markup(text: str) -> str:
    """Escape everything, then restore only the <b> emphasis the report builder writes."""
    return _B.sub(lambda m: "<b>" if m.group(0) == "&lt;b&gt;" else "</b>", html.escape(_safe(text), quote=False))


def csv_bytes(rows: list[list]) -> bytes:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue().encode("utf-8")


def render(report: dict) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ink, muted, accent, rule, head = (colors.HexColor(x) for x in ("#16262b", "#5a6b70", "#1f6f5c", "#cdd7d5", "#e3ecea"))
    base = ParagraphStyle("b", fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=ink, spaceAfter=5)
    note = ParagraphStyle("n", parent=base, fontSize=8, leading=11, textColor=muted)
    h1 = ParagraphStyle("h1", parent=base, fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=accent, spaceBefore=12, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=base, fontName="Helvetica-Bold", fontSize=11.5, leading=15, spaceBefore=10, spaceAfter=4)
    title = ParagraphStyle("t", parent=base, fontName="Helvetica-Bold", fontSize=22, leading=27, spaceAfter=8)
    cell = ParagraphStyle("c", parent=base, fontSize=7.8, leading=9.8, spaceAfter=0)
    cellh = ParagraphStyle("ch", parent=cell, fontName="Helvetica-Bold")
    cellr = ParagraphStyle("cr", parent=cell, alignment=2)
    cellhr = ParagraphStyle("chr", parent=cellh, alignment=2)
    width = A4[0] - 36 * mm

    def table(block):
        rows, right, header = block["rows"], set(block.get("right") or []), block.get("header", True)
        cols = max(len(r) for r in rows)
        small = cols >= 7
        data = []
        for i, r in enumerate(rows):
            r = list(r) + [""] * (cols - len(r))
            is_head = header and i == 0
            data.append([Paragraph(markup(c), (cellhr if j in right else cellh) if is_head else (cellr if j in right else cell)) for j, c in enumerate(r)])
        weights = [min(max(max(len(str(r[j])) if j < len(r) else 0 for r in rows), 6), 60) ** 0.75 for j in range(cols)]
        t = Table(data, colWidths=[width * w / sum(weights) for w in weights], repeatRows=1 if header else 0)
        style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, rule),
                 ("TOPPADDING", (0, 0), (-1, -1), 2.5 if small else 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5 if small else 3.5),
                 ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), head))
        t.setStyle(TableStyle(style))
        return t

    def bars(block):
        """A horizontal bar chart drawn as a table: label, a filled cell sized to the value, and the shown figure."""
        top = max([r["value"] for r in block["rows"]] + [1])
        track = width * 0.42
        data = [[Paragraph(markup(block["title"]), cellh), "", ""]]
        for r in block["rows"]:
            fill = max(track * r["value"] / top, 1.5)
            bar = Table([[""]], colWidths=[fill], rowHeights=[5])
            bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), accent)]))
            data.append([Paragraph(markup(r["label"]), cell), bar, Paragraph(markup(r["display"]), cellr)])
        t = Table(data, colWidths=[width * 0.38, track, width - width * 0.38 - track], hAlign="LEFT")
        t.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.3, rule),
                               ("ALIGN", (1, 1), (1, -1), "LEFT"), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                               ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
        return t

    story = [Spacer(1, 14 * mm), Paragraph("Country research report", ParagraphStyle("k", parent=note, fontName="Helvetica-Bold", fontSize=10, textColor=accent)),
             Paragraph(markup(report["title"]), title),
             Paragraph(markup(f"Deal Intelligence. Generated {report.get('generated')}. Every figure carries its source and period, and a figure the sources do not carry is shown as n/a, never estimated."), note),
             Spacer(1, 6 * mm)]
    for blk in report["blocks"]:
        kind = blk["t"]
        if kind == "h":
            story.append(Paragraph(markup(blk["x"]), h1 if blk["l"] == 1 else h2))
        elif kind == "p":
            story.append(Paragraph(markup(blk["x"]), note if blk.get("note") else base))
        elif kind == "ul":
            story += [Paragraph(markup(x), base, bulletText="\u2022") for x in blk["items"]]
        elif kind == "table":
            story += [table(blk), Spacer(1, 4)]
        elif kind == "bars":
            story += [bars(blk), Spacer(1, 4)]
        elif kind == "pb":
            story.append(PageBreak())

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(muted)
        canvas.drawString(18 * mm, 10 * mm, f"Deal Intelligence | {report['title']}")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      title=report["title"], author="Deal Intelligence").build(story, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()
