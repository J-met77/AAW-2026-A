# -*- coding: utf-8 -*-
"""D7 问题2 单元测试（先红后绿，按 seam 逐循环增写）。

seam 清单（交办单确认）：Borda 计分、共识聚类小图行为、簇代表平局规则。
运行：python -m unittest tests.test_q2 -v   （在 流水线\code 目录下）
"""
import sys
import unittest
from pathlib import Path

import numpy as np

CODE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_DIR / "src"))

import q2_pipeline as q2  # noqa: E402


class TestBordaTopK(unittest.TestCase):
    """Borda 计分：每法按 |·| 排名，赋 p+1−rank 分，三法平均取前 k。

    手算样例（规格 §4.3）：p=4 个特征 a,b,c,d，三法打分——
      m1: a=5, b=3.5, c=1, d=0   -> 排名 a1 b2 c3 d4 -> 分 4,3,2,1
      m2: b=2.0, a=1.9, c=0, d=0 -> 排名 b1 a2 c3 d4 -> 分 4,3,2,1
      m3: c=7, a=6, d=5.5, b=0   -> 排名 c1 a2 d3 b4 -> 分 4,3,2,1
      平均：a=(4+3+3)/3=10/3；b=(3+4+1)/3=8/3；c=(2+2+4)/3=8/3；d=(1+1+2)/3=4/3
      Top-3 = [a, b, c]（b/c 同分 8/3，按字典序破平局）
    """

    def test_hand_example_top3(self):
        scores = {
            "m1": {"a": 5.0, "b": 3.5, "c": 1.0, "d": 0.0},
            "m2": {"b": 2.0, "a": 1.9, "c": 0.0, "d": 0.0},
            "m3": {"c": 7.0, "a": 6.0, "d": 5.5, "b": 0.0},
        }
        top = q2.borda_topk(scores, k=3)
        self.assertEqual(top, ["a", "b", "c"])

    def test_absolute_value_ranking(self):
        """负系数（ENet）按 |·| 参与排名。"""
        scores = {
            "m1": {"a": -9.0, "b": 1.0, "c": 2.0, "d": 0.0},
            "m2": {"a": -8.0, "b": 0.5, "c": 0.4, "d": 0.1},
            "m3": {"a": 7.0, "b": 0.2, "c": 0.1, "d": 0.3},
        }
        top = q2.borda_topk(scores, k=2)
        self.assertEqual(top[0], "a")  # 三法均为 |·| 第一

    def test_k_larger_than_pool(self):
        scores = {"m1": {"x": 1.0, "y": 2.0}, "m2": {"x": 3.0, "y": 4.0}}
        top = q2.borda_topk(scores, k=5)
        self.assertEqual(sorted(top), ["x", "y"])


class TestConsensusMembership(unittest.TestCase):
    """共识聚类小图行为（规格 §4.2）：共簇频率矩阵 ≥0.5 建共识图 → 终划分 Leiden。

    小图构造：8 节点两组各 4 个，组内共簇频率 1.0、组间 0.0——
    共识图两个连通块，终划分必须还原两组；同一组的节点 label 相同、
    不同组 label 相异。种子固定 → 重复调用结果一致。
    """

    def _two_group_freq(self):
        n = 8
        P = np.zeros((n, n))
        for i in range(n):
            for j in range(n):
                P[i, j] = 1.0 if (i < 4) == (j < 4) else 0.0
        return P

    def test_recovers_two_groups(self):
        mem = q2.consensus_membership(self._two_group_freq(), resolution=0.5, seed=2026)
        self.assertEqual(len(mem), 8)
        self.assertEqual(len(set(mem[:4])), 1)
        self.assertEqual(len(set(mem[4:])), 1)
        self.assertNotEqual(mem[0], mem[4])

    def test_single_block(self):
        n = 5
        P = np.ones((n, n))
        mem = q2.consensus_membership(P, resolution=0.5, seed=2026)
        self.assertEqual(len(set(mem.tolist())), 1)

    def test_deterministic_seed(self):
        P = self._two_group_freq()
        m1 = q2.consensus_membership(P, resolution=0.5, seed=2026)
        m2 = q2.consensus_membership(P, resolution=0.5, seed=2026)
        self.assertEqual(m1.tolist(), m2.tolist())

    def test_three_blocks(self):
        """三组（组规模 3/2/2）→ 3 个社区。"""
        groups = [[0, 1, 2], [3, 4], [5, 6]]
        n = 7
        P = np.zeros((n, n))
        for g in groups:
            for i in g:
                for j in g:
                    P[i, j] = 1.0
        mem = q2.consensus_membership(P, resolution=0.5, seed=2026)
        self.assertEqual(len(set(mem.tolist())), 3)


class TestClusterRepresentatives(unittest.TestCase):
    """簇代表（规格 §4.3）：簇内加权度最大；平局→总度→字典序。"""

    def test_max_weighted_degree_wins(self):
        # 两簇 {0,1,2} 与 {3,4}；节点 1 加权度最大
        mem = np.array([0, 0, 0, 1, 1])
        wdeg = {0: 2.0, 1: 5.0, 2: 1.0, 3: 3.0, 4: 2.5}
        deg = {0: 2, 1: 2, 2: 1, 3: 2, 4: 1}
        names = {i: f"n{i}" for i in range(5)}
        reps = q2.cluster_representatives(mem, wdeg, deg, names)
        self.assertEqual(reps, [1, 3])

    def test_tie_broken_by_total_degree(self):
        # 簇 0 内节点 0/1 加权度相同（3.0），但节点 1 总度更大 → 代表=1
        mem = np.array([0, 0, 0])
        wdeg = {0: 3.0, 1: 3.0, 2: 0.0}
        deg = {0: 2, 1: 3, 2: 0}
        names = {i: f"n{i}" for i in range(3)}
        reps = q2.cluster_representatives(mem, wdeg, deg, names)
        self.assertEqual(reps, [1])

    def test_full_tie_broken_lexicographic(self):
        # 加权度与总度全同 → 节点名典序最小者（nA < nB）
        mem = np.array([0, 0])
        wdeg = {0: 2.0, 1: 2.0}
        deg = {0: 2, 1: 2}
        names = {0: "nB", 1: "nA"}
        reps = q2.cluster_representatives(mem, wdeg, deg, names)
        self.assertEqual(reps, [1])

    def test_isolated_singleton_cluster(self):
        # 孤立节点自成簇且为代表（不入图节点仍占一席）
        mem = np.array([0, 1])
        wdeg = {0: 0.0, 1: 4.0}
        deg = {0: 0, 1: 2}
        names = {0: "iso", 1: "hub"}
        reps = q2.cluster_representatives(mem, wdeg, deg, names)
        self.assertEqual(sorted(reps), [0, 1])


if __name__ == "__main__":
    unittest.main()
