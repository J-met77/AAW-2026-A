#!/usr/bin/env python3
"""One portable entry for the unified analysis, with explicit replay scope.

Frozen original scientific outputs are inputs, not newly refitted CV experiments.
The default recomputes every added integration calculation, replays the frozen
full-data deployment estimator, and verifies the saved evaluation spectra.
No network, manuscript replacement, original-data writes, or submission occurs.
"""
import os
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def invoke(command, records):
    started = time.monotonic()
    print('+ ' + ' '.join(str(s) for s in command), flush=True)
    result = subprocess.run([str(s) for s in command], cwd=str(BASE), check=False)
    records.append({'command':[str(s) for s in command], 'returncode':result.returncode,
                    'seconds':time.monotonic()-started})
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, command)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--verify-only', action='store_true')
    p.add_argument('--build-paper', action='store_true')
    p.add_argument('--tectonic', default='tectonic')
    args = p.parse_args()
    inputs=BASE/'inputs'
    manifest = BASE/'internal/official_input_hashes.json'
    expected=json.loads(manifest.read_text(encoding='utf-8'))['files']
    for row in expected:
        if not (inputs/row['name']).is_file() or sha(inputs/row['name']) != row['sha256']:
            raise RuntimeError('Place unchanged official inputs in inputs/: '+row['name'])
    original={r['name']:sha(inputs/r['name']) for r in expected}
    sources={p.name:sha(p) for p in sorted((BASE/'code').glob('*.py'))}
    records=[]
    out=BASE/'results/integration'
    out.mkdir(parents=True,exist_ok=True)
    py=Path(sys.executable)
    try:
        if not args.verify_only:
            for script in ['q1_anchor.py','q2_evidence.py','q3_compare.py','project_sensory.py','make_tables_figures.py']:
                command=[py,'-B',BASE/'code'/script]
                if script == 'q3_compare.py':
                    command += ['--data-dir',inputs]
                invoke(command,records)
        invoke([py,'-B','-m','unittest','discover','-s','code','-p','test_*.py','-v'],records)
        invoke([py,'-B',BASE/'code/q3_compare.py','--data-dir',inputs,'--verify-only'],records)
        if args.build_paper:
            invoke([py,'-B',BASE/'code/build_paper.py','--compiler',args.tectonic,
                    '--source-list',BASE/'internal/source_list.json'],records)
        if original != {r['name']:sha(inputs/r['name']) for r in expected}:
            raise RuntimeError('Official input bytes changed')
        if sources != {p.name:sha(p) for p in sorted((BASE/'code').glob('*.py'))}:
            raise RuntimeError('Source changed during replay')
        status='pass'
    except Exception:
        status='failed'
        raise
    finally:
        receipt={'status':status,'mode':'verify_saved_results' if args.verify_only else 'recompute_unified_additions',
                 'scope':'Same 250 already-explored beers; frozen historical OOF/CV outputs are inputs, not newly refitted by this entry.',
                 'created_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
                 'python':sys.version,'steps':records,'official_inputs_sha256':original,'source_sha256':sources,
                 'no_external_validation_or_submission':True}
        name='verification.json' if args.verify_only else 'replay.json'
        (out/name).write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Unified analysis: '+status)


if __name__=='__main__': main()
