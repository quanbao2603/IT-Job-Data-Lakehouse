"""Rebuild the three front lists of the thesis so caption numbers and page numbers are true.

    python scripts/rebuild_thesis_lists.py out.docx rendered.pdf

DANH MỤC HÌNH ẢNH and DANH MỤC BẢNG are rebuilt from the real captions (their old entries carry
PAGEREF fields whose cached numbers no longer match). MỤC LỤC stays a Word TOC field — only the new
3.10 entries are inserted, and Word replaces them with generated ones on the next field update.
"""
from __future__ import annotations

import copy
import json
import re
import sys

import pdfplumber
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

RIGHT_TAB_TWIPS = 8778


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def front_matter_offset(pdf) -> int:
    """Body pages are numbered from 1; find where the arabic numbering starts."""
    for index, page in enumerate(pdf.pages, 1):
        footer = page.crop((0, page.height - 60, page.width, page.height)).extract_text() or ""
        if footer.strip().isdigit() and footer.strip() == "1":
            return index - 1
    return 0


def roman(number: int) -> str:
    values = [(10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
    out = ""
    for value, symbol in values:
        while number >= value:
            out += symbol
            number -= value
    return out


def toc_pages(pdf) -> set[int]:
    """Pages whose first line is "MỤC LỤC": they list every heading and must never be matched."""
    found = set()
    for index, page in enumerate(pdf.pages):
        first = clean((page.extract_text() or "").split("\n")[0])
        if first == "MỤC LỤC":
            found.add(index)
    return found


def page_of(pdf, needle: str, start: int = 0, skip: set[int] | None = None) -> int | None:
    needle = clean(needle)[:70]
    skip = skip or set()
    for index in range(start, len(pdf.pages)):
        if index in skip:
            continue
        text = clean(pdf.pages[index].extract_text() or "")
        if needle and needle in text:
            return index + 1
    return None


def tabbed_entry(template: Paragraph, text: str, page: int | None) -> Paragraph:
    element = copy.deepcopy(template._p)
    for child in list(element):
        if child.tag in (qn("w:r"), qn("w:hyperlink")):
            element.remove(child)
    paragraph = Paragraph(element, template._parent)
    # one trusted tab stop with dot leader, matching the original entries
    tabs = OxmlElement("w:tabs")
    tab = OxmlElement("w:tab")
    tab.set(qn("w:val"), "right")
    tab.set(qn("w:leader"), "dot")
    tab.set(qn("w:pos"), str(RIGHT_TAB_TWIPS))
    tabs.append(tab)
    paragraph._p.get_or_add_pPr().append(tabs)
    run = paragraph.add_run(text)
    paragraph.add_run("\t")
    number = paragraph.add_run("" if page is None else str(page))
    for item in (run, number):
        item.font.size = None
    return paragraph


def replace_list(doc, heading_text: str, stop_heading: str, entries: list[tuple[str, int]]):
    heading = None
    for paragraph in doc.paragraphs:
        if paragraph.text.strip() == heading_text and paragraph.style.name == "Heading 1":
            heading = paragraph
            break
    if heading is None:
        raise LookupError(heading_text)

    template = None
    doomed = []
    node = heading._p.getnext()
    while node is not None:
        paragraph = Paragraph(node, heading._parent)
        if paragraph.style.name == "Heading 1" and paragraph.text.strip() == stop_heading:
            break
        if paragraph.style.name.startswith("toc"):
            doomed.append(paragraph)
            template = template or paragraph
        node = node.getnext()
    for paragraph in doomed:
        paragraph._p.getparent().remove(paragraph._p)
    if template is None:
        raise LookupError("no toc paragraph to clone under " + heading_text)

    current = heading
    for text, page in entries:
        entry = tabbed_entry(template, text, page)
        current._p.addnext(entry._p)
        current = entry


def build_toc(doc, pdf_path: str) -> None:
    heading = None
    for paragraph in doc.paragraphs:
        if paragraph.text.strip() == "MỤC LỤC" and not paragraph.style.name.startswith("toc"):
            heading = paragraph
            break
    if heading is None:
        return
    template = None
    doomed = []
    node = heading._p.getnext()
    while node is not None:
        paragraph = Paragraph(node, heading._parent)
        if paragraph.style.name == "Heading 1" and paragraph.text.strip() == "DANH MỤC HÌNH ẢNH":
            break
        if paragraph.style.name.startswith("toc"):
            template = template or paragraph
            doomed.append(paragraph)
        node = node.getnext()
    for paragraph in doomed:
        paragraph._p.getparent().remove(paragraph._p)
    if template is None:
        return

    levels = {"Heading 1": "toc 1", "Heading 2": "toc 2", "Heading 3": "toc 3"}
    entries = []
    with pdfplumber.open(pdf_path) as pdf:
        offset = front_matter_offset(pdf)
        skip = toc_pages(pdf)
        cursor = offset
        for paragraph in doc.paragraphs:
            style = paragraph.style.name or ""
            text = paragraph.text.strip()
            if style not in levels or not text or text == "MỤC LỤC":
                continue
            front = text.startswith("DANH MỤC")
            page = page_of(pdf, text, 0 if front else cursor, skip)
            if page is None:
                label = None
            elif front:
                label = roman(page)          # front matter is numbered i, ii, iii…
            else:
                label = page - offset
            if page and not front:
                cursor = max(cursor, page - 1)
            entries.append((text, label, levels[style]))

    current = heading
    for text, label, level in entries:
        entry = tabbed_entry(template, text, label)
        entry.style = doc.styles[level]
        current._p.addnext(entry._p)
        current = entry


def main() -> None:
    path = sys.argv[1]
    pdf_path = sys.argv[2]
    doc = Document(path)

    figure_entries: list[tuple[str, int]] = []
    table_entries: list[tuple[str, int]] = []
    with pdfplumber.open(pdf_path) as pdf:
        offset = front_matter_offset(pdf)
        cursor = offset
        for paragraph in doc.paragraphs:
            style = paragraph.style.name or ""
            text = paragraph.text.strip()
            if style.startswith("toc"):
                continue
            if style in ("Figure Caption", "1H") and text.startswith("Hình"):
                page = page_of(pdf, text, cursor)
                if page:
                    cursor = page - 1
                    figure_entries.append((clean(text), page - offset))
            elif style in ("Report Table Caption", "Table Caption") and text.startswith("Bảng"):
                page = page_of(pdf, text, max(0, cursor - 1))
                if page:
                    table_entries.append((clean(text), page - offset))

    replace_list(doc, "DANH MỤC HÌNH ẢNH", "DANH MỤC BẢNG", figure_entries)
    replace_list(doc, "DANH MỤC BẢNG", "DANH MỤC TỪ VIẾT TẮT", table_entries)

    # MỤC LỤC: rebuilt from the real headings. The original was a TOC field whose cached entries
    # still show the old order and would duplicate 3.10 on every run, so the entries are generated
    # once here with true page numbers.
    build_toc(doc, pdf_path)

    # let Word refresh fields (page numbers in footers, the TOC field) when the file is opened
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)

    doc.save(path)
    print(json.dumps({"figures": len(figure_entries), "tables": len(table_entries),
                      "pages_offset": offset}, ensure_ascii=False))


if __name__ == "__main__":
    main()
