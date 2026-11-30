"""Build a table that matches the report's look but has the column count the content needs.

Cloning an existing table only works when the column count is identical: passing four values into a
three-column shell silently drops the fourth column. This rebuilds the grid instead while reusing
the shell's borders, cell margins and paragraph formatting.
"""
from __future__ import annotations

import copy

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.table import Table

TEXT_WIDTH_TWIPS = 8788  # A4 (11906) minus the 1701/1417 twip side margins


def _set(el, **attrs):
    for key, value in attrs.items():
        el.set(qn(f"w:{key}"), str(value))


def build_table(shell: Table, header: list[str], rows: list[list[str]],
                widths: list[float] | None = None) -> Table:
    """widths are fractions of the text width; default splits evenly."""
    ncols = len(header)
    widths = widths or [1 / ncols] * ncols
    total = sum(widths)
    widths = [w / total for w in widths]
    twips = [int(TEXT_WIDTH_TWIPS * w) for w in widths]

    tbl = OxmlElement("w:tbl")
    tbl_pr = copy.deepcopy(shell._tbl.tblPr)
    # fixed layout keeps the widths we set instead of letting Word re-flow them
    layout = OxmlElement("w:tblLayout")
    _set(layout, type="fixed")
    tbl_pr.append(layout)
    width = OxmlElement("w:tblW")
    _set(width, w=TEXT_WIDTH_TWIPS, type="dxa")
    tbl_pr.append(width)
    tbl.append(tbl_pr)

    grid = OxmlElement("w:tblGrid")
    for value in twips:
        col = OxmlElement("w:gridCol")
        _set(col, w=value)
        grid.append(col)
    tbl.append(grid)

    reference_cell = shell.rows[0].cells[0]._tc
    for row_index, values in enumerate([header] + rows):
        tr = OxmlElement("w:tr")
        if row_index == 0:
            header_flag = OxmlElement("w:tblHeader")
            _set(header_flag, val="true")
            tr.append(header_flag)
        cant = OxmlElement("w:cantSplit")
        tr.append(cant)
        for column_index, value in enumerate(values[:ncols]):
            tc = OxmlElement("w:tc")
            tc_pr = OxmlElement("w:tcPr")
            tc_w = OxmlElement("w:tcW")
            _set(tc_w, w=twips[column_index], type="dxa")
            tc_pr.append(tc_w)
            tc.append(tc_pr)
            # borrow the cell's paragraph formatting from the shell so fonts and spacing match
            source_paragraph = copy.deepcopy(reference_cell.findall(qn("w:p"))[0])
            for child in list(source_paragraph):
                if child.tag == qn("w:r"):
                    source_paragraph.remove(child)
            run = OxmlElement("w:r")
            text = OxmlElement("w:t")
            text.set(qn("xml:space"), "preserve")
            text.text = str(value)
            run.append(text)
            source_paragraph.append(run)
            tc.append(source_paragraph)
            tr.append(tc)
        tbl.append(tr)

    return Table(tbl, shell._parent)
