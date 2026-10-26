#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Render the evidence-based Markdown draft to editable DOCX and typeset PDF.

Run with system Python (native extension compatible):
  PYTHONPATH=/tmp/mathorcup-render-deps /usr/bin/python3 code/render_paper.py
Dependencies: python-docx, pypdf, typst; ARM pandoc executable (PANDOC env).
This is presentation only: it never modifies experiment results or input data.
"""
import os
import re
import json
import subprocess
from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / 'paper'
PANDOC = os.environ.get('PANDOC', '/tmp/mathorcup-pandoc-arm/pandoc-3.8.3-arm64/bin/pandoc')
SOURCE = PAPER / '初稿_v1.md'
STEM = PAPER / '啤酒风味建模论文_初稿_v1'


def pandoc(text, target, extra=None):
    proc = subprocess.run([PANDOC, '-f', 'markdown+tex_math_dollars', '-t', target,
                           '--resource-path=' + str(PAPER), '--wrap=none'] + (extra or []),
                          input=text, text=True, capture_output=True, cwd=str(PAPER))
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    if proc.stderr:
        print(proc.stderr)
    return proc.stdout


def split_source(text):
    title = re.search(r'^#\s+(.+)$', text, re.M)
    if not title:
        raise ValueError('Missing top-level title')
    rest = text[title.end():].lstrip()
    headings = list(re.finditer(r'^##\s+(.+)$', rest, re.M))
    first_main = next((h for h in headings if '摘要' not in h.group(1)), None)
    if first_main is None:
        raise ValueError('Missing main body')
    abstract = rest[:first_main.start()].strip()
    body = rest[first_main.start():].strip()
    return title.group(1), abstract, body


def source_appendix():
    chunks = ['## 附录B 完整可复现程序\n',
              '以下程序随初稿冻结；实验数据为官方附件，不随支撑材料重复分发。'
              '渲染程序只改变呈现形式，不参与模型估计。\n']
    programs = sorted((ROOT / 'code').glob('*.py'))
    programs += sorted((ROOT / 'output/audit').glob('*.py'))
    for path in programs:
        if path.name == '01_eda.py':
            continue  # Superseded exploratory script, not relied on by this draft.
        chunks += ['### ' + str(path.relative_to(ROOT)) + '\n',
                   '```python\n' + path.read_text() + '\n```\n']
    return '\n'.join(chunks)


def build_reference():
    from docx import Document
    from docx.shared import Cm, Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)
    sec.left_margin, sec.right_margin = Cm(2.3), Cm(2.3)
    for name in ['Normal', 'Body Text', 'First Paragraph', 'Compact']:
        try:
            s = doc.styles[name]
        except KeyError:
            continue
        s.font.name = 'Times New Roman'
        s.font.size = Pt(10.5)
        s.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '宋体')
        s.paragraph_format.line_spacing = 1.22
        s.paragraph_format.space_after = Pt(5)
    for name, size in [('Title', 18), ('Heading 1', 15), ('Heading 2', 13), ('Heading 3', 11)]:
        s = doc.styles[name]
        s.font.name = 'Times New Roman'
        s.font.size = Pt(size)
        s.font.color.rgb = __import__('docx').shared.RGBColor(0, 0, 0)
        s.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '黑体')
        s.paragraph_format.keep_with_next = True
    for name in ['Source Code', 'Verbatim Char']:
        try:
            doc.styles[name].font.name = 'Menlo'
            doc.styles[name].font.size = Pt(7)
        except KeyError:
            pass
    path = PAPER / '排版参考.docx'
    doc.save(str(path))
    return path


def finish_docx(path, title):
    from docx import Document
    from docx.enum.section import WD_SECTION_START
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, Cm
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc = Document(str(path))
    for paragraph in doc.paragraphs:
        if paragraph.text == title:
            paragraph.style = 'Title'
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif paragraph.text.strip() == '摘要':
            paragraph.style = 'Subtitle'
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    main = next(p for p in doc.paragraphs if p.style.name.startswith('Heading')
                and '摘要' not in p.text and p.text != title)
    # Two unnumbered front-matter pages, then a new page-numbered section.
    toc_title = main.insert_paragraph_before('目录')
    toc_title.style = 'Title'
    toc_title.paragraph_format.page_break_before = True
    toc = main.insert_paragraph_before()
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'TOC \\o "1-2" \\h \\z \\u')
    r = OxmlElement('w:r')
    t = OxmlElement('w:t')
    t.text = '（在 Word 中更新目录域以显示页码；PDF 已生成完整目录）'
    r.append(t)
    field.append(r)
    toc._p.append(field)
    doc.add_section(WD_SECTION_START.NEW_PAGE)
    paras = doc.paragraphs
    section_paragraph = next(p for p in reversed(paras) if p._p.pPr is not None
                             and p._p.pPr.find(qn('w:sectPr')) is not None)
    main._p.addprevious(section_paragraph._p)
    main_sec = doc.sections[-1]
    main_sec.footer.is_linked_to_previous = False
    foot = main_sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = OxmlElement('w:fldSimple')
    pf.set(qn('w:instr'), 'PAGE')
    foot._p.append(pf)
    pn = OxmlElement('w:pgNumType')
    pn.set(qn('w:start'), '1')
    main_sec._sectPr.append(pn)
    settings = doc.settings.element
    update = OxmlElement('w:updateFields')
    update.set(qn('w:val'), 'true')
    settings.append(update)
    for table in doc.tables:
        table.autofit = True
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(8)
        if table.rows:
            header = OxmlElement('w:tblHeader')
            table.rows[0]._tr.get_or_add_trPr().append(header)
    for p in doc.paragraphs:
        if p.text.startswith('附录B 完整可复现程序'):
            p.paragraph_format.page_break_before = True
        if p.style.name == 'Source Code':
            p.paragraph_format.line_spacing = 1
            p.paragraph_format.space_after = Pt(0)
    doc.core_properties.title = title
    doc.core_properties.author = ''
    doc.core_properties.last_modified_by = ''
    doc.save(str(path))


def render_pdf(title, abstract, body, appendix):
    import typst
    # Pandoc emits mathematical Typst, preserving editable formula semantics in DOCX.
    cover = pandoc('# ' + title + '\n\n' + abstract, 'typst')
    content = pandoc(body, 'typst')
    source = pandoc(appendix, 'typst', ['--syntax-highlighting=none'])
    prefix = r'''#set page(paper: "a4", margin: (x: 23mm, y: 21mm), numbering: none)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.65em, spacing: 0.65em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 17pt, weight: "bold")
#show heading.where(level: 2): set text(size: 13pt, weight: "bold")
#show heading.where(level: 3): set text(size: 11pt, weight: "bold")
#show heading: set block(above: 1.2em, below: 0.6em)
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8pt)
#show figure: set block(breakable: false)
#set figure(gap: 0.5em, numbering: none)
#show raw.where(block: true): it => {
  set text(font: ("Menlo", "Songti SC"), size: 6.8pt)
  set par(justify: false, leading: 0.25em, spacing: 0pt)
  block(width: 100%, breakable: true)[
    #for row in it.text.split("\n") {
      text(row)
      linebreak()
    }
  ]
}
#let horizontalrule = line(length: 100%, stroke: 0.5pt)
// Pandoc 3.8 emits the older name for the intersection math symbol.
#let sect = sym.inter
'''
    document = prefix + '\n#set heading(outlined: false)\n' + cover
    document += '\n#pagebreak()\n#set heading(outlined: true)\n#outline(title: [目录], depth: 2, indent: 1em)\n'
    document += '\n#pagebreak()\n#set page(numbering: "1", number-align: center)\n#counter(page).update(1)\n'
    document += content
    document += '\n#pagebreak()\n' + source
    typfile = PAPER / '初稿_v1_排版.typ'
    typfile.write_text(document)
    typst.compile(str(typfile), output=str(STEM.with_suffix('.pdf')), root=str(ROOT),
                  font_paths=['/System/Library/Fonts', '/System/Library/Fonts/Supplemental'])


def main():
    text = SOURCE.read_text()
    title, abstract, body = split_source(text)
    appendix = source_appendix()
    reference = build_reference()
    full = text + '\n\n' + appendix
    (PAPER / '初稿_v1_含源码.md').write_text(full)
    dest = STEM.with_suffix('.docx')
    pandoc(full, 'docx', ['-o', str(dest), '--reference-doc=' + str(reference)])
    finish_docx(dest, title)
    render_pdf(title, abstract, body, appendix)
    from pypdf import PdfReader
    reader = PdfReader(str(STEM.with_suffix('.pdf')))
    pages = [(p.extract_text() or '') for p in reader.pages]
    starts = [i for i, p in enumerate(pages)
              if re.sub(r'\s+', '', p).startswith('附录B完整可复现程序') and i > 1]
    if not starts:
        raise AssertionError('Cannot locate the standalone source appendix page')
    start = starts[0]
    report = {'pdf_pages': len(pages), 'source_appendix_start_pdf_page': start + 1,
              'main_plus_reference_pages': start - 2,
              'docx_native_math_elements': None}
    if report['main_plus_reference_pages'] > 30:
        raise AssertionError('Main manuscript exceeds the 30-page limit')
    import zipfile
    with zipfile.ZipFile(dest) as z:
        xml = z.read('word/document.xml').decode()
        report['docx_native_math_elements'] = xml.count('<m:oMath>')
    (PAPER / '排版检查.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
