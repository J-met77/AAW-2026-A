#!/usr/bin/python3
"""Bounded additional original-source search, Python 3.9; public GET only.
All writes: output/research_v2/evidence/additional_search/. No private data sent.
Does not rerun task1, alter accepted gates, or execute author code/pickle files.
"""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.request
from urllib.parse import urljoin
from lxml import html

TRACK = Path(__file__).resolve().parents[2]
ROOT = TRACK.parent
BASE = TRACK / 'output/research_v2/evidence'
OUT = BASE / 'additional_search'
CACHE = OUT / 'public'
NATURE = 'https://www.nature.com/articles/s41467-024-46346-0'
VERSIONS = 'https://zenodo.org/api/records/10653704/versions'


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--proxy', default='http://127.0.0.1:7897')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    records = []

    def fetch(item):
        url, name, md5_expected, cache_path = item
        target = CACHE / name
        record = {'url': url, 'retrieval_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'file': str(target.relative_to(ROOT)), 'expected_md5': md5_expected}
        try:
            if cache_path is not None and Path(cache_path).is_file():
                target = Path(cache_path)
                data = target.read_bytes()
                record.update(file=str(target.relative_to(ROOT)), mode='reuse_task1_public_cache_read_only')
            elif target.is_file():
                data = target.read_bytes(); record['mode'] = 'reuse_additional_cache'
            else:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http': args.proxy, 'https': args.proxy}))
                req = urllib.request.Request(url, headers={'User-Agent': 'OriginalBeerEvidence/1.0 (read-only source audit)'})
                with opener.open(req, timeout=90) as response:
                    data = response.read()
                    record.update(status=response.status, final_url=response.url, content_type=response.headers.get('Content-Type'))
                target.write_bytes(data); record['mode'] = 'public_GET'
            md5 = hashlib.md5(data).hexdigest()
            record.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), md5=md5)
            if md5_expected and md5 != md5_expected.split(':')[-1]:
                raise ValueError('Checksum mismatch')
            if name.endswith('.pdf') and not data.startswith(b'%PDF'):
                raise ValueError('Expected PDF; response is not a PDF')
            if name.endswith('.xlsx') and not data.startswith(b'PK'):
                raise ValueError('Expected XLSX; response is not a ZIP/XLSX')
            record['success'] = True
        except Exception as exc:
            record.update(success=False, error=type(exc).__name__ + ': ' + str(exc))
        print(json.dumps(record, ensure_ascii=False), flush=True)
        return record

    first = [(NATURE, 'publisher_article.html', None, None), (VERSIONS, 'zenodo_versions.json', None, None)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records.extend(pool.map(fetch, first))
    nature_record = records[0]
    if nature_record['success']:
        tree = html.fromstring((ROOT / nature_record['file']).read_bytes())
    else:
        tree = html.fromstring((BASE / 'public/article_PMC10966102.html').read_bytes())
    links = []
    seen = set()
    for a in tree.xpath('//a[@href]'):
        href = a.get('href')
        if 'MOESM' not in href:
            continue
        url = urljoin(NATURE if nature_record['success'] else 'https://pmc.ncbi.nlm.nih.gov', href)
        if url in seen:
            continue
        seen.add(url)
        links.append({'label': ' '.join(a.text_content().split()), 'url': url})
    write_json('publisher_supplement_links.json', links)
    # Inspect only bounded relevant publisher assets. Do not crawl the web.
    selected = ['MOESM1_ESM.pdf', 'MOESM2_ESM.pdf', 'MOESM3_ESM.pdf', 'MOESM6_ESM.xlsx', 'MOESM11_ESM.pdf', 'MOESM12_ESM.xlsx']
    pending = []
    for suffix in selected:
        found = next((r for r in links if suffix in r['url']), None)
        if found:
            name = found['url'].split('/')[-1].split('?')[0]
            pending.append((found['url'], name, None, None))
        else:
            records.append({'url': None, 'requested_asset': suffix, 'success': False, 'error': 'No exact asset link found in retrieved article'})
    version_path = CACHE / 'zenodo_versions.json'
    versions = json.loads(version_path.read_text(encoding='utf-8')) if records[1]['success'] else None
    if versions:
        version_rows = []
        for record in versions['hits']['hits']:
            version_rows.append({'record_id': record['id'], 'access_right': record['metadata']['access_right'], 'public_files_count': len(record.get('files', [])),
                                 'created': record['created'], 'modified': record['modified'], 'url': record['links']['self_html'],
                                 'action': 'inspect publicly offered files only; no request for restricted access'})
            if record['metadata']['access_right'] != 'open':
                continue
            for f in record.get('files', []):
                if not f['key'].endswith(('.txt', '.Rmd', '.py', '.ipynb')):
                    continue
                old = BASE / 'public' / f['key']
                pending.append((f['links']['self'], '%s_%s' % (record['id'], f['key']), f['checksum'], old if old.exists() else None))
        write_json('zenodo_version_scope.json', {'retrieval_date': '2026-10-23', 'endpoint': VERSIONS, 'total_reported': versions['hits']['total'], 'records': version_rows})
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records.extend(pool.map(fetch, pending))
    write_json('download_manifest.json', records)
    print('DONE: %d successful, %d unsuccessful requests/assets (failures retained as bounded evidence)' % (sum(bool(r['success']) for r in records), sum(not r['success'] for r in records)), flush=True)


if __name__ == '__main__':
    main()
