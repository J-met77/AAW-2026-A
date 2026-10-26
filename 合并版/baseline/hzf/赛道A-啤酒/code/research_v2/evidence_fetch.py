#!/usr/bin/python3
"""Read-only public source acquisition; no local data are sent over network.
Python 3.9. All writes stay in output/research_v2/evidence/public/.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'output' / 'research_v2' / 'evidence' / 'public'
ZENODO = 'https://zenodo.org/api/records/10653704'
FILES = [
    'README.txt',
    'Supplemental Files and Figure source files.xlsx',
    'Main Figure Generator.Rmd',
    'Supplemental Figure generator.Rmd',
    'Sensory data quality control - ANOVA on repeated samples.Rmd',
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--proxy', default='http://127.0.0.1:7897')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http': args.proxy, 'https': args.proxy}))
    records = []

    def fetch(url, name, expected_md5=None):
        target = OUT / name
        if target.exists():
            data = target.read_bytes()
            fetched = False
        else:
            request = urllib.request.Request(url, headers={'User-Agent': 'BeerSourceEvidence/1.0 (read-only scientific source audit)'})
            with opener.open(request, timeout=120) as response:
                data = response.read()
            target.write_bytes(data)
            fetched = True
        md5 = hashlib.md5(data).hexdigest()
        if expected_md5 and md5 != expected_md5.split(':')[-1]:
            raise RuntimeError('Public source MD5 mismatch: ' + name)
        record = {'url': url, 'local_file': str(target.relative_to(ROOT)), 'retrieval_date': dt.datetime.now(dt.timezone.utc).isoformat(),
                  'bytes': len(data), 'sha256': digest(data), 'md5': md5, 'zenodo_md5_expected': expected_md5, 'downloaded_this_run': fetched}
        records.append(record)
        print(json.dumps(record, ensure_ascii=False))
        return data

    metadata = json.loads(fetch(ZENODO, 'zenodo_record_10653704.json'))
    for name in FILES:
        item = next(f for f in metadata['files'] if f['key'] == name)
        fetch(item['links']['self'], name, item['checksum'])
    fetch('https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/', 'article_PMC10966102.html')
    (OUT / 'download_manifest.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
