"""Dump paragraph index, style, alignment and text so insertions can be planned by anchor."""
import sys

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

path = sys.argv[1]
doc = Document(path)
body = doc.element.body

index = -1
for child in body.iterchildren():
    if child.tag.endswith("}p"):
        index += 1
        paragraph = Paragraph(child, doc)
        text = paragraph.text.strip().replace("\n", " ")
        style = paragraph.style.name if paragraph.style is not None else "?"
        if text or style.startswith("Heading") or "Caption" in style:
            print(f"{index:>4} | {style:<28} | {text[:120]}")
    elif child.tag.endswith("}tbl"):
        index += 1
        table = Table(child, doc)
        first = " / ".join(c.text.strip()[:22] for c in table.rows[0].cells)
        print(f"{index:>4} | {'[TABLE]':<28} | {len(table.rows)}x{len(table.columns)} :: {first}")
