#!/usr/bin/env python3
"""Render v2 Markdown handoffs without touching paper/ or scientific outputs.

Run with the bundled Python (python-docx/lxml). PDF rendering uses the already
available system-Python Typst installation, not a replacement application server.
Paths may be overridden with --pandoc / --typst-python / --typst-packages.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
OUT = WORK / 'output/research_v2'
DEFAULT_PANDOC = '/tmp/mathorcup-pandoc-arm/pandoc-3.8.3-arm64/bin/pandoc'


def reference_docx(path):
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.oxml.ns import qn
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.1)
    sec.left_margin = sec.right_margin = Cm(2.2)
    for name in ['Normal', 'Body Text', 'First Paragraph', 'Compact']:
        try:
            style = doc.styles[name]
        except KeyError:
            continue
        style.font.name = 'Times New Roman'
        style.font.size = Pt(10.5)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '宋体')
        style.paragraph_format.line_spacing = 1.2
        style.paragraph_format.space_after = Pt(5)
    for name, size in [('Title', 18), ('Heading 1', 15), ('Heading 2', 13), ('Heading 3', 11)]:
        style = doc.styles[name]
        style.font.name = 'Times New Roman'
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '黑体')
        style.paragraph_format.keep_with_next = True
    doc.save(str(path))


def finish_docx(path, title):
    from docx import Document
    from docx.shared import Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    doc = Document(str(path))
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(8)
        if table.rows:
            repeat = OxmlElement('w:tblHeader')
            table.rows[0]._tr.get_or_add_trPr().append(repeat)
    footer = doc.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)
    doc.core_properties.title = title
    doc.core_properties.author = ''
    doc.core_properties.last_modified_by = ''
    doc.save(str(path))


def render(source, args):
    source = source.resolve()
    if not source.is_file() or OUT.resolve() not in source.parents:
        raise ValueError('Only Markdown handoffs inside output/research_v2 may be rendered')
    text = source.read_text(encoding='utf-8')
    title = next((s[2:].strip() for s in text.splitlines() if s.startswith('# ')), source.stem)
    stem = source.with_name(source.stem + '_v2')
    reference = OUT / '报告排版参考.docx'
    reference_docx(reference)
    # Both formats consume the same in-memory source snapshot, even if a writer
    # updates the Markdown later. Final rendering is checked against its hash.
    command = [args.pandoc, '-f', 'markdown+tex_math_dollars',
               '--resource-path=' + str(source.parent), '--wrap=none']
    docx_path = stem.with_suffix('.docx')
    subprocess.run(command + ['-o', str(docx_path), '--reference-doc=' + str(reference)],
                   input=text, text=True, cwd=str(source.parent), check=True)
    finish_docx(docx_path, title)
    typst_body = subprocess.run(command + ['-t', 'typst'], cwd=str(source.parent),
                                input=text, text=True, capture_output=True, check=True).stdout
    prefix = r'''#set page(paper: "a4", margin: (x: 22mm, y: 20mm), numbering: "1", number-align: center)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.6em, spacing: 0.6em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 18pt, weight: "bold")
#show heading.where(level: 2): set text(size: 14pt, weight: "bold")
#show heading.where(level: 3): set text(size: 11.5pt, weight: "bold")
#show heading: set block(above: 1.1em, below: 0.6em)
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8pt)
#show figure: set block(breakable: false)
#set figure(gap: 0.5em, numbering: none)
#show raw.where(block: true): set text(font: ("Menlo", "Songti SC"), size: 7pt)
#let horizontalrule = line(length: 100%, stroke: 0.5pt)
#let sect = sym.inter
'''
    typfile = stem.with_suffix('.typ')
    typfile.write_text(prefix + '\n' + typst_body, encoding='utf-8')
    pdf = stem.with_suffix('.pdf')
    code = ('import json,sys,typst; from pypdf import PdfReader; '
            'typst.compile(sys.argv[1],output=sys.argv[2],root=sys.argv[3],'
            'font_paths=["/System/Library/Fonts","/System/Library/Fonts/Supplemental"]); '
            'r=PdfReader(sys.argv[2]); '
            'print(json.dumps({"pdf_pages":len(r.pages),"nonempty_pages":sum(bool(p.extract_text()) for p in r.pages)}))')
    env = os.environ.copy()
    env['PYTHONPATH'] = args.typst_packages
    result = subprocess.run([args.typst_python, '-c', code, str(typfile), str(pdf), str(WORK.parent)],
                            env=env, text=True, capture_output=True, check=True)
    checks = json.loads(result.stdout.strip().splitlines()[-1])
    checks.update(source=str(source.relative_to(WORK)),
                  source_sha256=__import__('hashlib').sha256(text.encode('utf-8')).hexdigest(),
                  renderer_sha256=__import__('hashlib').sha256(Path(__file__).read_bytes()).hexdigest(),
                  docx=str(docx_path.relative_to(WORK)),
                  pdf=str(pdf.relative_to(WORK)), official_submission=False,
                  note='Research handoff, not the teammate manuscript or a signed/submitted competition paper.')
    stem.with_suffix('.render_checks.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(checks, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', nargs='*')
    parser.add_argument('--pandoc', default=os.environ.get('PANDOC', DEFAULT_PANDOC))
    parser.add_argument('--typst-python', default='/usr/bin/python3')
    parser.add_argument('--typst-packages', default='/tmp/mathorcup-render-deps')
    args = parser.parse_args()
    sources = [Path(p) for p in args.sources] or [OUT / '研究升级报告.md', OUT / '论文增补稿.md']
    for source in sources:
        render(source, args)


if __name__ == '__main__':
    main()
