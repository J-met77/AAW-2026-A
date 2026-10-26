#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Render the factual tool-use record; no model estimation or result changes."""
from pathlib import Path
import typst
from render_paper import pandoc

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / 'paper'


def main():
    source = PAPER / 'AI工具使用详情说明.md'
    content = pandoc(source.read_text(), 'typst')
    prefix = r'''#set page(paper: "a4", margin: (x: 23mm, y: 21mm), numbering: "1", number-align: center)
#set text(font: ("Songti SC", "Times New Roman"), size: 10.5pt, lang: "zh")
#set par(justify: true, leading: 0.65em, spacing: 0.65em)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 17pt, weight: "bold")
#show heading.where(level: 2): set text(size: 13pt, weight: "bold")
#set table(inset: 4pt, stroke: 0.35pt + rgb("bbbbbb"))
#show table: set text(size: 8.5pt)
#set figure(numbering: none)
#let sect = sym.inter
'''
    target = PAPER / 'AI工具使用详情说明_排版.typ'
    target.write_text(prefix + content)
    typst.compile(str(target), output=str(PAPER / 'AI工具使用详情说明.pdf'),
                  root=str(ROOT), font_paths=['/System/Library/Fonts'])
    print('AI use record PDF created')


if __name__ == '__main__':
    main()
