# -*- coding: utf-8 -*-
"""test_q2_pipeline.py · MOD-05 §六 seam 测试库（T14→T15→T16→T17→T18 逐票红→绿）。

真实数据冒烟/邻域对账项以环境变量 Q2_SLOW=1 单独放行（默认跳过，不读真实附件）。
"""
import os
import sys
import json
import unittest
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import q2_pipeline as q2  # noqa: E402

SLOW = os.environ.get("Q2_SLOW") == "1"


def _toy_feature_frame(n=40, p=6, seed=7):
    """合成特征矩阵：构造已知秩结构的 d1 替身（不读真实附件）。"""
    rng = np.random.default_rng(seed)
    base = rng.normal(size=n)
    cols = {}
    for j in range(p):
        if j == 0:
            cols[f"f{j}"] = base
        else:
            # 与 base 有递增相关性，保证非常数、秩结构已知
            cols[f"f{j}"] = base * 0.5 + rng.normal(scale=0.6, size=n)
    return pd.DataFrame(cols)


def _toy_z(n=40, k=5, seed=11):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {f"d{i}": rng.normal(size=n) for i in range(k)}
    )


class TestT14ReplicationProof(unittest.TestCase):
    """MOD-05 S-1：合成自相关矩阵重算偏差=0 + 格数硬不变量 + JSON 键逐字。"""

    def test_synthetic_identity_deviation_zero_and_cell_counts(self):
        d1 = _toy_feature_frame(n=40, p=6)
        rho = spearmanr(d1).statistic
        d2map = pd.DataFrame(rho, index=d1.columns, columns=d1.columns)
        proof = q2.replication_proof(d1, None, d2map=d2map, d6=None)
        self.assertEqual(proof["vs2csv"]["n_cells"], 15)  # 6*5/2
        self.assertLessEqual(proof["vs2csv"]["max_dev"], 1e-15)

    def test_synthetic_cross_matrix_identity(self):
        d1 = _toy_feature_frame(n=40, p=6)
        z = _toy_z(n=40, k=5)
        sub = d1.columns[:4]
        rho_cross = pd.DataFrame(
            spearmanr(d1[sub], z).statistic[:4, 4:], index=sub, columns=z.columns
        )
        proof = q2.replication_proof(d1, z, d2map=None, d6=rho_cross)
        self.assertEqual(proof["vs6csv"]["n_cells"], 20)  # 4*5
        self.assertLessEqual(proof["vs6csv"]["max_dev"], 1e-15)

    def test_tampered_cell_is_detected(self):
        d1 = _toy_feature_frame(n=40, p=6)
        rho = spearmanr(d1).statistic
        rho[0, 1] += 0.5
        rho[1, 0] += 0.5
        d2map = pd.DataFrame(rho, index=d1.columns, columns=d1.columns)
        proof = q2.replication_proof(d1, None, d2map=d2map, d6=None)
        self.assertGreater(proof["vs2csv"]["max_dev"], 0.1)

    def test_json_payload_keys_literal(self):
        payload = q2.replication_proof_json_payload(
            {"n_cells": 26565, "max_dev": 6.7e-16}, {"n_cells": 2200, "max_dev": 3e-16}
        )
        self.assertEqual(set(payload.keys()), {"vs2csv", "vs6csv", "口径"})
        self.assertEqual(payload["口径"], "Spearman 秩相关")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "proof.json"
            q2.dump_json(payload, out)
            reloaded = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(reloaded, payload)


class TestT15LeidenConsensus(unittest.TestCase):
    """MOD-05 S-2（玩具图 Z01 全参数包+防退化）+S-3（平局三连锁出序）。"""

    @staticmethod
    def _two_clique_rho():
        """两 clique（5+4 节点，ρ=0.9）+桥点（仅 2+1 条 0.45 弱边），跨簇 ρ=0.02，含一条负强对 −0.6。

        桥边配额设计：CPM 合并收益=Σ(w−γ)−γ·(非边数)，γ=0.05 下桥点对 B 侧只留 1 条边，
        使 A∪桥 与 B 的合并收益为 0.4−0.05×23<0（不合并）→ 恰两社区。
        """
        names = [f"n{i}" for i in range(10)]
        rho = pd.DataFrame(0.02, index=names, columns=names)
        a, b = names[:5], names[5:9]
        bridge = names[9]
        for grp in (a, b):
            for i in range(len(grp)):
                for j in range(i + 1, len(grp)):
                    rho.loc[grp[i], grp[j]] = rho.loc[grp[j], grp[i]] = 0.9
        rho.loc[bridge, names[0]] = rho.loc[names[0], bridge] = 0.45
        rho.loc[bridge, names[1]] = rho.loc[names[1], bridge] = 0.45
        rho.loc[bridge, names[5]] = rho.loc[names[5], bridge] = 0.45
        rho.loc[names[0], names[5]] = rho.loc[names[5], names[0]] = -0.6  # 负强对
        for i in names:
            rho.loc[i, i] = 1.0
        return rho

    def test_build_graph_edges_weights_and_negative_disclosure(self):
        import igraph as ig
        rho = self._two_clique_rho()
        g = q2.build_graph(rho, tau=0.4)
        self.assertIsInstance(g, ig.Graph)
        self.assertEqual(g.vcount(), 10)
        # 正边：C(5,2)+C(4,2)+3 桥边 = 10+6+3 = 19（负强对与 ρ=0.02 不入图）
        self.assertEqual(g.ecount(), 19)
        self.assertTrue(all(w >= 0.4 for w in g.es["weight"]))
        neg = q2.negative_pairs(rho, tau=0.4)
        self.assertEqual(list(neg.columns), ["node_a", "node_b", "rho"])
        self.assertEqual(len(neg), 1)
        self.assertEqual(neg.iloc[0]["rho"], -0.6)

    def test_consensus_two_cliques_two_communities_replayable(self):
        rho = self._two_clique_rho()
        g = q2.build_graph(rho, tau=0.4)
        # 玩具图放宽社区数界（Z01 断言 [10,100] 为真实 231 节点图预注册标定）
        r1 = q2.leiden_consensus(g, n_runs=5, min_communities=1, max_communities=100)
        r2 = q2.leiden_consensus(g, n_runs=5, min_communities=1, max_communities=100)
        self.assertEqual(r1["n_communities"], 2)
        self.assertEqual(r1["membership"], r2["membership"])  # 种子字面可重放
        # 两 clique 分别同社区
        m = dict(zip(g.vs["name"], r1["membership"]))
        self.assertEqual(len({m["n0"], m["n1"], m["n2"], m["n3"], m["n4"]}), 1)
        self.assertEqual(len({m["n5"], m["n6"], m["n7"], m["n8"]}), 1)
        self.assertNotEqual(m["n0"], m["n5"])

    def test_degenerate_all_isolated_graph_stops(self):
        import igraph as ig
        g = ig.Graph(n=10)  # 无边 → 全 singleton
        g.vs["name"] = [f"n{i}" for i in range(10)]
        with self.assertRaises(RuntimeError):
            q2.leiden_consensus(g, n_runs=3, min_communities=1, max_communities=100)

    def test_cluster_representative_tie_chain(self):
        import igraph as ig
        # 簇 {a,b,c}：加权度 a=b=1.4（平局）→ a 有簇外边总度 3>2 → a 胜
        edges = [("a", "b", 0.8), ("a", "c", 0.6), ("b", "c", 0.6), ("a", "d", 0.5)]
        g = ig.Graph.TupleList([e[:2] for e in edges], directed=False)
        g.es["weight"] = [e[2] for e in edges]
        g.vs["name"] = g.vs["name"]
        names = g.vs["name"]
        part = {"membership": [names.index("a"), names.index("b"),
                               names.index("c"), names.index("d")]}
        reps = q2.cluster_representatives(g, part)
        a_comm = part["membership"][0]
        self.assertEqual(reps[a_comm], "a")
        # 去掉簇外边：加权度与总度均平 → 字典序 m<x → m 胜
        edges2 = [("m", "x", 0.8), ("m", "c", 0.6), ("x", "c", 0.6)]
        g2 = ig.Graph.TupleList([e[:2] for e in edges2], directed=False)
        g2.es["weight"] = [e[2] for e in edges2]
        n2 = g2.vs["name"]
        part2 = {"membership": [n2.index("m"), n2.index("x"), n2.index("c")]}
        reps2 = q2.cluster_representatives(g2, part2)
        self.assertEqual(reps2[part2["membership"][0]], "m")


class TestT16ImportanceBorda(unittest.TestCase):
    """MOD-05 S-4（Borda 平票裁决/两版隔离）+S-6 部分（回簇已知最高 |ρ| 胜出）。"""

    @staticmethod
    def _imp_fixture_tie():
        """三方法构造三特征平均分全平（各 3.0）：en/f1 r1 f2 r2 f3 r3；gm 反序；pm 轮转。"""
        feats = ["f1", "f2", "f3", "f4"]
        enet = {"d0": pd.Series({"f1": 0.9, "f2": 0.8, "f3": 0.5, "f4": 0.1})}
        gbm = {"d0": pd.Series({"f2": 0.9, "f3": 0.8, "f1": 0.5, "f4": 0.1})}
        perm = {"d0": pd.Series({"f3": 0.9, "f1": 0.8, "f2": 0.7, "f4": 0.1})}
        return {"enet": enet, "gbm": gbm, "perm": perm}, feats

    def test_borda_scores_and_plain_order(self):
        imp, _ = self._imp_fixture_tie()
        top3 = q2.borda_top3(imp)
        self.assertEqual(list(top3.columns), ["维度", "rank1", "rank2", "rank3"])
        row = top3.iloc[0]
        # 平均分 f1=f2=f3=3.0 三平 → ENet 排名 f1(r1)>f2(r2)>f3(r3) 裁决；f4=1.0 出局
        self.assertEqual(row["rank1"], "f1")
        self.assertEqual(row["rank2"], "f2")
        self.assertEqual(row["rank3"], "f3")

    def test_borda_score_formula_p_plus_1_minus_rank(self):
        # p=4：rank1 得 4 分=120−rank 的 p+1−rank 通式
        imp, feats = self._imp_fixture_tie()
        scores = q2.borda_average_scores(imp["enet"]["d0"], imp["gbm"]["d0"],
                                         imp["perm"]["d0"])
        self.assertAlmostEqual(scores["f4"], 1.0)
        self.assertAlmostEqual(scores["f1"], 3.0)

    def test_borda_versions_isolated(self):
        imp, _ = self._imp_fixture_tie()
        top_a = q2.borda_top3(imp)
        imp2 = {"enet": {"d0": pd.Series({"f2": 0.9, "f1": 0.1})},
                "gbm": {"d0": pd.Series({"f2": 0.9, "f1": 0.1})},
                "perm": {"d0": pd.Series({"f2": 0.9, "f1": 0.1})}}
        top_b = q2.borda_top3(imp2, top_k=1)
        self.assertEqual(top_b.iloc[0]["rank1"], "f2")  # 前后版本互不污染
        self.assertEqual(top_a.iloc[0]["rank1"], "f1")

    def test_importance_recovers_dominant_feature_deterministic(self):
        rng = np.random.default_rng(3)
        n = 80
        X = pd.DataFrame(rng.normal(size=(n, 4)), columns=["a", "b", "c", "d"])
        z = pd.DataFrame({"d0": 3.0 * X["a"] + rng.normal(scale=0.05, size=n),
                          "d1": rng.normal(size=n)})
        imp = q2.importance(X, z)
        self.assertEqual(set(imp.keys()), {"enet", "gbm", "perm"})
        for m in ("enet", "gbm", "perm"):
            self.assertEqual(imp[m]["d0"].idxmax(), "a")
        imp_again = q2.importance(X, z)
        for m in ("enet", "gbm", "perm"):
            pd.testing.assert_series_equal(imp[m]["d0"], imp_again[m]["d0"])

    def test_expand_to_cluster_highest_abs_rho_member_wins(self):
        rng = np.random.default_rng(5)
        n = 60
        base = rng.normal(size=n)
        X = pd.DataFrame({
            "rep1": base + rng.normal(scale=0.5, size=n),   # |ρ(d0,rep1)| 较低
            "m1": base * 0.3 + rng.normal(scale=0.9, size=n),
            "m2": base * 0.9 + rng.normal(scale=0.15, size=n),  # |ρ(d0,m2)| 最高
        })
        z = pd.DataFrame({
            "d0": base + rng.normal(scale=0.1, size=n),  # m2 与 d0 的 |ρ| 应最高
            "d1": base * (-0.5) + rng.normal(scale=0.7, size=n),
        })
        partition = {"membership": [0, 0, 0]}
        top3 = pd.DataFrame({"维度": ["d0"], "rank": [1], "代表": ["rep1"]})
        out = q2.expand_to_cluster(top3, partition, X, z)
        self.assertEqual(list(out.columns),
                         ["维度", "rank", "代表", "簇内机制成员", "abs_rho"])
        self.assertEqual(out.iloc[0]["簇内机制成员"], "m2")
        self.assertGreater(out.iloc[0]["abs_rho"], 0.8)


class TestT17BootstrapCheckpoint(unittest.TestCase):
    """MOD-05 S-5：降配 B=10 检查点写-读-续跑、单 rng 无重复副本、完成态幂等。"""

    @staticmethod
    def _small_xy():
        rng = np.random.default_rng(13)
        n = 40
        X = pd.DataFrame(rng.normal(size=(n, 5)),
                         columns=[f"g{i}" for i in range(5)])
        X["d0x"] = 3.0 * X["g0"] + rng.normal(scale=0.05, size=n)
        z = pd.DataFrame({"d0": X["d0x"], "d1": X["g1"] * 2})
        return X, z

    def test_interrupt_resume_equals_one_shot(self):
        X, z = self._small_xy()
        with tempfile.TemporaryDirectory() as td:
            p_full = Path(td) / "full.pkl"
            p_res = Path(td) / "resume.pkl"
            full = q2.bootstrap500(X, z, B=10, resume=False, ckpt_path=p_full,
                                   checkpoint_every=10, progress_every=0, n_jobs=1)
            q2.bootstrap500(X, z, B=6, resume=False, ckpt_path=p_res,
                            checkpoint_every=3, progress_every=0, n_jobs=1)
            self.assertTrue(p_res.exists())
            import pickle
            with open(p_res, "rb") as fh:
                ck = pickle.load(fh)
            self.assertEqual(ck["done"], 6)
            self.assertIn("rng_state", ck)
            resumed = q2.bootstrap500(X, z, B=10, resume=True, ckpt_path=p_res,
                                      checkpoint_every=3, progress_every=0, n_jobs=1)
        self.assertEqual(resumed["B"], 10)
        self.assertEqual(resumed["replicate_indices"][:6], full["replicate_indices"][:6])
        self.assertEqual(resumed["replicate_indices"][6:], full["replicate_indices"][6:])
        self.assertEqual(resumed["sel_freq"], full["sel_freq"])
        self.assertEqual(resumed["top1_keep"], full["top1_keep"])

    def test_completed_checkpoint_idempotent_no_refit(self):
        X, z = self._small_xy()
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ck.pkl"
            done = q2.bootstrap500(X, z, B=10, resume=False, ckpt_path=p,
                                   checkpoint_every=5, progress_every=0, n_jobs=1)
            calls = {"n": 0}

            def _spy(*a, **k):
                calls["n"] += 1
                raise AssertionError("完成态不应重拟合")

            orig = q2._fit_replicate
            q2._fit_replicate = _spy
            try:
                again = q2.bootstrap500(X, z, B=10, resume=True, ckpt_path=p,
                                        checkpoint_every=5, progress_every=0, n_jobs=1)
            finally:
                q2._fit_replicate = orig
        self.assertEqual(again["sel_freq"], done["sel_freq"])
        self.assertEqual(again["top1_keep"], done["top1_keep"])
        self.assertEqual(calls["n"], 0)

    def test_single_rng_deterministic_repeat(self):
        X, z = self._small_xy()
        with tempfile.TemporaryDirectory() as td:
            a = q2.bootstrap500(X, z, B=5, resume=False,
                                ckpt_path=Path(td) / "a.pkl",
                                checkpoint_every=5, progress_every=0, n_jobs=1)
            b = q2.bootstrap500(X, z, B=5, resume=False,
                                ckpt_path=Path(td) / "b.pkl",
                                checkpoint_every=5, progress_every=0, n_jobs=1)
        self.assertEqual(a["replicate_indices"], b["replicate_indices"])
        self.assertEqual(a["sel_freq"], b["sel_freq"])
        # 主宰特征（d0x 或 g0）入选频率应为 1.0（每次副本 Top-3 必含）
        self.assertEqual(max(a["sel_freq"]["gbm"]["d0"].values()), 1.0)
        self.assertEqual(max(a["sel_freq"]["enet"]["d1"].values()), 1.0)

    def test_full_imp_reuse_equivalence(self):
        # D9#10：传入复用全量重要性（run() 已算 imp_post）与内部重算逐值相同
        X, z = self._small_xy()
        with tempfile.TemporaryDirectory() as td:
            ref = q2.bootstrap500(X, z, B=3, resume=False,
                                  ckpt_path=Path(td) / "a.pkl",
                                  checkpoint_every=3, progress_every=0, n_jobs=1)
            reuse = q2.bootstrap500(X, z, B=3, resume=False,
                                    ckpt_path=Path(td) / "b.pkl",
                                    checkpoint_every=3, progress_every=0, n_jobs=1,
                                    full_imp=q2.importance(X, z, n_jobs=1))
        self.assertEqual(ref["sel_freq"], reuse["sel_freq"])
        self.assertEqual(ref["top1_keep"], reuse["top1_keep"])


class TestT18ArgumentationIntegration(unittest.TestCase):
    """MOD-05 S-6（origin 落盘计数）+S-7（九件+pkl+F2/F3 schema 列名逐字）。"""

    def test_argumentation_layer_schema_and_origin(self):
        top3_exp = pd.DataFrame({
            "维度": ["d0", "d0", "d0"], "rank": [1, 2, 3],
            "代表": ["r1", "r1", "r2"], "簇内机制成员": ["m1", "m2", "r1"],
            "abs_rho": [0.9, 0.8, 0.7],
        })
        origin_map = {"m1": "Hops", "m2": "Yeast", "r1": "Others", "r2": "Malt"}
        tier_map = {"m1": "官方", "m2": "文献", "r1": "A.U.", "r2": "官方"}
        six_ref = {("m1", "d0"): 0.55}
        out = q2.argumentation_layer(top3_exp, origin_map, tier_map, six_ref)
        self.assertEqual(list(out.columns),
                         ["维度", "rank", "因素", "origin_main", "阈值档", "6csv参照"])
        self.assertEqual(len(out), 3)
        self.assertEqual(out.iloc[0]["因素"], "m1")
        self.assertEqual(out.iloc[0]["origin_main"], "Hops")
        self.assertEqual(out.iloc[1]["6csv参照"], "—")  # m2 无参照
        self.assertEqual(float(out.iloc[0]["6csv参照"]), 0.55)
        counts = q2.origin_main_counts(origin_map)
        self.assertEqual(counts, {"Hops": 1, "Yeast": 1, "Others": 1, "Malt": 1})

    def test_sixcsv_table_schema(self):
        d1 = _toy_feature_frame(n=40, p=6)
        z = _toy_z(n=40, k=3)
        sub = d1.columns[:4]
        rho_cross = pd.DataFrame(
            spearmanr(d1[sub], z).statistic[:4, 4:], index=sub, columns=z.columns
        )
        tab = q2.sixcsv_table(d1, z, rho_cross)
        self.assertEqual(list(tab.columns),
                         ["化合物", "维度", "rho_6csv", "rho_复算", "偏差"])
        self.assertEqual(len(tab), 12)  # 4×3
        self.assertLessEqual(tab["偏差"].abs().max(), 1e-15)

    def test_stability_and_jaccard_known_values(self):
        same = pd.Series({"a": 0.9, "b": 0.8, "c": 0.7, "d": 0.1})
        diff = pd.Series({"c": 0.9, "a": 0.8, "d": 0.7, "b": 0.1})
        imp_post = {"enet": {"d0": same.copy()}, "gbm": {"d0": same.copy()},
                    "perm": {"d0": same.copy()}}
        imp_pre = {"enet": {"d0": same.copy()}, "gbm": {"d0": diff.copy()},
                   "perm": {"d0": same.copy()}}
        boot = {
            "sel_freq": {"enet": {"d0": {"a": 0.8, "b": 0.6, "c": 0.4}},
                         "gbm": {"d0": {"a": 0.7, "b": 0.5, "c": 0.3}},
                         "perm": {"d0": {"a": 0.9, "b": 0.2, "c": 0.1}}},
            "top1_keep": {"enet": {"d0": 0.5}, "gbm": {"d0": 0.4},
                          "perm": {"d0": 0.6}},
            "B": 500,
        }
        jac, stab = q2.stability_and_jaccard(imp_post, imp_pre, boot)
        self.assertEqual(list(jac.columns),
                         ["版本", "ENet_GBM", "ENet_perm", "GBM_perm", "平均"])
        self.assertEqual(len(jac), 2)
        self.assertEqual(list(jac["版本"]), ["去共线前", "去共线后"])
        # 后版三法 Top-3 集全同 → Jaccard=1.0
        self.assertAlmostEqual(jac.iloc[1]["ENet_GBM"], 1.0)
        self.assertAlmostEqual(jac.iloc[1]["平均"], 1.0)
        # 前版 gbm Top-3={c,a,d} 与 enet {a,b,c} 交{a,c}并{a,b,c,d} → 2/4=0.5
        self.assertAlmostEqual(jac.iloc[0]["ENet_GBM"], 0.5)
        self.assertEqual(list(stab.columns),
                         ["维度", "方法", "bootstrap_top3_频率", "top1_保持频率"])
        self.assertEqual(len(stab), 3)  # 1 维 ×3 法
        # enet bootstrap_top3_频率 = 全数据 Top-3(a,b,c) 入选频率均值 (0.8+0.6+0.4)/3
        self.assertAlmostEqual(stab.iloc[0]["bootstrap_top3_频率"], 0.6)

    def test_produce_outputs_thirteen_files_schema(self):
        with tempfile.TemporaryDirectory() as td:
            ctx = self._build_ctx()
            q2.produce_outputs(ctx, Path(td))
            rd = Path(td)
            fd = rd / "figures_data"
            # 九件 + pkl
            top3 = pd.read_csv(rd / "问题2_Top3清单.csv", encoding="utf-8-sig")
            self.assertEqual(list(top3.columns),
                             ["维度", "rank1", "rank2", "rank3",
                              "rank1_频率", "rank2_频率", "rank3_频率"])
            stab = pd.read_csv(rd / "问题2_稳定性表.csv", encoding="utf-8-sig")
            self.assertEqual(list(stab.columns),
                             ["维度", "方法", "bootstrap_top3_频率", "top1_保持频率"])
            jac = pd.read_csv(rd / "问题2_方法间Jaccard.csv", encoding="utf-8-sig")
            self.assertEqual(list(jac.columns),
                             ["版本", "ENet_GBM", "ENet_perm", "GBM_perm", "平均"])
            self.assertEqual(len(jac), 2)
            exp = pd.read_csv(rd / "问题2_Top3回簇展开.csv", encoding="utf-8-sig")
            self.assertEqual(list(exp.columns),
                             ["维度", "rank", "代表", "簇内机制成员", "abs_rho"])
            arg = pd.read_csv(rd / "问题2_论证层_维度Top3与origin.csv",
                              encoding="utf-8-sig")
            self.assertEqual(list(arg.columns),
                             ["维度", "rank", "因素", "origin_main", "阈值档", "6csv参照"])
            six = pd.read_csv(rd / "问题2_6csv复算对照.csv", encoding="utf-8-sig")
            self.assertEqual(list(six.columns),
                             ["化合物", "维度", "rho_6csv", "rho_复算", "偏差"])
            neg = pd.read_csv(rd / "问题2_负强对披露.csv", encoding="utf-8-sig")
            self.assertEqual(list(neg.columns), ["node_a", "node_b", "rho"])
            proof = json.loads((rd / "问题2_复现证明_原始值口径.json")
                               .read_text(encoding="utf-8"))
            self.assertEqual(set(proof.keys()), {"vs2csv", "vs6csv", "口径"})
            summ = json.loads((rd / "问题2_汇总.json").read_text(encoding="utf-8"))
            for key in ("社区数", "代表数", "τ扫描", "Jaccard两版", "Top-1频率",
                        "SHAP砍除声明", "复现证明摘要", "origin计数", "GBM全局对照"):
                self.assertIn(key, summ)
            self.assertTrue((rd / "问题2_bootstrap检查点.pkl").exists())
            # F2/F3 契约件
            f2n = pd.read_csv(fd / "F2_网络节点.csv", encoding="utf-8-sig")
            self.assertEqual(list(f2n.columns),
                             ["node", "node_type", "community_id",
                              "is_representative", "weighted_degree"])
            self.assertEqual(len(f2n), 6)
            f2e = pd.read_csv(fd / "F2_网络边.csv", encoding="utf-8-sig")
            self.assertEqual(list(f2e.columns), ["src", "dst", "rho"])
            f3j = pd.read_csv(fd / "F3_Jaccard.csv", encoding="utf-8-sig")
            self.assertEqual(list(f3j.columns), ["版本", "配对", "jaccard"])
            # D9 致命#1 修复口径：每版单值行（D1-R19 三配对算术平均），exact 2 行
            self.assertEqual(len(f3j), 2)
            self.assertEqual(list(f3j["配对"]), ["三法平均", "三法平均"])
            detail = summ["jaccard_detail"]["去共线后"]
            self.assertEqual(set(detail.keys()),
                             {"ENet_GBM", "ENet_perm", "GBM_perm"})
            self.assertAlmostEqual(
                f3j.iloc[1]["jaccard"],
                sum(detail.values()) / 3.0, places=12)
            f3s = pd.read_csv(fd / "F3_稳定性频率.csv", encoding="utf-8-sig")
            self.assertEqual(list(f3s.columns),
                             ["维度", "ENet_top3_freq", "GBM_top3_freq",
                              "perm_top3_freq", "ENet_top1_keep",
                              "GBM_top1_keep", "perm_top1_keep"])

    @staticmethod
    def _build_ctx():
        """合成 6 节点小语境（2 簇、2 维、3 特征候选），驱动 produce_outputs 全件。"""
        rng = np.random.default_rng(21)
        n = 50
        base = rng.normal(size=n)
        X = pd.DataFrame({"rep1": base + rng.normal(scale=0.2, size=n),
                          "m1": base * 0.5 + rng.normal(scale=0.8, size=n),
                          "rep2": rng.normal(size=n),
                          "m2": rng.normal(size=n) * 0.5 + base * 0.4,
                          "x1": rng.normal(size=n),
                          "x2": rng.normal(size=n)})
        z = pd.DataFrame({"d0": base + rng.normal(scale=0.3, size=n),
                          "d1": rng.normal(size=n)})
        rho = pd.DataFrame(spearmanr(X).statistic,
                           index=X.columns, columns=X.columns)
        membership = [0, 0, 1, 1, 1, 1]
        imp = {m: {"d0": pd.Series({c: abs(spearmanr(X[c], z["d0"]).statistic)
                                    for c in X.columns})}
               for m in ("enet", "gbm", "perm")}
        for m in imp:
            imp[m]["d1"] = pd.Series({c: abs(spearmanr(X[c], z["d1"]).statistic)
                                      for c in X.columns})
        boot = {"sel_freq": {m: {"d0": {c: 0.5 for c in X.columns[:3]},
                                 "d1": {c: 0.4 for c in X.columns[:3]}}
                             for m in imp},
                "top1_keep": {m: {"d0": 0.45, "d1": 0.39} for m in imp},
                "B": 10}
        top3 = q2.borda_top3(imp)
        top3_long = q2.top3_to_long(top3)
        top3_exp = q2.expand_to_cluster(top3_long, {"membership": membership}, X, z)
        return {
            "proof": {"vs2csv": {"n_cells": 15, "max_dev": 1e-16},
                      "vs6csv": {"n_cells": 20, "max_dev": 2e-16},
                      "口径": "Spearman 秩相关"},
            "rho": rho, "tau": 0.4,
            "node_types": {"x1": "理化", "x2": "Σ汇总列"},
            "partition": {"membership": membership},
            "reps": {0: "rep1", 1: "rep2"},
            "n_communities": 2,
            "top3_post": top3, "top3_expanded": top3_exp,
            "imp_post": imp, "imp_pre": imp,
            "boot": boot,
            "origin_map": {"rep1": "Yeast", "m1": "Hops", "rep2": "Malt",
                           "m2": "Spices"},
            "tier_map": {"rep1": "官方", "m1": "文献", "rep2": "—", "m2": "A.U."},
            "six_ref": {("m1", "d0"): 0.4},
            "six_table": pd.DataFrame({
                "化合物": ["rep1"], "维度": ["d0"], "rho_6csv": [0.3],
                "rho_复算": [0.3], "偏差": [0.0]}),
            "neg_pairs": pd.DataFrame({"node_a": ["a"], "node_b": ["b"],
                                       "rho": [-0.5]}),
            "tau_scan": [{"tau": 0.3, "n_communities": 5},
                         {"tau": 0.5, "n_communities": 9}],
            "gbm_global": {"top20_overlap": 7, "rank_spearman": 0.43,
                           "声明": "目标不同质，仅全局对照"},
            "boot_checkpoint": {"done": 10, "rng_state": None, "acc": [],
                                "idx_acc": []},
        }


if __name__ == "__main__":
    unittest.main()
