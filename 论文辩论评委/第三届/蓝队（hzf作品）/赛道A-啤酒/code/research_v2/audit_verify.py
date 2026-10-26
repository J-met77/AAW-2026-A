#!/usr/bin/python3
"""Independent v2 audit entrypoint. Python3.9, offline, writes only audit/.
Default performs every section. --sections integrity,evidence,q1,q2 allows an
explicitly PARTIAL interim run while another author is still working.
A partial/failed run is never a release certificate. Historical runs are kept.
No author validation receipts are used as numerical evidence.
"""
import sys
sys.dont_write_bytecode = True
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import datetime as dt
import json
import platform
import time
import traceback
import warnings
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
import sklearn
from threadpoolctl import threadpool_limits
from audit_common import ROOT,CODE,OUT,AUDIT,EXPECTED_PROTOCOL,Checks,sha,dump,clean

SECTIONS=['integrity','evidence','q1','q2','q3']
BOUNDARIES=[
    'Same 250 beers after inspecting v1: exploratory reanalysis, not new external/confirmatory validation.',
    'Original per-taster 0–6 ratings and normalization/attendance parameters are not identified; raw output remains NA.',
    'Q1 intervals are marginal processed-response intervals under exchangeability; not joint50 or automatic OOD/missingness guarantees.',
    'Q2 bootstrap frequency is empirical algorithm stability, not causal confidence; full-X reference groups are descriptive/transductive.',
    'Single within-style permutation has limited power; zero/negative loss changes do not prove no dependence.',
    'All five aggregate formulas are unverified; statistical residual bands are not physical identities.',
    'Missing Diacetyl baselines and missing MeSH/nonenal thresholds stay unknown; zero-bound assumptions are not observed certificates.',
    'Chemical feasibility and Pareto membership do not establish optimal brewing, true target style, real stale-hops nonincrease or sensory safety.',
    'New batches/producers, organizer answers, raw individual ratings, blinded tasting and brewing experiments remain unavailable.'
]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sections',default=','.join(SECTIONS))
    args=ap.parse_args();requested=args.sections.split(',')
    if len(requested)!=len(set(requested)) or set(requested)-set(SECTIONS):raise ValueError('Unknown/duplicate section')
    start=time.monotonic();stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    AUDIT.mkdir(parents=True,exist_ok=True)
    selected_sources=set(CODE.glob('audit*.py'))|{CODE/'protocol.json'}
    for section in requested:
        if section in ['q1','q2','q3','evidence']:selected_sources.update(CODE.glob(section+'*.py'))
    before={str(p.relative_to(ROOT)):sha(p) for p in sorted(selected_sources)}
    results={}
    dispatch={}
    from audit_evidence import integrity,evidence
    dispatch.update(integrity=integrity,evidence=evidence)
    if 'q1' in requested:
        from audit_q1 import run
        dispatch['q1']=run
    if 'q2' in requested:
        from audit_q2 import run
        dispatch['q2']=run
    if 'q3' in requested:
        from audit_q3 import run
        dispatch['q3']=run
    captured=[]
    with threadpool_limits(limits=1),warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        for section in requested:
            print('Independent audit section:',section,flush=True)
            checks=Checks(section)
            try:dispatch[section](checks)
            except Exception as error:
                checks.check('section_completed_without_exception',False,dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()[-5000:]))
            results[section]=checks.result()
            dump(section+'_checks.json',results[section])
    stable=Checks('audit_runtime')
    stable.check('python39',sys.version_info[:2]==(3,9),sys.version)
    after={str(p.relative_to(ROOT)):sha(p) for p in sorted(selected_sources)}
    stable.check('audited_source_files_unchanged_during_run',before==after,[p for p in before if before[p]!=after.get(p)])
    baseline=json.loads((OUT/'baseline_manifest.json').read_text())
    bad=[p for p,h in baseline['files'].items() if not (ROOT/p).is_file() or sha(ROOT/p)!=h]
    stable.check('all206_preserved_files_unchanged_after_audit',not bad,bad)
    results['audit_runtime']=stable.result()
    warncounts=Counter((w.category.__name__,str(w.message),Path(w.filename).name,w.lineno) for w in captured)
    warning_events=[dict(category=k[0],message=k[1],file=k[2],line=k[3],count=n) for k,n in warncounts.items()]
    failed=[dict(section=s,**row) for s,r in results.items() for row in r['checks'] if row['status']!='passed']
    full=set(requested)==set(SECTIONS)
    status='failed' if failed else ('passed' if full else 'partial')
    result=dict(status=status,complete_audit=full,requested_sections=requested,protocol_sha256=EXPECTED_PROTOCOL,
                scope='Independent arithmetic/replay/code-isolation audit; not independent physical/scientific validation.',
                timestamp_utc=stamp,command=[sys.executable]+sys.argv,seconds=time.monotonic()-start,
                check_count=sum(r['check_count'] for r in results.values()),failure_count=len(failed),failures=failed,
                sections=results,unresolved_real_world_gates=BOUNDARIES,source_sha256=before,
                versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,sklearn=sklearn.__version__),
                independent_runtime_warnings=warning_events,authors_validation_receipts_used=False)
    dump('runs/'+stamp+'.json',result);dump('checks.json',result)
    report=['# v2 独立审计','', '**状态：%s。** %s'%(status.upper(),'全部五部分实测完成。' if full else '仅显式选定部分；不是最终准出。'),
            '', '- 协议 SHA256：`'+EXPECTED_PROTOCOL+'`。',
            '- 检查数 %d；失败 %d；耗时 %.2f 秒。'%(result['check_count'],len(failed),result['seconds']),
            '- 不调用或照抄作者 validate；独立使用原附件、保存预测/模型/抽样映射、重新拟合及数学复算。',
            '- [逐项检查](<checks.json>)保留所有实测失败；[历史运行](<runs/'+stamp+'.json>)不覆盖旧失败。',
            '', '|部分|状态|逐项数|','|---|---|---:|']
    for section,r in results.items():report.append('|%s|%s|%d|'%(section,r['status'],r['check_count']))
    report.extend(['','## 独立重算主数字',''])
    for section,r in results.items():
        if r['independent_numbers']:report.extend(['### '+section,'','```json',json.dumps(clean(r['independent_numbers']),ensure_ascii=False,indent=2),'```',''])
    report.extend(['## 失败登记',''])
    if failed:
        for r in failed:report.append('- `%s / %s`：%s'%(r['section'],r['check'],json.dumps(clean(r['details']),ensure_ascii=False)))
    else:report.append('本次已执行检查无失败；不代表下列现实门禁解除。')
    report.extend(['','## 仍不可解除的结论边界','']+['- '+b for b in BOUNDARIES]+['','## 范围与限制','',
        '- Q1：复核全部已存OOF/区间/缺失预测、训练状态、内外角色和选择运算；不是第二次完整330次嵌套训练。',
        '- Q2：独立400次bootstrap全候选重拟合、全部重建组及匹配、五折森林与全部列/组置换。',
        '- Q3：独立A/B变换、十配置生成与分布指标、原单位缺陷和全部目标/Pareto/预算选择；不调用作者生成器/核验函数。',
        '- 独立只读核对来源：[原论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/)、[作者资料](https://zenodo.org/records/10653704)、[气味综述](https://www.mdpi.com/2304-8158/14/24/4287)。原始来源缓存不复制进审计或公开上传。'])
    (AUDIT/'report.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    dump('run_manifest.json',{k:v for k,v in result.items() if k not in ['sections','failures']})
    print(json.dumps(dict(status=status,complete_audit=full,checks=result['check_count'],failed=len(failed),seconds=result['seconds']),ensure_ascii=False),flush=True)
    if failed:raise SystemExit(1)


if __name__=='__main__':main()
