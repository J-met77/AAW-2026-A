#!/usr/bin/env python3
"""Synthetic-only release tests: no official data, training, TeX build or git."""
import copy
import gzip
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import numpy as np
import pandas as pd

import audit_complete_replay as audit
import finalize_joint as release


class SyntheticCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='complete-release-synthetic-')
        # macOS /var can alias /private/var; all fixture paths are resolved.
        self.root = Path(self.temp.name).resolve()

    def tearDown(self):
        self.temp.cleanup()

    def put(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, bytes):
            path.write_bytes(value)
        else:
            path.write_text(value, encoding='utf-8')
        return path

    def make_run(self, name, timing=1.0):
        root = self.root / name
        root.mkdir(parents=True)
        audit.save_json(root / 'q2/summary.json', {
            'elapsed_seconds':timing,'phase_seconds':{'bootstrap':timing},
            'B':249999,'stream_sha256':'a'*64,'stream_bytes':249999*217*50*8,
            'nested':[{'count':249999,'elapsed_seconds':timing}],
            'scientific_seconds':17,'external_validation':False})
        audit.save_json(root / 'module_summaries.json', {
            'q2':{'elapsed_seconds':timing,'phase_seconds':{'null':timing},'B':249999}})
        audit.save_json(root / 'independent_checks.json', {'all_passed':True,'null_sha256':'a'*64})
        (root / 'q2/report.md').write_text('Scientific result=3\nElapsed seconds=%.3f; scientific disclaimer.\n' % timing,
                                          encoding='utf-8')
        (root / 'synthetic_tests.txt').write_text('test_contract ... ok\nRan 48 tests in %.3fs\nOK\n' % timing,
                                                encoding='utf-8')
        pd.DataFrame({'beer':[1,2],'value':[1.0,2.0],'status':['accept','unknown']}).to_csv(root / 'values.csv',index=False)
        np.savez(root / 'arrays.npz',values=np.array([1.,np.nan]),labels=np.array(['a','b']))
        manifest = {'status':'completed','protocol_id':'fixture-v3',
                    'source_sha256':{'code/unified_q1.py':'frozen'},'input_sha256':{'1.csv':'official'},
                    'environment':{'python':'synthetic'},'created_utc':str(timing),'seconds':timing,
                    'steps':[{'step':'q1','status':'completed','seconds':timing}],
                    'modules':['q1','q2','q3','migration'],'external_validation':False}
        self.seal(root,manifest)
        return root

    def seal(self, root, manifest=None):
        manifest = manifest or audit.load_json(root / 'run_manifest.json')
        manifest['artifacts_sha256'] = audit.registered_files(root)
        audit.save_json(root / 'run_manifest.json',manifest)


class ReplayAuditTests(SyntheticCase):
    def test_recursive_normalization_only_two_named_fields(self):
        obj = {'elapsed_seconds':1,'phase_seconds':{'a':2},'created_utc':'scientific',
               'seconds':3,'nested':[{'elapsed_seconds':4,'count':249999,'stream_sha256':'abc'}]}
        result = audit.strip_execution_metadata(obj)
        self.assertEqual(result,{'created_utc':'scientific','seconds':3,
                                 'nested':[{'count':249999,'stream_sha256':'abc'}]})
        self.assertIn('elapsed_seconds',obj)

    def test_full_fixture_replay_accepts_only_timing_changes(self):
        first, second = self.make_run('a',1), self.make_run('b',77)
        report = audit.compare(first,second)
        self.assertEqual(report['status'],'pass',report)
        self.assertEqual(report['difference_count'],0)
        self.assertEqual(report['first_manifest_sha256'],audit.sha256(first/'run_manifest.json'))
        self.assertFalse(report['external_validation'])
        self.assertIn('json_explicit_timing_normalized',report['counts_by_comparison'])

    def test_json_scientific_change_is_rejected_even_with_valid_byte_manifest(self):
        first, second = self.make_run('a'), self.make_run('b')
        data = audit.load_json(second / 'q2/summary.json'); data['B'] = 249998
        audit.save_json(second / 'q2/summary.json',data); self.seal(second)
        report = audit.compare(first,second)
        self.assertEqual(report['status'],'fail')
        self.assertTrue(any('B' in x['reason'] for x in report['differences']))

    def test_null_stream_digest_is_not_metadata(self):
        first, second = self.make_run('a'), self.make_run('b')
        data = audit.load_json(second / 'q2/summary.json'); data['stream_sha256'] = 'b'*64
        audit.save_json(second / 'q2/summary.json',data); self.seal(second)
        self.assertEqual(audit.compare(first,second)['status'],'fail')

    def test_arbitrary_json_created_utc_and_seconds_remain_scientific(self):
        first = self.put('first.json',json.dumps({'created_utc':'a','seconds':1}))
        second = self.put('second.json',json.dumps({'created_utc':'b','seconds':2}))
        with self.assertRaises(ValueError):
            audit.compare_file('science.json',first,second)

    def test_manifest_source_and_input_dictionaries_must_match(self):
        first, second = self.make_run('a'), self.make_run('b')
        manifest = audit.load_json(second/'run_manifest.json')
        manifest['source_sha256']['code/unified_q1.py'] = 'changed'
        manifest['input_sha256']['1.csv'] = 'changed'
        self.seal(second,manifest)
        self.assertEqual(audit.compare(first,second)['status'],'fail')

    def test_byte_tampering_without_manifest_update_is_rejected(self):
        root = self.make_run('a')
        (root / 'values.csv').write_text('changed',encoding='utf-8')
        with self.assertRaises(ValueError):
            audit.validate_run(root)

    def test_report_keeps_scientific_disclaimer_on_timing_line(self):
        first = self.put('first.md','Elapsed seconds=1.000; scientific result=1\n')
        second = self.put('second.md','Elapsed seconds=2.000; scientific result=2\n')
        with self.assertRaises(ValueError):
            audit.compare_file('q2/report.md',first,second)

    def test_test_output_keeps_scientific_test_failures(self):
        first = self.put('first.txt','test_a ... ok\nRan 48 tests in 1.000s\nOK\n')
        second = self.put('second.txt','test_a ... FAIL\nRan 48 tests in 2.000s\nFAILED\n')
        with self.assertRaises(ValueError):
            audit.compare_file('synthetic_tests.txt',first,second)

    def test_fixed_shape_synthetic_benchmark_normalizes_only_two_clocks(self):
        first='Synthetic 250x217x50, 22 styles, B=1000: 0.210s; naive B=249999 projection 52.4s (not real-data timing)\n'
        second='Synthetic 250x217x50, 22 styles, B=1000: 0.901s; naive B=249999 projection 225.2s (not real-data timing)\n'
        self.assertEqual(audit.normalize_text('synthetic_tests.txt',first),
                         audit.normalize_text('synthetic_tests.txt',second))
        for changed in (second.replace('250x217x50','251x217x50'),second.replace('22 styles','23 styles'),
                        second.replace('B=1000:','B=999:'),second.replace('B=249999','B=249998'),
                        second.replace('not real-data timing','real-data timing')):
            self.assertNotEqual(audit.normalize_text('synthetic_tests.txt',first),
                                audit.normalize_text('synthetic_tests.txt',changed))
        # Same text in an ordinary scientific report is not a licensed clock.
        self.assertNotEqual(audit.normalize_text('q2/report.md',first),
                            audit.normalize_text('q2/report.md',second))

    def test_numeric_csv_and_gzip_protocol_tolerance_and_rejection(self):
        a = self.put('a.csv','key,value\nx,1.0\n')
        b = self.put('b.csv','key,value\nx,1.0000000001\n')
        self.assertEqual(audit.compare_file('a.csv',a,b),'csv_protocol_tolerance')
        b.write_text('key,value\nx,1.01\n',encoding='utf-8')
        with self.assertRaises(AssertionError):
            audit.compare_file('a.csv',a,b)
        ga = self.put('a.csv.gz',gzip.compress(a.read_bytes(),mtime=1))
        gb = self.put('b.csv.gz',gzip.compress(a.read_bytes(),mtime=2))
        self.assertEqual(audit.compare_file('a.csv.gz',ga,gb),'csv_protocol_tolerance')

    def test_npz_strings_and_integer_counts_exact(self):
        a,b = self.root/'a.npz',self.root/'b.npz'
        np.savez(a,count=np.array([249999]),labels=np.array(['x']),value=np.array([1.]))
        np.savez(b,count=np.array([249998]),labels=np.array(['x']),value=np.array([1.]))
        with self.assertRaises(AssertionError):
            audit.compare_file('a.npz',a,b)

    def test_optional_saved_verification_is_bound_to_independent_checks(self):
        first, second = self.make_run('a'), self.make_run('b')
        audit.save_json(second/'verification.json',{'status':'pass','checks':audit.load_json(second/'independent_checks.json'),
            'external_validation':False,'created_utc':'execution-time','retrained_by_this_command':False})
        report = audit.compare(first,second)
        self.assertEqual(report['status'],'pass',report)
        self.assertEqual(report['verification_receipts_present'],[False,True])
        bad = audit.load_json(second/'verification.json'); bad['checks']['all_passed'] = False
        audit.save_json(second/'verification.json',bad)
        self.assertEqual(audit.compare(first,second)['status'],'fail')


class ReleaseSafetyTests(SyntheticCase):
    def paper(self, relative='paper'):
        paper = self.root / relative
        self.put(relative+'/main.tex','main')
        for name in release.REQUIRED_SECTIONS:
            self.put(relative+'/sections/'+name+'.tex','chapter '+name)
        return paper

    def test_placeholder_rejection_in_every_chapter(self):
        paper = self.paper()
        release.check_placeholders(paper)
        (paper/'sections/q2.tex').write_text('% RESULT_PENDING',encoding='utf-8')
        with self.assertRaises(ValueError):
            release.check_placeholders(paper)
        (paper/'sections/q2.tex').write_text('% TODO complete later',encoding='utf-8')
        with self.assertRaises(ValueError):
            release.check_placeholders(paper)

    def test_nonempty_delivery_and_old_delivery_rejected(self):
        delivery = self.root/'交付_v3'; delivery.mkdir()
        self.assertEqual(release.check_delivery_dir(delivery,self.root),delivery)
        (delivery/'existing.pdf').write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            release.check_delivery_dir(delivery,self.root)
        with self.assertRaises(ValueError):
            release.check_delivery_dir(self.root/'交付',self.root)
        with self.assertRaises(ValueError):
            release.check_delivery_dir(self.root/'results/new',self.root)

    def test_path_escape_and_symlink_rejected(self):
        with self.assertRaises(ValueError):
            release.inside(self.root,'../escape')
        outside = self.root/'outside'; outside.mkdir()
        (self.root/'linked').symlink_to(outside,target_is_directory=True)
        with self.assertRaises(ValueError):
            release.inside(self.root,'linked/file')

    def test_zip_rawinput_hash_rejected_even_when_renamed(self):
        raw = self.put('safe/disguised.csv',b'official raw attachment full bytes')
        digest = audit.sha256(raw)
        with self.assertRaises(ValueError):
            release.write_archive(self.root/'bad.zip',[raw],self.root,{digest})
        self.assertFalse((self.root/'bad.zip').exists())

    def test_zip_paths_and_derived_xlsx_allowed(self):
        derived = self.put('results/delivery/model.xlsx',b'derived synthetic workbook bytes')
        release.write_archive(self.root/'ok.zip',[derived],self.root,{'0'*64})
        with zipfile.ZipFile(self.root/'ok.zip') as archive:
            self.assertEqual(archive.namelist(),['results/delivery/model.xlsx'])
            self.assertIsNone(archive.testzip())
        raw = self.put('inputs/3.xlsx',b'not even official but still forbidden directory')
        with self.assertRaises(ValueError):
            release.reject_raw_inputs([raw],set(),self.root)

    def test_clean_stage_whitelist_keeps_frozen_fingerprint_and_no_old_results(self):
        root = self.root/'repo'; root.mkdir()
        def write(relative, text):
            path=root/relative; path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(text,encoding='utf-8'); return path
        frozen={}
        for relative in ('code/retrain_common.py','code/test_retrain_common.py',
                         'code/unified_common.py','code/test_unified_common.py',
                         'code/run_unified.py','code/retrain_schema.json','code/unified_protocol.json'):
            frozen[relative]=audit.sha256(write(relative,'synthetic source '+relative))
        for helper in release.HELPERS:
            write('code/'+helper,'synthetic non-training helper '+helper)
        rows=[]
        for i in range(1,9):
            name=str(i)+('.xlsx' if i in (3,8) else '.csv')
            source=write('inputs/'+name,'synthetic attachment '+str(i))
            rows.append({'name':name,'sha256':audit.sha256(source)})
        audit.save_json(root/'internal/official_input_hashes.json',{'files':rows})
        frozen['internal/official_input_hashes.json']=audit.sha256(root/'internal/official_input_hashes.json')
        write('paper_v3/main.tex','main')
        for name in release.REQUIRED_SECTIONS:
            write('paper_v3/sections/'+name+'.tex','chapter '+name)
        write('internal/external_validation/protocol.json','{"status":"not_collected"}')
        write('internal/chemical_sources/source_ledger.json','{"status":"unknown"}')
        write('internal/chemical_sources/__pycache__/cache.pyc','must not copy')
        write('results/old/legacy.csv','must not copy')
        write('baseline/old_science.csv','must not copy')
        manifest={'source_sha256':frozen,'input_sha256':{r['name']:r['sha256'] for r in rows}}
        audit.save_json(root/'results/unified_v3/run_manifest.json',manifest)
        temporary=self.root/'outside-clean-stage';temporary.mkdir()
        with patch.object(release.tempfile,'mkdtemp',return_value=str(temporary)):
            stage,logs=release.create_stage(root,manifest)
        self.assertEqual(stage.parent,temporary.resolve())
        self.assertEqual(stage.stat().st_mode & 0o777,0o700)
        self.assertEqual(stage.parent.stat().st_mode & 0o777,0o700)
        self.assertTrue(logs.is_dir())
        self.assertFalse((stage/'results').exists())
        self.assertFalse((stage/'baseline').exists())
        self.assertFalse((stage/'internal/chemical_sources/__pycache__').exists())
        self.assertEqual(len(list((stage/'inputs').iterdir())),8)
        for relative,digest in frozen.items():
            self.assertEqual(audit.sha256(stage/relative),digest)
        self.assertEqual(audit.load_json(stage/'internal/external_validation/protocol.json')['status'],'not_collected')
        self.assertEqual(audit.load_json(stage/'internal/chemical_sources/source_ledger.json')['status'],'unknown')

    def test_positive_package_whitelist_keeps_network_csv_not_build_pdf_or_raw(self):
        stage=self.root/'support'
        self.make_run('support/results/unified_v3')
        required=('README.md','internal/source_list.json','internal/official_input_hashes.json',
                  'internal/complete_replay_audit.json','metadata/AI工具使用详情_2026-10-27.tex',
                  'metadata/AI工具使用详情_2026-10-27.pdf','metadata/release_status.json',
                  'paper/main.tex','paper/generated_appendix.tex','paper/source_manifest.json',
                  'paper/figure_table_manifest.json','paper/build/full/source_manifest.json',
                  'paper/build/full/verification.json','paper/build/body/verification.json')
        for relative in required:
            self.put('support/'+relative,'synthetic required file')
        for relative in ('paper/tables/q2_network_nodes.csv','paper/tables/q2_network_edges.csv',
                         'paper/tables/q2_full.tex','code/active.py'):
            self.put('support/'+relative,'synthetic allowed file')
        for relative in ('paper/build/full/main.pdf','paper/build/full/main.log',
                         'inputs/1.csv','internal/private_debate.md','code/cache.pyc'):
            self.put('support/'+relative,'must not archive')
        files=release.package_files(stage)
        names={p.relative_to(stage).as_posix() for p in files}
        self.assertTrue({'paper/tables/q2_network_nodes.csv','paper/tables/q2_network_edges.csv'}.issubset(names))
        self.assertNotIn('paper/build/full/main.pdf',names)
        self.assertNotIn('paper/build/full/main.log',names)
        self.assertNotIn('inputs/1.csv',names)
        self.assertNotIn('internal/private_debate.md',names)
        self.assertNotIn('code/cache.pyc',names)

    def test_grade_nan_and_zero(self):
        self.assertIsNone(release.cell_grade(float('nan')))
        self.assertIsNone(release.cell_grade(None))
        self.assertEqual(release.cell_grade(0.0),0)
        self.assertEqual(release.cell_grade(6.0),6)
        for invalid in (-1,7,.5,float('inf')):
            with self.assertRaises(ValueError):
                release.cell_grade(invalid)

    def test_unique_grade_keys_and_ood_contract(self):
        records = []
        for beer in (1,2):
            for target in ('a','b'):
                records.append({'beer':beer,'target':target,'construction':'ecdf_midrank',
                    'delivery_grade':0 if beer==1 else None,'delivery_status':'constructed_hypothesis' if beer==1 else 'withheld_ood',
                    'accepted':beer==1,'center':0.,'lower':0.,'upper':1.,'center_grade':0,
                    'lower_grade':0,'upper_grade':1,'fold':1})
        path = self.root/'grades.csv'
        pd.DataFrame(records).to_csv(path,index=False)
        frame = release.grade_frame(path,n_beers=2,n_targets=2)
        self.assertEqual(frame.iloc[0].delivery_grade,0)
        duplicate = records+[copy.deepcopy(records[0])]
        pd.DataFrame(duplicate).to_csv(path,index=False)
        with self.assertRaises(ValueError):
            release.grade_frame(path,n_beers=2,n_targets=2)
        records[2]['delivery_grade'] = 1
        pd.DataFrame(records).to_csv(path,index=False)
        with self.assertRaises(ValueError):
            release.grade_frame(path,n_beers=2,n_targets=2)

    def test_factual_disclosure_is_current_not_fake_transcript(self):
        tex = release.disclosure_tex()
        for phrase in ('2026-10-27','DeepSeek Harness','819e28f','JointBA','prepared\\_not\\_uploaded','尚未采集','不是逐字对话',
                       'gpt-6.1-sol','glm-5.3-flash','Python 3.9.6','Tectonic 0.17.0','主要输入、输出与采纳','round\\_trip'):
            self.assertIn(phrase,tex)
        self.assertNotIn('2026-10-26',tex)

    def test_full_synthetic_cards_preserve_zero_blank_ood_and_raw_na(self):
        from openpyxl import Workbook, load_workbook
        targets = []
        for _,left,right in release.CARD_ROWS:
            for target in (left,right):
                if target is not None and target not in ('A_acetaldehyde','F_acetaldehyde'):
                    targets.append(target)
        self.assertEqual(len(targets),50)
        stage = self.root/'support'; (stage/'inputs').mkdir(parents=True)
        book = Workbook(); summary = book.active; summary.title='summary'
        summary.append(['Beer']+targets+['A_acetaldehyde','F_acetaldehyde'])
        for beer in range(1,13):
            ws = book.create_sheet('beer_%d'%beer)
            for row,left,right in release.CARD_ROWS:
                ws.cell(row,17).value='=1+1'; ws.cell(row,33).value='=1+1'
            ws['AG62']='=9';ws['AG94']='=9'
        template = stage/'inputs/3.xlsx';book.save(template); book.close()
        before = audit.sha256(template)
        audit.save_json(stage/'code/retrain_schema.json',{'targets':targets})
        rows,intervals = [],[]
        for beer in range(1,251):
            for target in targets:
                accepted = beer != 2
                rows.append({'beer':beer,'target':target,'construction':'ecdf_midrank',
                    'delivery_grade':0 if accepted else None,'delivery_status':'constructed_hypothesis' if accepted else 'withheld_ood',
                    'accepted':accepted,'center':0.,'lower':0.,'upper':1.,'center_grade':0,
                    'lower_grade':0,'upper_grade':1,'fold':1})
                intervals.append({'beer':beer,'target':target,'fold':1,'center':1.,'lower':0.,
                                  'upper':2.,'observed':1.5,'accepted':accepted})
        q1=stage/'results/unified_v3/q1';q1.mkdir(parents=True)
        pd.DataFrame(rows).to_csv(q1/'constructed_grades.csv.gz',index=False)
        pd.DataFrame(intervals).to_csv(q1/'intervals.csv.gz',index=False)
        output=release.build_cards(stage)
        self.assertEqual(audit.sha256(template),before)
        card=load_workbook(output/'Beer1-12_模型构造等级_官方模板.xlsx',data_only=False)
        self.assertEqual(card['beer_1']['Q7'].value,0)
        self.assertEqual(card['beer_1']['C6'].value,'x')
        self.assertIsNone(card['beer_2']['Q7'].value)
        self.assertIn('OOD',card['beer_2']['Q7'].comment.text)
        self.assertIsNone(card['beer_1']['Q45'].value)
        self.assertIn('未监督',card['beer_1']['Q45'].comment.text)
        self.assertIsNone(card['beer_1']['AG62'].value)
        self.assertIsNone(card['beer_1']['AG94'].value)
        card.close()
        allwb=load_workbook(output/'all250_模型构造_processed区间_原始评分NA.xlsx',read_only=True,data_only=True)
        self.assertEqual(allwb['long_构造及processed区间'].max_row,12501)
        self.assertEqual(allwb['wide_交付等级'].max_row,251)
        self.assertTrue(all(value is None for row in allwb['原始评分全NA'].iter_rows(min_row=2,min_col=2,values_only=True) for value in row))
        allwb.close()


class ResumeReleaseTests(SyntheticCase):
    def fixture(self):
        origin=self.make_run('repo/results/unified_v3')
        science=self.make_run('mathorcup-complete-v3-synthetic/support/results/unified_v3',2)
        repo=self.root/'repo';stage=science.parents[1]
        stage.chmod(0o700);stage.parent.chmod(0o700)
        logs=stage.parent/'logs';logs.mkdir(mode=0o700)
        rows=[]
        for number in range(1,9):
            name=str(number)+('.xlsx' if number in (3,8) else '.csv')
            data=('synthetic raw '+str(number)).encode()
            for base in (repo,stage):
                path=base/'inputs'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
            rows.append({'name':name,'sha256':audit.sha256(stage/'inputs'/name)})
        for base in (repo,stage):
            audit.save_json(base/'internal/official_input_hashes.json',{'files':rows})
            path=base/'code/unified_q1.py';path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('frozen scientific fixture',encoding='utf-8')
            for name in release.HELPERS:
                (base/'code'/name).write_text('new helper' if base==repo else 'old helper',encoding='utf-8')
        sources={name:audit.sha256(repo/name) for name in ('code/unified_q1.py','internal/official_input_hashes.json')}
        for path in (origin,science):
            manifest=audit.load_json(path/'run_manifest.json')
            manifest.update(source_sha256=sources,input_sha256={r['name']:r['sha256'] for r in rows})
            self.seal(path,manifest)
        canonical=audit.load_json(origin/'run_manifest.json')
        audit.save_json(stage.parent/'staging_receipt.json',{
            'clean_stage':str(stage),'logs':str(logs),'origin_manifest_sha256':audit.sha256(origin/'run_manifest.json'),
            'source_sha256':sources,'raw_inputs_temporary_only':True,'external_validation':False})
        audit.save_json(stage.parent/'complete_replay_audit.private.json',audit.compare(origin,science))
        for relative in ['paper/main.tex']+['paper/sections/'+name+'.tex' for name in release.REQUIRED_SECTIONS]:
            path=stage/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('complete chapter',encoding='utf-8')
        return repo,origin,canonical,stage,logs

    def test_resume_rejects_fake_relative_and_incomplete_stage(self):
        repo,origin,canonical,stage,logs=self.fixture()
        with self.assertRaises(ValueError):
            release.validate_resume_stage(Path('relative/support'),repo,origin,canonical)
        with self.assertRaises((ValueError,OSError)):
            release.validate_resume_stage(self.root/'fake/support',repo,origin,canonical)
        manifest=audit.load_json(stage/'results/unified_v3/run_manifest.json');manifest['status']='failed'
        audit.save_json(stage/'results/unified_v3/run_manifest.json',manifest)
        with self.assertRaises(ValueError):
            release.validate_resume_stage(stage,repo,origin,canonical)

    def test_resume_rejects_changed_scientific_source_input_and_artifact(self):
        repo,origin,canonical,stage,logs=self.fixture()
        source=stage/'code/unified_q1.py';before=source.read_bytes();source.write_bytes(b'changed science')
        with self.assertRaises(ValueError):
            release.validate_resume_stage(stage,repo,origin,canonical)
        source.write_bytes(before)
        raw=stage/'inputs/1.csv';before=raw.read_bytes();raw.write_bytes(b'changed raw')
        with self.assertRaises(ValueError):
            release.validate_resume_stage(stage,repo,origin,canonical)
        raw.write_bytes(before)
        (stage/'results/unified_v3/values.csv').write_text('changed science artifact',encoding='utf-8')
        with self.assertRaises(ValueError):
            release.validate_resume_stage(stage,repo,origin,canonical)

    def test_resume_requires_prior_bound_pass_receipt(self):
        repo,origin,canonical,stage,logs=self.fixture()
        receipt=audit.load_json(stage.parent/'complete_replay_audit.private.json')
        receipt['second_manifest_sha256']='not this stage'
        audit.save_json(stage.parent/'complete_replay_audit.private.json',receipt)
        with self.assertRaises(ValueError):
            release.validate_resume_stage(stage,repo,origin,canonical)

    def test_valid_resume_refreshes_only_helpers_and_preserves_science(self):
        repo,origin,canonical,stage,logs=self.fixture()
        science=stage/'results/unified_v3'
        before={p.relative_to(stage).as_posix():audit.sha256(p) for p in science.rglob('*') if p.is_file()}
        before.update({p:audit.sha256(stage/p) for p in canonical['source_sha256']})
        self.assertEqual(release.validate_resume_stage(stage,repo,origin,canonical),(stage,logs))
        changes=release.sync_resume_helpers(repo,stage,canonical['source_sha256'])
        self.assertEqual(len(changes),len(release.HELPERS))
        for name in release.HELPERS:
            self.assertEqual((stage/'code'/name).read_text(encoding='utf-8'),'new helper')
        for relative,digest in before.items():
            self.assertEqual(audit.sha256(stage/relative),digest)

    def test_helper_scope_violation_preflights_before_any_write(self):
        repo,origin,canonical,stage,logs=self.fixture()
        source=dict(canonical['source_sha256']);source['code/'+release.HELPERS[-1]]='sealed'
        with self.assertRaises(ValueError):
            release.sync_resume_helpers(repo,stage,source)
        for name in release.HELPERS:
            self.assertEqual((stage/'code'/name).read_text(encoding='utf-8'),'old helper')

    def test_existing_cards_are_reused_only_when_both_hashes_match(self):
        repo,origin,canonical,stage,logs=self.fixture()
        output=stage/'results/delivery';output.mkdir()
        names=('Beer1-12_模型构造等级_官方模板.xlsx','all250_模型构造_processed区间_原始评分NA.xlsx')
        for name in names:
            (output/name).write_bytes(('derived synthetic '+name).encode())
        receipt={'status':'pass','construction':'ecdf_midrank',
            'template_sha256_unchanged':audit.sha256(stage/'inputs/3.xlsx'),
            'files':[{'path':name,'sha256':audit.sha256(output/name)} for name in names]}
        audit.save_json(output/'card_receipt.json',receipt)
        with patch.object(release,'build_cards',side_effect=AssertionError('Must not overwrite cards')):
            self.assertEqual(release.ensure_delivery_cards(stage),output)
        (output/names[0]).write_bytes(b'changed workbook')
        with self.assertRaises(ValueError):
            release.ensure_delivery_cards(stage)

    def test_resume_main_never_calls_training_and_keeps_full_saved_verification(self):
        repo,origin,canonical,stage,logs=self.fixture()
        with patch.object(release,'validate_origin',return_value=(origin,canonical)), \
             patch.object(release,'check_delivery_dir',return_value=repo/'new_delivery'), \
             patch.object(release,'validate_resume_stage',return_value=(stage,logs)), \
             patch.object(release,'sync_resume_helpers',return_value=[]), \
             patch.object(release,'create_stage',side_effect=AssertionError('Do not create new stage')), \
             patch.object(release,'save_json'), \
             patch.object(release,'run',side_effect=RuntimeError('stop after saved verify')) as mocked:
            with self.assertRaisesRegex(RuntimeError,'stop after saved verify'):
                release.main(['--resume-stage',str(stage)])
            self.assertEqual(len(mocked.call_args_list),1)
            self.assertEqual(mocked.call_args.args[0],[release.sys.executable,'-B','code/run_unified.py','--verify-only'])

    def test_resume_logs_never_overwrite_original_logs(self):
        stage=self.root/'support';stage.mkdir();logs=self.root/'logs';logs.mkdir()
        original=logs/'clean_verify.log';original.write_text('old proof',encoding='utf-8')
        with patch.object(release.subprocess,'run') as mocked:
            mocked.return_value.returncode=0
            release.run(['synthetic-command'],stage,logs,'clean_verify')
        self.assertEqual(original.read_text(encoding='utf-8'),'old proof')
        self.assertTrue((logs/'clean_verify.resume1.log').is_file())


if __name__ == '__main__':
    unittest.main(verbosity=2)
