#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness; session lead; date: 2026-10-25.
# Contributions and verification: paper/AI工具使用详情说明_主稿v2.md; no manual-review claim.
"""Assemble the track-A submission support package into 交付/A2600001附件.zip.

Scope per 官方《论文格式及提交规范》二.4 与赛道A题目要求第2条（支撑材料须含完整可复现源代码）:
程序 + 派生数据 + 结果 + AI工具使用详情说明；官方原始附件一律不入包。
Stdlib only; Python 3.9 compatible.
"""
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]      # 赛道A-啤酒
REPO = ROOT.parent                              # 2026初赛（仓库根）
OUT = REPO / '交付'
PLACEHOLDER = 'A2600001'

EXCLUDE_SUFFIXES = {'.pyc', '.log', '.npz', '.npy', '.joblib'}
EXCLUDE_DIR_NAMES = {'__pycache__', '.mplconfig', 'layout_preview', 'evidence', 'runs'}
Q_RESULT_SUFFIXES = {'.csv', '.json', '.md', '.png', '.pdf', '.svg', '.xlsx'}


def excluded(path):
    if EXCLUDE_DIR_NAMES & set(path.parts):
        return True
    return path.suffix in EXCLUDE_SUFFIXES or path.name == '.DS_Store'


def collect():
    files = []
    code = ROOT / 'code'
    files += [p for p in code.rglob('*') if p.is_file() and not excluded(p)]

    out = ROOT / 'output'
    for name in ('figures', 'tables', 'audit'):
        files += [p for p in (out / name).rglob('*') if p.is_file() and not excluded(p)]
    files += [p for p in out.glob('*.json') if p.is_file()]
    files.append(out / 'summary.md')
    for name in ('q1', 'q2', 'q3'):
        files += [p for p in (out / name).rglob('*')
                  if p.is_file() and not excluded(p) and p.suffix in Q_RESULT_SUFFIXES]

    manuscript = out / 'manuscript_v2'
    files += [p for p in manuscript.iterdir()
              if p.is_file() and (p.suffix == '.json' or p.stem in ('研究路线', '共表达结构'))]

    research = out / 'research_v2'
    files += [p for p in research.iterdir()
              if p.is_file() and p.suffix in {'.md', '.pdf', '.docx', '.typ', '.csv', '.json'}]
    for sub, names in (('q1', ('interface.md', 'report.md', 'interpretation.md')),
                       ('q2', ('report.md',)), ('q3', ('report.md',))):
        files += [research / sub / n for n in names]
    files += [p for p in (research / 'audit').glob('*')
              if p.is_file() and p.suffix in {'.md', '.json'}]

    paper = ROOT / 'paper'
    for name in ('主稿_v2.md', '主稿_v2_含源码.md', '主稿_v2证据映射.md', '主稿_v2审阅.md',
                 '主稿_v2交付说明.md', '主稿_v2排版检查.json',
                 'AI工具使用详情说明_主稿v2.md', 'AI工具使用详情说明_主稿v2.pdf'):
        p = paper / name
        if not p.is_file():
            raise FileNotFoundError(p)
        files.append(p)
    return sorted(set(files))


def main():
    files = collect()
    entries = []
    for p in files:
        rel = p.relative_to(REPO).as_posix()
        if '/附件/' in rel:
            raise AssertionError('Refusing to package official raw input: ' + rel)
        entries.append({'path': rel, 'bytes': p.stat().st_size,
                        'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    manifest = {
        'type': 'track A submission supporting materials (v2 main manuscript)',
        'placeholder_team_id': PLACEHOLDER,
        'note': 'A2600001 为官方规范示例队号；取得真实队号后仅需重命名交付文件，包内容不变。',
        'official_raw_attachments_included': False,
        'file_count': len(entries),
        'files': entries,
    }
    OUT.mkdir(exist_ok=True)
    manifest_path = OUT / '支撑材料清单.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    destination = OUT / (PLACEHOLDER + '附件.zip')
    with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as archive:
        for p in files:
            archive.write(p, p.relative_to(REPO).as_posix())
        archive.write(manifest_path, '支撑材料清单.json')
        archive.writestr('题目/初赛赛题/赛道A/附件/放置官方附件.txt',
                         '请在本目录放置官方1.csv、2.csv、3.xlsx、4.csv、5.csv、6.csv、7.csv、8.xlsx。\n'
                         '包中不重复分发官方原始数据。\n')
    print('files:', len(entries), 'raw bytes:', sum(e['bytes'] for e in entries))
    print('zip:', destination, destination.stat().st_size, 'bytes')
    print('zip sha256:', hashlib.sha256(destination.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
