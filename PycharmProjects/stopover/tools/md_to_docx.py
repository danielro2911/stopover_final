#!/usr/bin/env python3
"""Convert the Markdown documents in docs/ into formatted Word files (.docx).

Needs:  pandoc (https://pandoc.org)  and  pip install python-docx
Run:    python tools/md_to_docx.py
The Word files are written next to the Markdown files. The author line contains the tokens
{{AUTHOR}} / {{MATR}} / {{COURSE}} which tools/make_submission.py fills in.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
JOBS = [  # (markdown file, title, landscape)
    ("docs/project-management/Project-Plan.md", "Project Plan and Kanban Board", False),
    ("docs/implementation/Code-Documentation.md", "Code Documentation", False),
    ("docs/implementation/Module-Reference.md", "Module and Endpoint Reference", True),
    ("docs/TECHNICAL_DEBT.md", "Technical Debt and Open Points", True),
    ("docs/GIT_WORKFLOW.md", "Git and GitHub Workflow", False),
]
AUTHOR_LINE = "{{AUTHOR}} · Matr.-Nr. {{MATR}} · {{COURSE}}"
EMOJI = {"👍": "up", "👎": "down", "✨": "", "✔": "", "🎯": ""}


def preprocess(text):
    text = re.sub(r"\A# .*\n+", "", text)              # the first H1 becomes the document title
    for emoji, word in EMOJI.items():
        text = text.replace(emoji, word)
    return text


def set_font(style, name="Arial", size=None, bold=None, color=None):
    style.font.name = name
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), name)
    if size:
        style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if color:
        style.font.color.rgb = RGBColor.from_string(color)


def shade(element_pr, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element_pr.append(shd)


def find_style(doc, style_id):
    """pandoc names styles differently from python-docx expectations, so look them up by id."""
    return next((s for s in doc.styles if s.style_id == style_id), None)


def style_document(doc, title, landscape):
    for sid in ("Normal", "BodyText", "FirstParagraph", "Compact"):
        if (st := find_style(doc, sid)) is not None:
            set_font(st, size=10)
    if (st := find_style(doc, "Title")) is not None:
        set_font(st, size=22, bold=True, color="1F3864")
    for sid, size, color in (("Heading1", 15, "1F3864"), ("Heading2", 12.5, "2F5496"), ("Heading3", 11, "404040")):
        if (st := find_style(doc, sid)) is not None:
            set_font(st, size=size, bold=True, color=color)
    for sid in ("Subtitle", "Author", "Date"):
        if (st := find_style(doc, sid)) is not None:
            set_font(st, size=10, color="595959", bold=False)
    for sid in ("SourceCode", "VerbatimChar"):
        if (st := find_style(doc, sid)) is not None:
            set_font(st, name="Consolas", size=8)
    if (st := find_style(doc, "SourceCode")) is not None:
        shade(st.element.get_or_add_pPr(), "F2F2F2")

    section = doc.sections[0]
    page_w, page_h = Cm(21.0), Cm(29.7)
    if landscape:
        section.orientation = WD_ORIENT.LANDSCAPE
        page_w, page_h = page_h, page_w
    section.page_width, section.page_height = page_w, page_h
    section.left_margin = section.right_margin = Cm(2.0 if not landscape else 1.6)
    section.top_margin = section.bottom_margin = Cm(2.0)
    usable = section.page_width - section.left_margin - section.right_margin

    p = section.footer.paragraphs[0] if section.footer.paragraphs else section.footer.add_paragraph()
    p.text = ""
    run = p.add_run(f"StopOver – {title} – Page ")
    run.font.size, run.font.color.rgb, run.font.name = Pt(8), RGBColor(0x7F, 0x7F, 0x7F), "Arial"
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        r = p.add_run()
        r.font.size, r.font.color.rgb = Pt(8), RGBColor(0x7F, 0x7F, 0x7F)
        if kind:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), kind)
            r._r.append(fc)
        else:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = text
            r._r.append(it)
    p.alignment = 1
    return usable


def style_tables(doc, usable, landscape):
    font_size = Pt(8 if landscape else 8.5)
    for table in doc.tables:
        tbl_pr = table._tbl.tblPr
        for old in tbl_pr.findall(qn("w:tblBorders")):
            tbl_pr.remove(old)
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{edge}")
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "4")
            e.set(qn("w:color"), "BFBFBF")
            borders.append(e)
        tbl_pr.append(borders)
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tbl_pr.append(layout)

        ncols = len(table.columns)
        char_cm = 0.17 if not landscape else 0.155           # rough width of one character at the table font size
        min_w, weights = [], []
        for j in range(ncols):
            texts = [row.cells[j].text for row in table.rows]
            longest_word = max((len(w) for t in texts for w in t.split()), default=1)
            lengths = [len(t) for t in texts]
            min_w.append(Cm(min(longest_word, 18) * char_cm + 0.45))
            weights.append(max(1, 0.5 * max(lengths) + 0.5 * sum(lengths) / len(lengths)))
        free = max(usable - sum(min_w), 0)
        widths = [int(m + free * w / sum(weights)) for m, w in zip(min_w, weights)]
        scale = usable / sum(widths)
        widths = [int(w * scale) for w in widths]
        table.autofit = False
        for i, row in enumerate(table.rows):
            for j, cell in enumerate(row.cells):
                cell.width = widths[j]
                tc_pr = cell._tc.get_or_add_tcPr()
                if i == 0:
                    shade(tc_pr, "DCE6F1")
                for par in cell.paragraphs:
                    par.paragraph_format.space_after = Pt(1)
                    par.paragraph_format.space_before = Pt(1)
                    for run in par.runs:
                        run.font.size = font_size
                        run.font.name = "Arial"
                        if i == 0:
                            run.font.bold = True
            if i == 0:
                trpr = row._tr.get_or_add_trPr()
                header = OxmlElement("w:tblHeader")
                trpr.append(header)
        grid = table._tbl.tblGrid
        for j, col in enumerate(grid.findall(qn("w:gridCol"))):
            col.set(qn("w:w"), str(int(widths[j] / 635)))  # EMU -> twips


def convert(md_path, title, landscape):
    src = ROOT / md_path
    out = src.with_suffix(".docx")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_md = Path(tmp) / "in.md"
        tmp_md.write_text(preprocess(src.read_text(encoding="utf-8")), encoding="utf-8")
        subprocess.check_call([
            "pandoc", str(tmp_md), "-f", "gfm", "-o", str(out), "--shift-heading-level-by=-1",
            "--metadata", f"title=StopOver – {title}", "--metadata", f"author={AUTHOR_LINE}",
        ])
    doc = Document(out)
    usable = style_document(doc, title, landscape)
    style_tables(doc, usable, landscape)
    doc.save(out)
    print("written", out.relative_to(ROOT))


if __name__ == "__main__":
    for job in JOBS:
        convert(*job)
