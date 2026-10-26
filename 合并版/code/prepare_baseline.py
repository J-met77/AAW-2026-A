#!/usr/bin/env python3
"""Freeze existing scientific assets without retraining or touching the originals.

The exported miniature tree retains the original baseline's relative paths.
Official data and large fitted estimators are deliberately not copied. A manifest
records provenance and byte hashes; historical audit receipts do not audit the
new combined analysis. Python 3.9+.
"""
import argparse
import hashlib
import json
import platform
import shutil
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selected(source):
    root = source / '赛道A-啤酒'
    files = set()
    # Original code is retained unchanged, including computational dependencies.
    files.update((root / 'code').glob('*.py'))
    files.update((root / 'code').glob('requirements*.txt'))
    files.update((root / 'code/research_v2').glob('*.py'))
    files.update((root / 'code/research_v2').glob('*.json'))
    files.update((root / 'code/research_v2').glob('requirements*.txt'))
    files.add(root / 'code/research_v2/README.md')
    # Complete machine evidence for claims actually reused in the new analysis.
    for group in ('q1', 'q2', 'q3', 'audit'):
        for folder in (root / ('output/' + group), root / ('output/research_v2/' + group)):
            for path in folder.glob('*'):
                if path.is_file() and (path.suffix in ('.csv', '.json', '.npz', '.md', '.py')
                                       or path.name.endswith('.csv.gz')):
                    files.add(path)
    evidence = root / 'output/research_v2/evidence'
    for path in evidence.glob('*'):
        if path.is_file() and path.suffix in ('.csv', '.json', '.md'):
            files.add(path)
    for name in ('baseline_manifest.json', 'verification_checks.json', 'reproduction_checks.json'):
        files.add(root / 'output/research_v2' / name)
    for name in ('研究升级v2-评价协议.md',):
        files.add(source / 'docs' / name)
    return sorted(p for p in files if p.is_file())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--destination', type=Path, default=BASE / 'baseline/hzf')
    parser.add_argument('--refresh-snapshot', action='store_true',
                        help='Replace only this generated snapshot from the immutable source commit')
    args = parser.parse_args()
    source, destination = args.source.resolve(), args.destination.resolve()
    if source == destination or source in destination.parents:
        raise ValueError('Destination must not be inside the source repository')
    revision = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    items = []
    for path in selected(source):
        relative = path.relative_to(source)
        target = destination / relative
        # Reading live output while another session reruns it can capture a
        # partial ZIP/NPZ. Freeze tracked bytes from an immutable Git revision.
        data = subprocess.check_output(['git', '-C', str(source), 'show',
                                        revision + ':' + relative.as_posix()])
        sha = hashlib.sha256(data).hexdigest()
        if target.exists() and digest(target) != sha and not args.refresh_snapshot:
            raise RuntimeError('Different generated snapshot: use --refresh-snapshot after review: ' + str(target))
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or digest(target) != sha:
            target.write_bytes(data)
        items.append({'path': relative.as_posix(), 'sha256': sha, 'bytes': len(data)})
    manifest = {'source_git_revision': revision, 'export_mode': 'immutable_git_objects',
                'competition_snapshot_revision': 'd4d76f6d5366a0e83d05d9d1abc8dfe36a3d5929',
                'source_role': 'hzf v2 computational evidence underlying hzf v3 manuscript',
                'historical_receipts_are_not_new_analysis_tests': True,
                'official_data_included': False, 'trained_estimators_included': False,
                'python_export_environment': platform.python_version(), 'files': items}
    out = destination / 'SOURCE_MANIFEST.json'
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
    if out.exists() and out.read_text(encoding='utf-8') != text and not args.refresh_snapshot:
        raise RuntimeError('Refusing to change existing source manifest without explicit refresh')
    out.write_text(text, encoding='utf-8')
    print(json.dumps({'destination': str(destination), 'files': len(items),
                      'bytes': sum(x['bytes'] for x in items)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
