"""
A small .xlsx writer: values, formulas, a fixed set of styles, column widths and frozen panes. Enough to ship a
working financial model without adding a spreadsheet library to the API's install. Formulas are written without
cached values and the workbook asks to be recalculated on open, so Excel, LibreOffice and Google Sheets compute them.
"""
from __future__ import annotations

import io
import zipfile
from typing import Any, Optional
from xml.sax.saxutils import escape

# name -> (font id, fill id, numFmt id, bold border-bottom)
_FONTS = ['<font><sz val="10"/><name val="Arial"/></font>',
          '<font><b/><sz val="10"/><name val="Arial"/></font>',
          '<font><sz val="10"/><color rgb="FF0000FF"/><name val="Arial"/></font>',
          '<font><b/><sz val="14"/><name val="Arial"/></font>',
          '<font><i/><sz val="9"/><color rgb="FF666666"/><name val="Arial"/></font>',
          '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Arial"/></font>']
_FILLS = ['<fill><patternFill patternType="none"/></fill>', '<fill><patternFill patternType="gray125"/></fill>',
          '<fill><patternFill patternType="solid"><fgColor rgb="FFF2F2F2"/><bgColor indexed="64"/></patternFill></fill>',
          '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF7DC"/><bgColor indexed="64"/></patternFill></fill>',
          '<fill><patternFill patternType="solid"><fgColor rgb="FF13202E"/><bgColor indexed="64"/></patternFill></fill>']
_NUMFMTS = {164: '#,##0;(#,##0);"-"', 165: '0.0%', 166: '0.00', 167: '0.0"x"', 168: '#,##0.00;(#,##0.00);"-"'}
STYLES: dict[str, tuple[int, int, int]] = {
    "default": (0, 0, 0), "bold": (1, 0, 0), "title": (3, 0, 0), "note": (4, 0, 0), "section": (5, 4, 0),
    "header": (1, 2, 1), "num": (0, 0, 164), "num_bold": (1, 0, 164), "num_input": (2, 3, 164),
    "pct": (0, 0, 165), "pct_bold": (1, 0, 165), "pct_input": (2, 3, 165), "dec": (0, 0, 168),
    "dec_bold": (1, 0, 168), "dec_input": (2, 3, 168), "mult": (0, 0, 167), "mult_input": (2, 3, 167),
    "text_input": (2, 3, 0), "int": (0, 0, 1), "int_input": (2, 3, 1), "ratio": (0, 0, 166),
}
_STYLE_IDS = {name: i for i, name in enumerate(STYLES)}


def col_letter(n: int) -> str:
    """1 -> A, 27 -> AA."""
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


class Sheet:
    def __init__(self, name: str):
        self.name = name[:31]
        self.cells: dict[tuple[int, int], tuple[Any, str]] = {}
        self.widths: dict[int, float] = {}
        self.freeze: Optional[tuple[int, int]] = None

    def set(self, row: int, col: int, value: Any, style: str = "default") -> None:
        if value is None:
            if style != "default":
                self.cells[(row, col)] = (None, style)
            return
        self.cells[(row, col)] = (value, style)

    def width(self, col: int, w: float) -> None:
        self.widths[col] = w

    def xml(self) -> str:
        rows: dict[int, list[str]] = {}
        for (r, c), (v, style) in sorted(self.cells.items()):
            ref = f"{col_letter(c)}{r}"
            s = _STYLE_IDS[style]
            if v is None:
                cell = f'<c r="{ref}" s="{s}"/>'
            elif isinstance(v, bool):
                cell = f'<c r="{ref}" s="{s}" t="b"><v>{int(v)}</v></c>'
            elif isinstance(v, (int, float)):
                cell = f'<c r="{ref}" s="{s}"><v>{repr(float(v)) if isinstance(v, float) else v}</v></c>'
            elif isinstance(v, str) and v.startswith("="):
                cell = f'<c r="{ref}" s="{s}"><f>{escape(v[1:])}</f></c>'
            else:
                cell = f'<c r="{ref}" s="{s}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'
            rows.setdefault(r, []).append(cell)
        data = "".join(f'<row r="{r}">{"".join(cells)}</row>' for r, cells in sorted(rows.items()))
        cols = "".join(f'<col min="{c}" max="{c}" width="{w}" customWidth="1"/>' for c, w in sorted(self.widths.items()))
        view = '<sheetView workbookViewId="0" showGridLines="0">'
        if self.freeze:
            r, c = self.freeze
            top = f"{col_letter(c + 1)}{r + 1}"
            view += (f'<pane xSplit="{c}" ySplit="{r}" topLeftCell="{top}" activePane="bottomRight" state="frozen"/>'
                     if c and r else
                     f'<pane ySplit="{r}" topLeftCell="{top}" activePane="bottomLeft" state="frozen"/>' if r else
                     f'<pane xSplit="{c}" topLeftCell="{top}" activePane="topRight" state="frozen"/>')
        view += "</sheetView>"
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<sheetViews>{view}</sheetViews><sheetFormatPr defaultRowHeight="13"/>'
                + (f"<cols>{cols}</cols>" if cols else "") + f"<sheetData>{data}</sheetData></worksheet>")


class Workbook:
    def __init__(self) -> None:
        self.sheets: list[Sheet] = []

    def add(self, name: str) -> Sheet:
        s = Sheet(name)
        self.sheets.append(s)
        return s

    def _styles(self) -> str:
        fmts = "".join(f'<numFmt numFmtId="{i}" formatCode="{escape(f, {chr(34): "&quot;"})}"/>' for i, f in _NUMFMTS.items())
        xfs = "".join(
            f'<xf numFmtId="{n}" fontId="{f}" fillId="{fl}" borderId="{1 if name == "header" else 0}" xfId="0"'
            f'{" applyNumberFormat=" + chr(34) + "1" + chr(34) if n else ""} applyFont="1" applyFill="1"/>'
            for name, (f, fl, n) in STYLES.items())
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<numFmts count="{len(_NUMFMTS)}">{fmts}</numFmts>'
                f'<fonts count="{len(_FONTS)}">{"".join(_FONTS)}</fonts>'
                f'<fills count="{len(_FILLS)}">{"".join(_FILLS)}</fills>'
                '<borders count="2"><border/><border><bottom style="thin"><color rgb="FF999999"/></bottom></border></borders>'
                '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                f'<cellXfs count="{len(STYLES)}">{xfs}</cellXfs>'
                '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')

    def to_bytes(self) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            sheets_ct = "".join(
                f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                for i in range(1, len(self.sheets) + 1))
            z.writestr("[Content_Types].xml",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                       '<Default Extension="xml" ContentType="application/xml"/>'
                       '<Override PartName="/xl/workbook.xml" '
                       'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                       '<Override PartName="/xl/styles.xml" '
                       'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                       f"{sheets_ct}</Types>")
            z.writestr("_rels/.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
                       'Target="xl/workbook.xml"/></Relationships>')
            sheets = "".join(f'<sheet name="{escape(s.name, {chr(34): "&quot;"})}" sheetId="{i}" r:id="rId{i}"/>'
                             for i, s in enumerate(self.sheets, 1))
            z.writestr("xl/workbook.xml",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                       'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                       f'<sheets>{sheets}</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')
            rels = "".join(f'<Relationship Id="rId{i}" '
                           'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                           f'Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(self.sheets) + 1))
            n = len(self.sheets) + 1
            z.writestr("xl/_rels/workbook.xml.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       f'{rels}<Relationship Id="rId{n}" '
                       'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
                       'Target="styles.xml"/></Relationships>')
            z.writestr("xl/styles.xml", self._styles())
            for i, s in enumerate(self.sheets, 1):
                z.writestr(f"xl/worksheets/sheet{i}.xml", s.xml())
        return buf.getvalue()
