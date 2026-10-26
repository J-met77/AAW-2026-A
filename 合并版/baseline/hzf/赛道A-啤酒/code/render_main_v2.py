#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render the integrated v2 main manuscript without changing v1 or experiments.

Use the DSH bundled Python (python-docx/lxml). The already installed native
Python/Typst renders the PDF. PANDOC may override the executable location.
AI-assisted presentation: DeepSeek Harness, gpt-6.1-sol, 2026-10-24.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
PAPER = ROOT / 'paper'
OUT = ROOT / 'output/manuscript_v2'
SOURCE = PAPER / '主稿_v2.md'
STEM = PAPER / '啤酒风味建模论文_主稿_v2'
DEFAULT_PANDOC = '/tmp/mathorcup-pandoc-arm/pandoc-3.8.3-arm64/bin/pandoc'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_text(path, text):
    path.write_text(text, encoding='utf-8')


def pandoc(text, target, args, extra=None):
    command = [args.pandoc, '-f', 'markdown+tex_math_dollars', '-t', target,
               '--resource-path=' + str(PAPER), '--wrap=none',
               '--syntax-highlighting=none'] + (extra or [])
    result = subprocess.run(command, input=text, text=True, capture_output=True,
                            cwd=str(PAPER), check=True)
    if 'Could not convert TeX math' in result.stderr or 'Could not fetch resource' in result.stderr:
        raise RuntimeError('Refusing a math/resource fallback from Pandoc:\n' + result.stderr)
    if result.stderr.strip():
        print(result.stderr.strip())
    return result.stdout


def split_source(text):
    title = re.search(r'^#\s+(.+)$', text, re.M)
    if title is None:
        raise ValueError('Missing title')
    rest = text[title.end():].lstrip()
    headings = list(re.finditer(r'^##\s+(.+)$', rest, re.M))
    first = next((h for h in headings if '摘要' not in h.group(1)), None)
    if first is None:
        raise ValueError('Missing main body')
    return title.group(1), rest[:first.start()].strip(), rest[first.start():].strip()


def source_appendix():
    programs = sorted((ROOT / 'code').rglob('*.py'))
    programs += sorted((ROOT / 'output/audit').glob('*.py'))
    chunks = ['## 附录B 全部实际使用程序\n',
              '以下保留本研究所用计算、审计及呈现程序的完整文本，含历史对照与新主稿入口。'
              '源程序按版面自动折行；可执行原文件、环境及输入指纹另随私有支撑材料保存。'
              '原始赛题数据与公开来源原始缓存不重复收入论文。\n']
    hashes = {}
    for i, path in enumerate(programs, 1):
        relative = path.relative_to(ROOT).as_posix()
        code = path.read_text(encoding='utf-8')
        hashes[str(path.relative_to(REPO))] = digest(path)
        chunks += ['### B.%d %s\n' % (i, relative),
                   '````````python\n' + code.rstrip('\n') + '\n````````\n']
    config = ROOT / 'code/research_v2/protocol.json'
    chunks += ['### B.%d 冻结机器评价协议\n' % (len(programs) + 1),
               '````````json\n' + config.read_text(encoding='utf-8').rstrip('\n') + '\n````````\n']
    hashes[str(config.relative_to(REPO))] = digest(config)
    return '\n'.join(chunks), hashes


def build_reference():
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.oxml.ns import qn
    from docx.enum.style import WD_STYLE_TYPE
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(2.1)
    section.left_margin = section.right_margin = Cm(2.3)
    for name in ['Normal', 'Body Text', 'First Paragraph', 'Compact']:
        try:
            style = document.styles[name]
        except KeyError:
            style = document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = document.styles['Normal']
        style.font.name, style.font.size = 'Times New Roman', Pt(10.5)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '宋体')
        style.paragraph_format.line_spacing = 1.22
        style.paragraph_format.space_after = Pt(5)
    for name, size in [('Title', 18), ('Subtitle', 13), ('Heading 1', 15),
                       ('Heading 2', 13), ('Heading 3', 11)]:
        style = document.styles[name]
        style.font.name, style.font.size = 'Times New Roman', Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '黑体')
        style.paragraph_format.keep_with_next = True
    for name, kind in [('Source Code', WD_STYLE_TYPE.PARAGRAPH),
                       ('Verbatim Char', WD_STYLE_TYPE.CHARACTER)]:
        try:
            style = document.styles[name]
        except KeyError:
            style = document.styles.add_style(name, kind)
        style.font.name, style.font.size = 'Menlo', Pt(7)
    reference = PAPER / '主稿_v2排版参考.docx'
    document.save(str(reference))
    return reference


def finish_docx(path, title):
    from docx import Document
    from docx.enum.section import WD_SECTION_START
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt
    document = Document(str(path))
    for paragraph in document.paragraphs:
        if paragraph.text == title:
            paragraph.style = 'Title'
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif paragraph.text.strip() == '摘要':
            paragraph.style = 'Subtitle'
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    first = next(p for p in document.paragraphs
                 if p.style.name.startswith('Heading') and p.text not in ['摘要', title])
    toc_title = first.insert_paragraph_before('目录')
    toc_title.style = 'Title'
    toc_title.paragraph_format.page_break_before = True
    toc = first.insert_paragraph_before()
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'TOC \\o "1-2" \\h \\z \\u')
    run, text = OxmlElement('w:r'), OxmlElement('w:t')
    text.text = '在 Word 中更新目录域；PDF 已含完整目录。编辑后需重新核对分页。'
    run.append(text)
    field.append(run)
    toc._p.append(field)
    document.add_section(WD_SECTION_START.NEW_PAGE)
    section_paragraph = next(p for p in reversed(document.paragraphs)
                             if p._p.pPr is not None and p._p.pPr.find(qn('w:sectPr')) is not None)
    first._p.addprevious(section_paragraph._p)
    main = document.sections[-1]
    main.footer.is_linked_to_previous = False
    footer = main.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    page_field = OxmlElement('w:fldSimple')
    page_field.set(qn('w:instr'), 'PAGE')
    footer._p.append(page_field)
    start = OxmlElement('w:pgNumType')
    start.set(qn('w:start'), '1')
    main._sectPr.append(start)
    update = OxmlElement('w:updateFields')
    update.set(qn('w:val'), 'true')
    document.settings.element.append(update)
    for table in document.tables:
        table.autofit = True
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(8)
        if table.rows:
            repeat = OxmlElement('w:tblHeader')
            table.rows[0]._tr.get_or_add_trPr().append(repeat)
    for paragraph in document.paragraphs:
        if paragraph.text.startswith('附录B 全部实际使用程序'):
            paragraph.paragraph_format.page_break_before = True
        if paragraph.style.name == 'Source Code':
            paragraph.paragraph_format.line_spacing = 1
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.keep_with_next = False
    document.core_properties.title = title
    document.core_properties.author = ''
    document.core_properties.last_modified_by = ''
    document.save(str(path))


PREFIX = r'''#set page(paper: "a4", margin: (x: 23mm, y: 21mm), numbering: none)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.65em, spacing: 0.65em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 17pt, weight: "bold")
#show heading.where(level: 2): set text(size: 13pt, weight: "bold")
#show heading.where(level: 3): set text(size: 11pt, weight: "bold")
#show heading: set block(above: 1.1em, below: 0.55em)
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8pt)
#show figure: set block(breakable: false)
#show figure.where(kind: table): set block(breakable: true)
#set figure(gap: 0.5em, numbering: none)
#show raw.where(block: true): it => {
  set text(font: ("Menlo", "Songti SC"), size: 6.8pt)
  set par(justify: false, leading: 0.25em, spacing: 0pt)
  block(width: 100%, breakable: true)[
    #for row in it.text.split("\n") {
      text(row.clusters().chunks(100).map(part => part.join()).join("\u{200b}"))
      linebreak()
    }
  ]
}
#let horizontalrule = line(length: 100%, stroke: 0.5pt)
#let sect = sym.inter
'''


def compile_pdf(typfile, destination, args):
    env = os.environ.copy()
    env['PYTHONPATH'] = args.typst_packages
    program = ('import typst,sys; typst.compile(sys.argv[1],output=sys.argv[2],'
               'root=sys.argv[3],font_paths=["/System/Library/Fonts",'
               '"/System/Library/Fonts/Supplemental"])')
    result = subprocess.run([args.typst_python, '-c', program, str(typfile), str(destination), str(ROOT)],
                            env=env, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError('Typst compilation failed:\n' + result.stderr)
    if result.stderr.strip():
        print(result.stderr.strip())


def render_notice(args):
    source = PAPER / 'AI工具使用详情说明_主稿v2.md'
    text = source.read_text(encoding='utf-8')
    typfile = PAPER / 'AI工具使用详情说明_主稿v2_排版.typ'
    pdf = PAPER / 'AI工具使用详情说明_主稿v2.pdf'
    prefix = PREFIX.replace('numbering: none)', 'numbering: "1", number-align: center)', 1)
    write_text(typfile, prefix + '\n' + pandoc(text, 'typst', args))
    compile_pdf(typfile, pdf, args)
    return {'source': str(source.relative_to(ROOT)), 'source_sha256': digest(source),
            'pdf': str(pdf.relative_to(ROOT)), 'pdf_sha256': digest(pdf)}


def check_links(text):
    outside_code = re.sub(r'(?ms)^(`{3,})[^\n]*\n.*?^\1\s*$', '', text)
    paths = []
    for target in re.findall(r'\]\(<?([^\s)>]+)>?\)', outside_code):
        if re.match(r'^(?:https?://|mailto:|#)', target):
            continue
        local = target.split('#', 1)[0]
        path = (PAPER / local).resolve()
        if not path.exists():
            raise AssertionError('Broken manuscript link: ' + target)
        paths.append(str(path.relative_to(REPO)))
    return sorted(set(paths))


def check_pdf_and_docx(pdf, docx, args):
    env = os.environ.copy()
    env['PYTHONPATH'] = args.typst_packages
    program = r'''import json,re,sys
from pypdf import PdfReader,PdfWriter
pdf,reading,extracted=sys.argv[1:]
reader=PdfReader(pdf)
pages=[p.extract_text() or '' for p in reader.pages]
starts=[i for i,p in enumerate(pages) if i>1 and re.sub(r'\s+','',p).startswith('附录B全部实际使用程序')]
if len(starts)!=1: raise AssertionError('Cannot uniquely locate source appendix: '+str(starts))
start=starts[0]
if not 0<start-2<=30: raise AssertionError('Body/reference/short appendix exceeds 30 pages')
if '关键词' not in pages[0] or '目录' not in pages[1]: raise AssertionError('Invalid cover/TOC layout')
if any(not re.sub(r'\s+','',p) for p in pages): raise AssertionError('Empty PDF page')
if not re.sub(r'\s+','',pages[2]).endswith('1'): raise AssertionError('Body page numbering does not start at 1')
writer=PdfWriter()
for p in reader.pages[:start]: writer.add_page(p)
writer.add_metadata({'/Title':'啤酒风味建模论文 主稿v2 正文阅读版','/Author':''})
with open(reading,'wb') as output: writer.write(output)
with open(extracted,'w',encoding='utf-8') as output: output.write('\n\n'.join('【PDF第%d页】\n%s'%(i+1,p) for i,p in enumerate(pages[:start])))
print(json.dumps({'pdf_pages':len(pages),'reading_pdf_pages':start,'front_matter_pages':2,'main_plus_reference_and_short_appendix_pages':start-2,'source_appendix_start_pdf_page':start+1,'source_appendix_pages':len(pages)-start,'nonempty_pages':len(pages)},ensure_ascii=False))
'''
    reading = STEM.with_name(STEM.name + '_正文.pdf')
    extracted = OUT / '正文PDF提取.txt'
    result = subprocess.run([args.typst_python, '-c', program, str(pdf), str(reading), str(extracted)],
                            env=env, text=True, capture_output=True, check=True)
    checks = json.loads(result.stdout)
    with zipfile.ZipFile(docx) as archive:
        if archive.testzip() is not None:
            raise AssertionError('DOCX CRC failure')
        xml = archive.read('word/document.xml').decode('utf-8')
        checks['docx_native_math_elements'] = xml.count('<m:oMath>')
        checks['docx_embedded_images'] = sum(n.startswith('word/media/') for n in archive.namelist())
        checks['docx_tables'] = xml.count('<w:tbl>')
        checks['docx_sections'] = xml.count('<w:sectPr')
        if checks['docx_native_math_elements'] < 10 or checks['docx_sections'] != 2:
            raise AssertionError('Missing native math or document sections')
        if 'b612-lp' in archive.read('docProps/core.xml').decode('utf-8'):
            raise AssertionError('Author metadata is not anonymous')
    return checks, reading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pandoc', default=os.environ.get('PANDOC', DEFAULT_PANDOC))
    parser.add_argument('--typst-python', default='/usr/bin/python3')
    parser.add_argument('--typst-packages', default='/tmp/mathorcup-render-deps')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    ai_notice = render_notice(args)
    text = SOURCE.read_text(encoding='utf-8')
    source_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()
    links = check_links(text)
    title, abstract, body = split_source(text)
    appendix, program_hashes = source_appendix()
    full = text + '\n\n' + appendix
    write_text(PAPER / '主稿_v2_含源码.md', full)
    reference = build_reference()
    docx, pdf = STEM.with_suffix('.docx'), STEM.with_suffix('.pdf')
    pandoc(full, 'docx', args, ['-o', str(docx), '--reference-doc=' + str(reference)])
    finish_docx(docx, title)
    document = PREFIX + '\n#set heading(outlined: false)\n'
    document += pandoc('# ' + title + '\n\n' + abstract, 'typst', args)
    document += '\n#pagebreak()\n#set heading(outlined: true)\n#outline(title: [目录], depth: 2, indent: 1em)\n'
    document += '\n#pagebreak()\n#set page(numbering: "1", number-align: center)\n#counter(page).update(1)\n'
    document += pandoc(body, 'typst', args)
    document += '\n#if sys.inputs.at("body-only", default: "false") != "true" [\n'
    document += '\n#pagebreak()\n#set heading(outlined: false)\n'
    document += pandoc(appendix, 'typst', args)
    document += '\n]\n'
    typfile = PAPER / '主稿_v2_排版.typ'
    write_text(typfile, document)
    compile_pdf(typfile, pdf, args)
    checks, reading = check_pdf_and_docx(pdf, docx, args)
    if digest(SOURCE) != source_hash:
        raise AssertionError('Writer changed source during rendering; rerender the final snapshot')
    for relative, expected in program_hashes.items():
        if digest(REPO / relative) != expected:
            raise AssertionError('Program changed while rendering: ' + relative)
    checks.update(status='pass', source=str(SOURCE.relative_to(ROOT)), source_sha256=source_hash,
                  renderer_sha256=digest(Path(__file__)), source_appendix_program_count=len(program_hashes) - 1,
                  source_appendix_hashes=program_hashes, local_link_count=len(links), local_links=links,
                  ai_notice=ai_notice, docx=str(docx.relative_to(ROOT)), pdf=str(pdf.relative_to(ROOT)),
                  reading_pdf=str(reading.relative_to(ROOT)), official_submission=False,
                  scope='Integrated main manuscript; presentation only; not new experiments or external validation.',
                  note='DOCX is editable; Word pagination can differ and its TOC field needs updating after edits.')
    checks['deliverable_sha256'] = {str(p.relative_to(ROOT)): digest(p) for p in [docx, pdf, reading]}
    write_text(PAPER / '主稿_v2排版检查.json', json.dumps(checks, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in checks.items() if k not in ['source_appendix_hashes', 'local_links']},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
