#!/usr/bin/env python3
import tempfile
import unittest
from pathlib import Path
import numpy as np
from unified_common import (BASE,RobustTransform,OODGuard,prepare_output,
                            load_protocol,build_generation_roles,save_json)


class UnifiedCommonTests(unittest.TestCase):
    def test_training_only_and_missing_preserved(self):
        x=np.array([[0.,np.nan,1.],[2.,np.nan,1.],[4.,np.nan,1.]])
        t=RobustTransform().fit(x)
        before=t.audit()
        output=t.transform(np.array([[1000.,np.nan,2.]]))
        self.assertEqual(before,t.audit())
        self.assertTrue(np.isnan(output[0,1]))
        self.assertTrue(np.isfinite(output[0,[0,2]]).all())
        np.testing.assert_allclose(t.median,[2.,0.,1.])

    def test_asinh_roundtrip_and_clip_not_invertible(self):
        x=np.array([[-2.,0.],[1.,2.],[100.,1.]])
        t=RobustTransform().fit(x)
        np.testing.assert_allclose(t.inverse(t.transform(x)),x,atol=1e-12)
        with self.assertRaises(ValueError):RobustTransform('winsor').fit(x).inverse(x)

    def test_ood_training_only_and_extreme_diagnostic(self):
        x=np.array([[1.,2.],[2.,3.],[3.,4.],[4.,5.]])
        guard=OODGuard(.99).fit(x)
        before=guard.audit()
        self.assertTrue(guard.is_ood([[1e20,1e20]])[0])
        self.assertEqual(before,guard.audit())

    def test_generation_roles_disjoint_deterministic_and_label_free(self):
        data={'styles':np.array(['small']*2+['a']*10+['b']*11),'y':np.zeros((23,2))}
        p=load_protocol()
        first=build_generation_roles(data,p)
        data['y'][:]=999.
        second=build_generation_roles(data,p)
        for a,b in zip(first,second):
            rows=np.concatenate([a[k] for k in ('afit','acal','b','c')])
            self.assertEqual(sorted(rows.tolist()),list(range(23)))
            for key in ('afit','acal','b','c'):np.testing.assert_array_equal(a[key],b[key])

    def test_protected_and_nested_runs_rejected(self):
        for path in [BASE/'results/retrain_v2/new',BASE/'paper/new',BASE/'inputs/new',BASE/'results']:
            with self.assertRaises(ValueError):prepare_output(path)
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            root=Path(tmp).resolve()
            save_json(root/'run_manifest.json',{'status':'completed'})
            with self.assertRaises(ValueError):prepare_output(root/'child')
            save_json(root/'run_manifest.json',{'status':'running'})
            prepare_output(root/'new-child')
            marker=root/'new-child/marker'
            marker.write_text('keep')
            with self.assertRaises(FileExistsError):prepare_output(root/'new-child')
            self.assertEqual(marker.read_text(),'keep')

    def test_nonfinite_and_schema_changes_rejected(self):
        with self.assertRaises(ValueError):RobustTransform().fit([[1.,np.inf],[2.,3.]])
        with self.assertRaises(ValueError):RobustTransform().fit([[1.,2.],[2.,3.]]).transform([[1.]])


if __name__=='__main__':unittest.main()
