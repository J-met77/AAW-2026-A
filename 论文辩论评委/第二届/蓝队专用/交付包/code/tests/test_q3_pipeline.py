# -*- coding: utf-8 -*-
"""test_q3_pipeline.py · MOD-06 §六 seam 测试库（T19→T20→T21→T22 逐票红→绿）。

真实数据冒烟/邻域对账项以环境变量 Q3_SLOW=1 单独放行（默认跳过，不读真实附件）。
"""
import os
import sys
import math
import unittest
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, spearmanr, ks_2samp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import q3_pipeline as q3  # noqa: E402

SLOW = os.environ.get("Q3_SLOW") == "1"


def _real_style_frame(n=12, p=5, seed=17):
    rng = np.random.default_rng(seed)
    base = rng.normal(size=n)
    cols = {}
    for j in range(p):
        cols[f"c{j}"] = base * (0.2 + 0.15 * j) + rng.normal(scale=0.3, size=n)
    return pd.DataFrame(cols)


class TestT19CopulaCore(unittest.TestCase):
    """MOD-06 S-1（λ 分档/ε 升级/常数列防护）+S-2（端到端）+S-3（NN 比与拒绝重采）。"""

    def test_lam_tier(self):
        self.assertEqual(q3.lam_tier(15), 0.5)
        self.assertEqual(q3.lam_tier(31), 0.5)
        self.assertEqual(q3.lam_tier(14), 0.7)
        self.assertEqual(q3.lam_tier(10), 0.7)
        self.assertEqual(q3.lam_tier(9), 0.85)
        self.assertEqual(q3.lam_tier(3), 0.85)

    def test_normal_scores_formula_and_endpoints(self):
        x = pd.DataFrame({"a": [3.0, 1.0, 2.0], "b": [10.0, 20.0, 30.0]})
        Z = q3.normal_scores(x)
        # a 列：1→r1→u=0.5/3，2→r2→u=1.5/3，3→r3→u=2.5/3
        expect_a = [norm.ppf(2.5 / 3), norm.ppf(0.5 / 3), norm.ppf(1.5 / 3)]
        np.testing.assert_allclose(Z["a"].to_numpy(), expect_a, atol=1e-12)
        # 端点自洽：min/max 的 u 恰为 clip 上下界 [0.5/n, 1−0.5/n]（R21）
        u_a = [2.5 / 3, 0.5 / 3, 1.5 / 3]
        self.assertEqual(min(u_a), 0.5 / 3)
        self.assertEqual(max(u_a), 1 - 0.5 / 3)

    def test_shrink_corr_constant_column_guard(self):
        real = _real_style_frame(n=12, p=5)
        real["const1"] = 7.0            # 组内常数列（D6-P2 防护对象）
        real["const2"] = -2.5
        Z = q3.normal_scores(real)
        L, info = q3.shrink_corr(Z, lam=0.7)
        self.assertEqual(sorted(info["const_cols"]), ["const1", "const2"])
        self.assertEqual(info["epsilon"], 1e-6)
        self.assertEqual(info["epsilon_escalated"], False)
        mat = info["sigma"]
        for c in ("const1", "const2"):
            j = list(real.columns).index(c)
            self.assertEqual(mat[j, j], 1.0)
            np.testing.assert_allclose(
                np.delete(mat[j, :], j), 0.0, atol=1e-15)  # 相关置 0、对角 1
        # 生成=观测常值
        rng = np.random.default_rng(0)
        gen = q3.copula_draw(real, n_gen=50, rng=rng)
        self.assertTrue((gen["const1"] == 7.0).all())
        self.assertTrue((gen["const2"] == -2.5).all())

    def test_chol_epsilon_escalation_path(self):
        # 特征值 ≈ −1e-5 的近奇异阵：ε=1e-6 仍非正定 → 升 1e-4 成功并披露
        A = np.array([[1.0, 1.0 + 5e-6], [1.0 + 5e-6, 1.0]])
        L, eps, escalated = q3.chol_with_escalation(A)
        self.assertEqual(eps, 1e-4)
        self.assertTrue(escalated)
        # 特征值 ≈ −1 的阵：ε 升至 1e-4 仍失败 → 停机上报（R21）
        B = np.array([[1.0, 2.0], [2.0, 1.0]])
        with self.assertRaises(RuntimeError):
            q3.chol_with_escalation(B)

    def test_copula_draw_end_to_end_small_sample(self):
        real = _real_style_frame(n=10, p=5, seed=23)
        rng = np.random.default_rng(31042)
        gen = q3.copula_draw(real, n_gen=200, rng=rng)
        # 生成列 ∈ 观测值域（支撑保障）
        for c in real.columns:
            self.assertGreaterEqual(gen[c].min(), real[c].min() - 1e-12)
            self.assertLessEqual(gen[c].max(), real[c].max() + 1e-12)
        # 边际 KS 高 p（经验边际精确保形）
        ks_share = sum(
            ks_2samp(gen[c], real[c]).pvalue >= 0.05 for c in real.columns
        ) / real.shape[1]
        self.assertGreaterEqual(ks_share, 0.8)
        # 秩相关结构保持：生成谱 vs 真实谱元素级 Spearman 显著高于列独立基线
        rg = spearmanr(gen).statistic
        rr = spearmanr(real).statistic
        iu = np.triu_indices(real.shape[1], k=1)
        fidelity = spearmanr(rg[iu], rr[iu]).statistic
        self.assertGreater(fidelity, 0.3)  # λ=0.7 强收缩下的保持量级
        perm = gen.copy()
        prng = np.random.default_rng(2)
        for c in perm.columns:  # 列独立基线：破相关保边际
            perm[c] = perm[c].to_numpy()[prng.permutation(len(perm))]
        rp = spearmanr(perm).statistic
        f_base = spearmanr(rp[iu], rr[iu]).statistic
        self.assertGreater(fidelity, f_base + 0.2)  # 区分力：显著高于基线

    def test_nn_ratio_same_and_far(self):
        rng = np.random.default_rng(5)
        real = pd.DataFrame(rng.normal(size=(30, 3)), columns=["a", "b", "c"])
        iqr = q3.column_iqr(real)
        same = pd.DataFrame(rng.normal(size=(30, 3)), columns=real.columns)
        r_same = q3.nn_ratio(same, real, iqr)
        self.assertGreater(r_same, 0.4)
        self.assertLess(r_same, 2.0)
        far = same + 50.0
        r_far = q3.nn_ratio(far, real, iqr)
        self.assertGreater(r_far, 3.0)

    def test_rejection_resample_and_exhaustion(self):
        rng = np.random.default_rng(9)
        real = pd.DataFrame(rng.normal(size=(30, 3)), columns=["a", "b", "c"])
        gen = real.iloc[:5].copy().reset_index(drop=True)
        bad = real.iloc[:3] + 100.0
        gen = pd.concat([gen, bad], ignore_index=True)
        good_sampler = (lambda k, _rng=np.random.default_rng(1):
                        pd.DataFrame(_rng.normal(size=(k, 3)),
                                     columns=real.columns))
        fixed, exhausted = q3.rejection_resample(gen.copy(), real, rng,
                                                 good_sampler)
        self.assertEqual(exhausted, 0)
        iqr = q3.column_iqr(real)
        self.assertLess(q3.nn_ratio(fixed, real, iqr), 3.0)
        # 恒远采样器：10 次耗尽 → 保留 + 标记
        far_sampler = (lambda k: pd.DataFrame(
            rng.normal(size=(k, 3)) + 100.0, columns=real.columns))
        _, ex2 = q3.rejection_resample(gen.copy(), real, rng, far_sampler)
        self.assertGreaterEqual(ex2, 3)  # 3 条坏行全部耗尽


class TestT20QualityGateFourEval(unittest.TestCase):
    """MOD-06 S-5（三判据各自 FAIL+MUST_PASS 停机）+S-7（保真对照区分力）。"""

    @staticmethod
    def _style_frames(n=30, p=5, n_gen=60, seed=31):
        rng = np.random.default_rng(seed)
        base = rng.normal(size=n)
        real = pd.DataFrame({f"c{j}": base * (0.1 + 0.2 * j)
                             + rng.normal(scale=0.3, size=n) for j in range(p)})
        gen = q3.copula_draw(real, n_gen=n_gen,
                             rng=np.random.default_rng(31000))
        return real, gen

    @staticmethod
    def _col_types(real):
        return {c: ("原始浓度" if j % 2 else "log10浓度")
                for j, c in enumerate(real.columns)}

    def test_quality_gate_pass_and_keys(self):
        real, gen = self._style_frames()
        gate = q3.quality_gate("Saison", gen, real, self._col_types(real))
        self.assertEqual(set(gate.keys()),
                         {"n", "λ", "NN比", "KS占比", "化学有效率", "通过", "点名必过"})
        self.assertTrue(gate["通过"])
        self.assertEqual(gate["n"], len(real))
        self.assertEqual(gate["λ"], q3.lam_tier(len(real)))
        self.assertFalse(gate["点名必过"])

    def test_quality_gate_fail_nn_far_and_must_pass_stop(self):
        real, gen = self._style_frames()
        far = gen + 100.0
        gate = q3.quality_gate("Saison", far, real, self._col_types(real))
        self.assertFalse(gate["通过"])
        self.assertGreater(gate["NN比"], 2.0)
        with self.assertRaises(RuntimeError):  # MUST_PASS 任一未过=停机上报
            q3.quality_gate("Tripel", far, real, self._col_types(real))

    def test_quality_gate_fail_ks_marginal_distortion(self):
        real, gen = self._style_frames()
        bad = gen.copy()
        half = len(bad) // 2
        for c in bad.columns:  # 端点质量分布：仍在值域内但边际被显著破坏
            lo, hi = real[c].min(), real[c].max()
            v = np.full(len(bad), lo)
            v[half:] = hi
            bad[c] = v
        gate = q3.quality_gate("Saison", bad, real, self._col_types(real))
        self.assertFalse(gate["通过"])
        self.assertLess(gate["KS占比"], 0.8)

    def test_quality_gate_fail_chemical_validity(self):
        real, gen = self._style_frames()
        bad = gen.copy()
        bad.iloc[0, 0] = np.nan  # 谓词①：NaN
        gate = q3.quality_gate("Saison", bad, real, self._col_types(real))
        self.assertFalse(gate["通过"])
        self.assertLess(gate["化学有效率"], 1.0)

    def test_four_eval_keys_and_same_dist_not_rejected(self):
        real, gen = self._style_frames(n=40, n_gen=80, seed=47)
        ev = q3.four_eval("Blond", gen, real, self._col_types(real),
                          mmd_perms=100, agg_splits=50)
        self.assertEqual(set(ev.keys()),
                         {"NN比", "化学有效率", "KS_p05占比", "MMD_p", "聚合KS_p"})
        self.assertGreaterEqual(ev["MMD_p"], 0.05)   # 同分布不拒绝
        self.assertGreaterEqual(ev["聚合KS_p"], 0.05)

    def test_corr_fidelity_beats_baselines(self):
        rng0 = np.random.default_rng(77)
        n, p, n_gen = 40, 20, 200
        base_lat = rng0.normal(size=n)
        real = pd.DataFrame({f"c{j}": base_lat * (0.1 + 0.08 * j)
                             + rng0.normal(scale=0.3, size=n)
                             for j in range(p)})
        gen = q3.copula_draw(real, n_gen=n_gen,
                             rng=np.random.default_rng(31001))
        rng = np.random.default_rng(0)
        f_gen = q3.corr_fidelity(gen, real)
        f_ci = []
        f_mn = []
        for _ in range(5):  # 多次基线抽取消噪
            base = q3.baselines("Blond", real, n_gen=n_gen, rng=rng)
            f_ci.append(q3.corr_fidelity(base["列独立"], real))
            f_mn.append(q3.corr_fidelity(base["均值噪声"], real))
        self.assertGreater(f_gen, np.mean(f_ci) + 0.2)
        self.assertGreater(f_gen, np.mean(f_mn) + 0.2)
        self.assertLess(abs(np.mean(f_ci)), 0.35)  # 基线≈0（规格 §5.2，小样噪声容许）
        self.assertLess(abs(np.mean(f_mn)), 0.35)


class TestT21Transfer(unittest.TestCase):
    """MOD-06 S-4（派生列重建）+S-6（可行集非空/空两例全链）。"""

    def test_fit_derived_map_linear_exact(self):
        rng = np.random.default_rng(3)
        X = pd.DataFrame({"m1": rng.normal(size=50), "m2": rng.normal(size=50),
                          "other": rng.normal(size=50)})
        X["dsum"] = 2.0 * X["m1"] + 3.0 * X["m2"]
        fit = q3.fit_derived_map(X, {"dsum": ["m1", "m2"]})
        self.assertAlmostEqual(fit["r2"]["dsum"], 1.0, places=10)
        self.assertAlmostEqual(fit["coef"]["dsum"]["m1"], 2.0, places=10)
        self.assertAlmostEqual(fit["coef"]["dsum"]["m2"], 3.0, places=10)
        gen = pd.DataFrame({"m1": [1.0, 0.5], "m2": [2.0, -1.0],
                            "other": [0.0, 0.0], "dsum": [0.0, 0.0]})
        out = q3.rebuild_derived(gen, fit)
        np.testing.assert_allclose(out["dsum"], [8.0, -2.0], atol=1e-12)

    def test_fit_derived_map_nonlinear_disclosed(self):
        rng = np.random.default_rng(4)
        X = pd.DataFrame({"m1": rng.normal(size=60)})
        X["dsum"] = X["m1"] ** 2  # 非线性：线性映射无法达到 0.98
        fit = q3.fit_derived_map(X, {"dsum": ["m1"]})
        self.assertLess(fit["r2"]["dsum"], 0.98)   # 补裁-01：披露线而非停机
        self.assertIn("dsum", fit["below_line"])   # 未达标列显式披露

    def test_transfer_direct_hit_nearest_feasible(self):
        # 几何自明例：可行=pin1≤1 且 pin2≤0。A/D 越界（距源 0.5/9.0）；
        # 可行 B 距源 0.8、C 距源 5.0 → 必选 B（而非更近的不可行样本）
        cols = ["pin1", "pin2", "free1", "free2"]
        source = pd.Series([1.0, 0.0, 0.0, 0.0], index=cols)
        pool = pd.DataFrame([
            [1.5, 0.0, 0.0, 0.0],   # A 不可行（pin1 1.5>1）
            [1.0, 0.0, 0.8, 0.0],   # B 可行，距源 0.8
            [0.0, 0.0, 4.0, 3.0],   # C 可行，距源 5.0
            [0.5, 9.0, 0.0, 0.0],   # D 不可行（pin2 9>0）
        ], columns=cols)
        def oav_ok(row):
            return (row["pin1"] <= source["pin1"]) and (row["pin2"] <= source["pin2"])
        def sense_ok(row):
            return True
        res = q3.transfer_one(source, pool, oav_ok, sense_ok,
                              iqr=np.ones(4), centroid=np.zeros(4),
                              pin_cols=["pin1", "pin2"],
                              derived_rebuild=None, sense_check_after=None)
        self.assertEqual(res["方式"], "直接命中")
        np.testing.assert_allclose(res["迁移谱"][["pin1", "pin2", "free1", "free2"]],
                                   [1.0, 0.0, 0.8, 0.0], atol=1e-12)

    def test_transfer_empty_ladder_projection_pins_source(self):
        cols = ["pin1", "pin2", "free1", "free2"]
        source = pd.Series([1.5, -0.5, 0.2, 0.0], index=cols)
        calls = {"n": 0}

        def sampler(k):
            calls["n"] += 1
            # 恒不可行：pin1 永超源
            df = pd.DataFrame(np.full((k, 4), 7.7), columns=cols)
            df["free1"] = 0.4
            df["free2"] = -0.3
            return df

        def oav_ok(row):
            return row["pin1"] <= source["pin1"]

        def sense_ok(row):
            return True

        res = q3.transfer_one(source, sampler(6), oav_ok, sense_ok,
                              iqr=np.ones(4), centroid=np.zeros(4),
                              pin_cols=["pin1", "pin2"],
                              derived_rebuild=None, sense_check_after=None,
                              extend_sampler=sampler, max_extend=3)
        self.assertEqual(res["方式"], "投影精修")
        # 4 化合物列钉至源 OAV 等值（X_norm 空间=源值逐字）
        self.assertEqual(res["迁移谱"]["pin1"], source["pin1"])
        self.assertEqual(res["迁移谱"]["pin2"], source["pin2"])
        # 其余 227 列不动（基底最近可行样本的未钉列原样保留）
        self.assertEqual(res["迁移谱"]["free1"], 0.4)
        self.assertEqual(res["迁移谱"]["free2"], -0.3)
        self.assertLessEqual(calls["n"], 4)  # 空集阶梯追加采样有上限（10×1000 模拟 3×6）

    def test_transfer_projection_sense_recheck_disclosed(self):
        cols = ["pin1", "free1"]
        source = pd.Series([1.0, 0.0], index=cols)

        def sampler(k):
            df = pd.DataFrame(np.full((k, 2), 5.0), columns=cols)
            return df

        res = q3.transfer_one(source, sampler(4),
                              oav_ok=lambda row: False,
                              sense_ok=lambda row: True,
                              iqr=np.ones(2), centroid=np.zeros(2),
                              pin_cols=["pin1"],
                              derived_rebuild=None,
                              sense_check_after=lambda row: False,  # 复检仍超
                              extend_sampler=sampler, max_extend=2)
        self.assertEqual(res["方式"], "投影精修")
        self.assertFalse(res["感官级达标"])
        self.assertTrue(res["披露入8/11口径"])

    def test_transfer_validity_benchmark(self):
        cols = ["a", "b"]
        source = pd.Series([4.0, 4.0], index=cols)   # 距质心(0,0)=5.66
        pool = pd.DataFrame([[1.0, 0.0], [0.0, 1.0]], columns=cols)  # 距质心 1
        res = q3.transfer_one(source, pool, oav_ok=lambda r: True,
                              sense_ok=lambda r: True, iqr=np.ones(2),
                              centroid=np.zeros(2), pin_cols=["a"],
                              derived_rebuild=None, sense_check_after=None)
        self.assertEqual(res["方式"], "直接命中")
        self.assertLess(res["距Tripel质心_迁移"], res["距Tripel质心_源"])
        self.assertTrue(res["有效基准成立"])
        self.assertAlmostEqual(res["缩短比"], 1 - (1.0 / 5.656854249492381))


class TestT22ProfileIntegration(unittest.TestCase):
    """MOD-06 S-8（13 件 schema/行数逐字）+R22 画像聚合口径+t2n 敏感性。"""

    @staticmethod
    def _fake_predict(X_gen: pd.DataFrame):
        """确定性伪 Q1 管线：ŝ=clip(base,0,6)，等级=round（banker's）。"""
        s = pd.DataFrame({"d0": np.clip(X_gen["base"].to_numpy(float), 0, 6),
                          "d1": np.full(len(X_gen), 2.5),
                          "stale_hops": np.clip(X_gen["base"].to_numpy(float), 0, 6)})
        grades = pd.DataFrame(np.round(s.to_numpy(float)).astype(int),
                              columns=s.columns)
        return {"s_hat": s, "grades": grades}

    def test_profile_aggregation_and_banker_rounding(self):
        vals = np.array([0.4] * 200 + [2.4] * 200 + [3.0] * 200
                        + [4.6] * 200 + [5.4] * 200)  # 等级 {0,2,3,5,5}
        gen_by_style = {
            "S1": pd.DataFrame({"base": vals}),
        }
        prof = q3.profile(gen_by_style, self._fake_predict)
        self.assertEqual(list(prof.columns),
                         ["风格", "维度", "等级中位", "ŝ中位", "lo", "hi"])
        row0 = prof[prof["维度"] == "d0"].iloc[0]
        self.assertEqual(row0["等级中位"], 3)
        self.assertAlmostEqual(row0["ŝ中位"], 3.0)
        self.assertEqual(row0["lo"], 0)   # 2.5% 分位落在最低档
        self.assertEqual(row0["hi"], 5)
        row1 = prof[prof["维度"] == "d1"].iloc[0]  # ŝ 恒 2.5 → banker 取整=2
        self.assertEqual(row1["等级中位"], 2)

    def test_t2n_sensitivity_counts_and_schema(self):
        cols = ["pin1", "free1"]
        source = pd.Series([1.0, 0.0], index=cols)
        # 阈值越松（t2n OAV 上限↑）可行越多：sample pin1=0.2 → OAV=0.2/thr
        def sampler(k):
            df = pd.DataFrame(np.full((k, 2), 0.2), columns=cols)
            df["free1"] = 0.1
            return df
        rows = q3.t2n_sensitivity_rows(
            [("b1", source)], lambda: sampler,
            oav_ok_factory=lambda thr: (lambda row: row["pin1"] / thr <= 1.0),
            sense_ok=lambda row: True, iqr=np.ones(2), centroid=np.zeros(2),
            pin_cols=["pin1"], derived_rebuild=None, sense_check_after=None,
            compound_eval=lambda spec, thr: int(spec["pin1"] / thr <= 1.0),
            main_threshold=0.2, thresholds=(0.1, 0.2, 0.4))
        self.assertEqual(list(rows.columns),
                         ["源啤酒", "t2n阈值", "达标数", "迁移谱变化"])
        self.assertEqual(len(rows), 3)
        by_thr = {r["t2n阈值"]: r for _, r in rows.iterrows()}
        self.assertEqual(by_thr[0.1]["达标数"], 0)   # 严格：0.2/0.1=2>1 全不可行→投影
        self.assertEqual(by_thr[0.4]["达标数"], 1)   # 松：可行

    def test_produce_q3_outputs_thirteen_files_schema(self):
        with tempfile.TemporaryDirectory() as td:
            ctx = self._build_ctx()
            q3.produce_q3_outputs(ctx, Path(td))
            rd = Path(td)
            mig = pd.read_csv(rd / "问题3_迁移结果.csv", encoding="utf-8-sig")
            self.assertEqual(list(mig.columns),
                             ["源啤酒", "目标风格", "直接命中/投影精修", "距源距离",
                              "距Tripel质心_迁移", "距Tripel质心_源", "缩短比",
                              "有效基准成立"])
            self.assertEqual(len(mig), 2)
            defect = pd.read_csv(rd / "问题3_缺陷约束严格口径.csv",
                                 encoding="utf-8-sig")
            self.assertEqual(list(defect.columns),
                             ["源啤酒", "化合物(DMS/diacetyl/4VG/t2n)", "OAV_源",
                              "OAV_迁移", "达标", "后处理满足"])
            self.assertEqual(len(defect), 8)
            prof = pd.read_csv(rd / "问题3_生成画像.csv", encoding="utf-8-sig")
            self.assertEqual(list(prof.columns),
                             ["风格", "维度", "等级中位", "ŝ中位", "lo", "hi"])
            self.assertEqual(len(prof), 4)  # 2 风格×2 维（真实=22×50=1100）
            import json as _json
            gates = _json.loads((rd / "问题3_质量门覆盖.json")
                                .read_text(encoding="utf-8"))
            self.assertIn("S1", gates)
            four = pd.read_csv(rd / "问题3_四件套评估.csv", encoding="utf-8-sig")
            self.assertEqual(list(four.columns),
                             ["风格", "NN比", "化学有效率", "KS_p05占比", "MMD_p",
                              "聚合KS_p"])
            corr = pd.read_csv(rd / "问题3_相关结构保真对照.csv",
                               encoding="utf-8-sig")
            self.assertEqual(list(corr.columns), ["风格", "对照", "元素级Spearman"])
            self.assertEqual(len(corr), 6)  # 2 风格×3 对照
            basel = pd.read_csv(rd / "问题3_基线对照.csv", encoding="utf-8-sig")
            self.assertEqual(list(basel.columns), ["风格", "基线", "NN比", "KS占比"])
            self.assertEqual(len(basel), 4)
            t2n = pd.read_csv(rd / "问题3_t2n阈值敏感性.csv", encoding="utf-8-sig")
            self.assertEqual(list(t2n.columns),
                             ["源啤酒", "t2n阈值", "达标数", "迁移谱变化"])
            summ = _json.loads((rd / "问题3_汇总.json").read_text(encoding="utf-8"))
            for key in ("门覆盖", "迁移化合物级", "感官级", "四件套摘要",
                        "区分力边界披露", "内禀限制披露"):
                self.assertIn(key, summ)
            spec = pd.read_csv(rd / "问题3_迁移谱.csv", encoding="utf-8-sig")
            self.assertEqual(list(spec.columns), ["beer", "pin1", "free1"])
            sense = pd.read_csv(rd / "问题3_缺陷约束感官级stale_hops.csv",
                                encoding="utf-8-sig")
            self.assertEqual(list(sense.columns),
                             ["源啤酒", "源等级", "迁移预测等级", "达标", "超差级数",
                              "继承误差内"])
            fd = rd / "figures_data"
            f5 = pd.read_csv(fd / "F5_四件套.csv", encoding="utf-8-sig")
            self.assertEqual(list(f5.columns),
                             ["风格", "NN比", "化学有效率", "KS_p05占比", "MMD_p",
                              "聚合KS_p", "通过"])
            s4 = pd.read_csv(fd / "S4_质量门覆盖.csv", encoding="utf-8-sig")
            self.assertEqual(list(s4.columns),
                             ["风格", "n", "λ", "NN比", "KS占比", "化学有效率",
                              "通过", "点名必过"])

    @staticmethod
    def _build_ctx():
        return {
            "gates": {"S1": {"n": 30, "λ": 0.5, "NN比": 1.0, "KS占比": 1.0,
                             "化学有效率": 1.0, "通过": True, "点名必过": False},
                      "S2": {"n": 10, "λ": 0.7, "NN比": 0.9, "KS占比": 0.95,
                             "化学有效率": 1.0, "通过": True, "点名必过": False}},
            "four": {"S1": {"NN比": 1.0, "化学有效率": 1.0, "KS_p05占比": 1.0,
                            "MMD_p": 0.5, "聚合KS_p": 0.4},
                     "S2": {"NN比": 0.9, "化学有效率": 1.0, "KS_p05占比": 0.95,
                            "MMD_p": 0.6, "聚合KS_p": 0.5}},
            "passed": {"S1": True, "S2": True},
            "fidelity": [("S1", "生成vs真实", 0.5), ("S1", "列独立基线", 0.02),
                         ("S1", "均值噪声基线", 0.01), ("S2", "生成vs真实", 0.45),
                         ("S2", "列独立基线", 0.01), ("S2", "均值噪声基线", 0.03)],
            "baseline_rows": [("S1", "列独立", 1.1, 0.9), ("S1", "均值噪声", 1.2, 0.85),
                              ("S2", "列独立", 0.8, 1.0), ("S2", "均值噪声", 1.3, 0.8)],
            "transfer_rows": [
                ["b1", "Tripel", "直接命中", 1.0, 14.0, 22.0, 0.36, True],
                ["b2", "Tripel", "投影精修", 2.0, 15.0, 21.0, 0.29, True]],
            "defect_rows": [["b1", "DMS", 1.0, 0.9, True, False],
                            ["b1", "diacetyl", 1.0, 0.8, True, False],
                            ["b1", "4VG", 1.0, 1.0, True, True],
                            ["b1", "t2n", 1.0, 0.5, True, True],
                            ["b2", "DMS", 1.0, 1.0, True, True],
                            ["b2", "diacetyl", 1.0, 0.9, True, True],
                            ["b2", "4VG", 1.0, 0.7, True, True],
                            ["b2", "t2n", 1.0, 0.6, True, True]],
            "profile_rows": [["S1", "d0", 3, 3.0, 0, 5], ["S1", "d1", 2, 2.5, 2, 2],
                             ["S2", "d0", 3, 3.0, 0, 5], ["S2", "d1", 2, 2.5, 2, 2]],
            "t2n_rows": [["b1", 0.035, 4, 0.0], ["b1", 0.05, 4, 0.0],
                         ["b1", 0.1, 4, 0.0], ["b2", 0.035, 3, 0.5],
                         ["b2", 0.05, 4, 0.0], ["b2", 0.1, 4, 0.0]],
            "spectra": pd.DataFrame({"beer": ["b1", "b2"], "pin1": [0.5, 1.0],
                                     "free1": [0.1, 0.2]}),
            "sense_rows": [["b1", 2, 1, True, 0, True],
                           ["b2", 2, 3, False, 1, True]],
        }


class TestM8CorrFidelityNaNSafety(unittest.TestCase):
    """M8 F-1 回归：组内常数列（插补后全组恒 −1.818）致 spearmanr NaN 传播，
    corr_fidelity 须剔除常数列（真实与生成谱同列集）后成对计算，22 风格全有值。"""

    def test_corr_fidelity_constant_columns_not_nan(self):
        rng = np.random.default_rng(9)
        n = 25
        base = rng.normal(size=n)
        real = pd.DataFrame({f"c{j}": base * (0.1 + 0.15 * j)
                             + rng.normal(scale=0.4, size=n) for j in range(6)})
        real["const1"] = -1.818   # 组内常数列（LOD 全组恒值，插补后同型）
        real["const2"] = -1.818
        gen = q3.copula_draw(real, n_gen=120, rng=np.random.default_rng(31042))
        val = q3.corr_fidelity(gen, real)
        self.assertTrue(np.isfinite(val))          # 修前：NaN
        self.assertGreater(val, 0.3)               # 结构保持仍在

    def test_corr_fidelity_no_constant_unchanged(self):
        # 无常数列时口径不变：与直接上三角元素级 Spearman 手算一致
        rng = np.random.default_rng(11)
        n = 30
        base = rng.normal(size=n)
        real = pd.DataFrame({f"c{j}": base * (0.1 + 0.2 * j)
                             + rng.normal(scale=0.4, size=n) for j in range(5)})
        gen = q3.copula_draw(real, n_gen=150, rng=np.random.default_rng(31043))
        val = q3.corr_fidelity(gen, real)
        cols = list(real.columns)
        rg = spearmanr(gen[cols]).statistic
        rr = spearmanr(real[cols]).statistic
        iu = np.triu_indices(len(cols), k=1)
        self.assertAlmostEqual(val, spearmanr(rg[iu], rr[iu]).statistic, places=12)

    def test_corr_fidelity_coverage_summary_key(self):
        # 汇总新增键逐字（D 包 m7 契约）
        with tempfile.TemporaryDirectory() as td:
            ctx = TestT22ProfileIntegration._build_ctx()
            ctx["fidelity"] = [("S1", "生成vs真实", None), ("S1", "列独立基线", 0.0),
                               ("S1", "均值噪声基线", 0.0), ("S2", "生成vs真实", 0.5),
                               ("S2", "列独立基线", 0.0), ("S2", "均值噪声基线", 0.0)]
            q3.produce_q3_outputs(ctx, Path(td))
            import json as _json
            s = _json.loads((Path(td) / "问题3_汇总.json").read_text(encoding="utf-8"))
            self.assertEqual(s["corr_fidelity_coverage"],
                             {"覆盖风格数": 1, "总风格数": 2})


if __name__ == "__main__":
    unittest.main()
