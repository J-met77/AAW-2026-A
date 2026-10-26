#!/usr/bin/env python3
"""Copy official inputs locally; never ship them or change their bytes."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
NAMES = ('1.csv', '2.csv', '3.xlsx', '4.csv', '5.csv', '6.csv', '7.csv', '8.xlsx')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--destination', type=Path, default=BASE / 'inputs')
    args = p.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    records = []
    for name in NAMES:
        src, dst = args.source / name, args.destination / name
        if not src.is_file():
            raise FileNotFoundError(str(src))
        digest = sha(src)
        if dst.exists() and sha(dst) != digest:
            raise RuntimeError('Different input already exists: ' + str(dst))
        if not dst.exists():
            shutil.copyfile(str(src), str(dst))
        records.append({'name': name, 'sha256': digest, 'bytes': src.stat().st_size})
    # Hashes are metadata, not a copy of private observations.
    out = BASE / 'internal/official_input_hashes.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({'files': records}, ensure_ascii=False, indent=2) + '\n'
    if out.exists() and out.read_text(encoding='utf-8') != text:
        raise RuntimeError('Input manifest would change; investigate first')
    out.write_text(text, encoding='utf-8')
    print('Verified and copied %d unchanged input files.' % len(records))


if __name__ == '__main__':
    main()
