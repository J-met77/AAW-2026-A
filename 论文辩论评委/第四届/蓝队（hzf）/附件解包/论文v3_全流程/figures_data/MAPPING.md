# figures_data 数据契约映射表（L10 建立，P15 审计抽查用）

- 原则：图内容零改动；本目录只登记每张图绘制时所依赖的结果表（源文件逐字节复制，源路径均相对 `蓝队（hzf作品）\赛道A-啤酒\output\`）。
- 溯源链：图 ← 生成代码（`code\research_v2\*.py` / `code\plot_main_v2.py`）← 本目录数据件。

| 数据件（本目录） | 源路径（output\ 下，只读） | 供养图 | 生成代码位置 | 关键列/核对要点 |
|---|---|---|---|---|
| fig02_data_q1_metrics.csv | research_v2\q1\metrics.csv | 图2 六候选折外误差 | research_v2\q1_research.py L196–199 | model / primary_fold_macro_nrmse；7 行含 NestedSelector=0.861376，与 s4a 正文六数一致 |
| fig03_data_network_nodes.csv | q2\network_nodes.csv（首轮冻结节点表） | 图3 共表达结构 | code\plot_main_v2.py L20–72（重呈现，不改数据） | feature/network_name/degree/weighted_degree/community；连接节点 69 行（degree>0） |
| fig03_data_network_edges.csv | q2\network_edges_compounds.csv（首轮冻结边表） | 图3 同上 | 同上 L34 | 97 条边（主阈值 0.70） |
| fig04_data_top3_all_50.csv | research_v2\q2\top3_all_50_dimensions.csv | 图4 稳定性×方向×置换交叉核对 | research_v2\q2_research.py L579–588 | 150 主配对行；consensus_stratified_frequency / consensus_ordinary_frequency / imputed_marginal_rank_correlation / style_adjusted_rank_correlation / marginal_adjusted_sign_flip / nonlinear_mean_delta_MSE |
| fig05_data_summary_metrics.csv | research_v2\q3\summary_metrics.csv | 图5 十配置生成对照 | research_v2\q3_research.py L465–482 | config / matched_ED / matched_baseline=0.565849 / diversity_ratio / exact_copy |
- L15 排版处置（2026-10-26，L14 交接「图5 字号 4.2pt 放大试排」）：图5 改 `sidewaysfigure[p]` 整页横排，宽度 `width=0.95\textwidth`（约454pt）→`width=\textheight`（约697pt），放大 1.53 倍，图内最小字号 4.2pt→约 6.4pt；图件仍为 figures\fig05_generation_comparison.pdf（与 output\q3\fig05_generation_comparison.pdf 同源），图注与内容零改动（chapters/s4c 仅浮动体形式变化，已加 % L15-LAYOUT 标注）。
ig05_generation_comparison.pdf`（与 `output\q3
ig05_generation_comparison.pdf` 同源），图注与内容零改动（chapters/s4c 仅浮动体形式变化，已加 `% L15-LAYOUT` 标注）。
| fig06_data_migration_candidates.csv.gz | research_v2\q3\migration_candidates.csv.gz | 图6 迁移 Pareto | research_v2\q3_research.py L483–496 | final 轮（split==-1）候选 dChange/dT/dID/pareto/selected |
| fig06_data_migration_selected.csv | research_v2\q3\migration_selected.csv | 图6 星标（固定预算代表） | 同上 | 11 源代表行 |
| fig07_data_interval_per_target.csv | research_v2\q1\interval_per_target.csv | 图7 区间覆盖—宽度 | research_v2\q1_research.py L205–212 | target / coverage / mean_width（50 行；总体覆盖 89.104%、平均宽度 1.457738 由 run_summary.json 冻结） |
| fig08_data_missingness_summary.csv | research_v2\q1\missingness_summary.csv | 图8 缺失敏感性 | research_v2\q1_research.py L213–220 | mechanism / rate / primary_mean / primary_sd_over_seeds（6 行=MCAR/MAR×3 档）；参考线 0.861376 取 fig02_data_q1_metrics.csv |
| fig09_data_sensory_transfer_summary.csv | research_v2\q3\sensory_transfer_summary.csv | 图9 感官代理冲突 | research_v2\q3_diagnostics.py L274–288 | target / mean_delta / max_delta（picks=X4vg/diacetyl/dms/stale_hops/t2n；X4vg mean=+0.304987、stale_hops mean=−0.095814、max=+0.153892） |
| fig10_data_ood_diagnostics.csv | research_v2\q1\ood_diagnostics.csv | 图10（预留未启用） | research_v2\q1_research.py L221–227 | robust_max_abs_z / sample_train_sd_rmse / ood_flag（245/250 标记） |

- 图1（总体研究路线）：纯示意流程图，无数据依赖（plot_main_v2.py 手绘框图，"Presentation only; no experimental values"），故无数据件。
- 附表 A-1 数据源（50 维 Top3 全量）与 fig04 同源：research_v2\q2\top3_all_50_dimensions.csv，附录由 L15 组装时引用。
