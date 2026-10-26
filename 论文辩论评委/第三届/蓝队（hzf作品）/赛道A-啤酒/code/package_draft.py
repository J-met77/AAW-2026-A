#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Package the private draft and derived results, never official raw attachments.
Run after model reproduction and document rendering. Requires only stdlib.
"""
import json
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
PAPER = ROOT / 'paper'


def main():
    files = []
    files += [p for p in (ROOT/'code').glob('*')
              if p.is_file() and p.suffix in ['.py', '.txt'] and p.name != '01_eda.py']
    for folder in ['q1', 'q2', 'q3', 'audit']:
        files += [p for p in (ROOT/'output'/folder).rglob('*')
                  if p.is_file() and '__pycache__' not in p.parts
                  and p.suffix not in ['.pyc', '.log'] and p.name != '.DS_Store']
    for name in ['integration_checks.json', 'input_sha256.json', 'reproduce.log',
                 'reproduction_consistency.json', 'ai_annotation_checks.json']:
        p = ROOT/'output'/name
        if p.exists():
            files.append(p)
    for name in ['初稿_v1.md', '初稿_v1_含源码.md', '初稿_v1_排版.typ',
                 '论文证据映射.md', '初稿交付说明.md', '排版检查.json',
                 'AI工具使用详情说明.md', 'AI工具使用详情说明.pdf', 'AI工具使用详情说明_排版.typ',
                 '啤酒风味建模论文_初稿_v1.pdf', '啤酒风味建模论文_初稿_v1.docx']:
        p = PAPER/name
        if not p.is_file():
            raise FileNotFoundError(p)
        files.append(p)
    files = sorted(set(files))
    entries = []
    for p in files:
        rel = p.relative_to(REPO).as_posix()
        if '/附件/' in rel:
            raise AssertionError('Refusing to package official raw input: ' + rel)
        entries.append({'path': rel, 'bytes': p.stat().st_size,
                        'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    manifest = {'type': 'private draft supporting materials',
                'official_raw_attachments_included': False,
                'files': entries}
    manifest_path = PAPER/'支撑材料清单.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    destination = PAPER/'啤酒风味建模_初稿支撑材料.zip'
    with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as archive:
        for p in files + [manifest_path]:
            archive.write(p, p.relative_to(REPO).as_posix())
        archive.writestr('题目/初赛赛题/赛道A/附件/放置官方附件.txt',
                         '请在本目录放置官方1.csv、2.csv、3.xlsx、4.csv、5.csv、6.csv、7.csv、8.xlsx。\n'
                         '包中不重复分发官方原始数据。\n')
        archive.writestr('README.txt',
                         '先阅读赛道A-啤酒/paper/初稿交付说明.md。\n'
                         '放入官方附件后运行：python3 赛道A-啤酒/code/run_all.py\n'
                         '原始0–6评分不可识别；七档表是明确标注的相对等级。\n'
                         '本包仅供本队私有使用，不是已提交版本。\n')
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip() is not None:
            raise AssertionError('ZIP CRC check failed')
        for item in entries:
            if hashlib.sha256(archive.read(item['path'])).hexdigest() != item['sha256']:
                raise AssertionError('Archive checksum mismatch: ' + item['path'])
        raw_names = {'1.csv','2.csv','3.xlsx','4.csv','5.csv','6.csv','7.csv','8.xlsx'}
        if any(Path(n).name in raw_names and '/附件/' in n for n in archive.namelist()):
            raise AssertionError('Raw attachment unexpectedly packaged')
    print(json.dumps({'archive': str(destination.relative_to(REPO)),
                      'files': len(entries), 'bytes': destination.stat().st_size,
                      'crc_and_sha256': 'passed', 'official_raw_data': 'excluded'},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
