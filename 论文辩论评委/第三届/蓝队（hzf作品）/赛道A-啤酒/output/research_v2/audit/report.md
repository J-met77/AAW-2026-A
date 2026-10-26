# v2 独立审计

**状态：PASSED。** 全部五部分实测完成。

- 协议 SHA256：`640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524`。
- 检查数 1112；失败 0；耗时 44.90 秒。
- 不调用或照抄作者 validate；独立使用原附件、保存预测/模型/抽样映射、重新拟合及数学复算。
- [逐项检查](<checks.json>)保留所有实测失败；[历史运行](<runs/20261023T155354958482Z.json>)不覆盖旧失败。

|部分|状态|逐项数|
|---|---|---:|
|integrity|passed|8|
|evidence|passed|56|
|q1|passed|383|
|q2|passed|118|
|q3|passed|544|
|audit_runtime|passed|3|

## 独立重算主数字

### integrity

```json
{
  "baseline_files": 206,
  "protocol_sha256": "640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524",
  "baseline_manifest_sha256": "f55285639b575c6d03e747be3a3968208ea5ff7d6bc71878dcf38971b57d1f70"
}
```

### evidence

```json
{
  "additional_source_files_byte_checked": 17,
  "public_source_files_byte_checked": 7,
  "public_max_abs_difference": {
    "1": 8.881784197001252e-16,
    "4": 1.1102230246251565e-16,
    "7": 8.881784197001252e-16
  },
  "maximum_log10_error": 2.9231044816377164e-09,
  "chemical_missing_cells": 73,
  "panel_beer_id_unique": 96
}
```

### q1

```json
{
  "primary_selector_nrmse": 0.8613761132473698,
  "marginal_coverage": 0.89104,
  "mean_interval_width": 1.457738416667308,
  "n_ood": 245,
  "calibration_order_k": 37,
  "independent_scope": "All saved predictions, training-state statistics, roles, tuning arithmetic, 90 masks and APIs; not a second full 330-fit model-selection experiment."
}
```

### q2

```json
{
  "primary_top3_mean_frequency": 0.3298666666666667,
  "primary_top3_median_frequency": 0.255,
  "primary_top3_frequency_ge_half": 28,
  "all_sign_reversals": 2723,
  "negative_mean_individual_impacts": 5478,
  "independent_bootstrap_refits": 400,
  "independent_nonlinear_refits": 5,
  "independent_permutation_replays": 1995
}
```

### q3

```json
{
  "independently_bit_identical_generation_blocks": 1980,
  "same_C_source_comparison": [
    {
      "point": "source",
      "weighting": "pooled33_C_source_occurrences",
      "B_target_recognition": 0.030303030303030304,
      "B_target_probability": 0.04726225358988171,
      "B_target_distance": 0.9967376163496316,
      "A_target_distance": 0.9713284286788052,
      "dChange": 0.0,
      "dID": 1.1067168594840007e-16
    },
    {
      "point": "source",
      "weighting": "equal9_split_mean",
      "B_target_recognition": 0.027777777777777776,
      "B_target_probability": 0.04677201177695063,
      "B_target_distance": 1.0008340896829957,
      "A_target_distance": 0.9763246074277556,
      "dChange": 0.0,
      "dID": 1.116035512979514e-16
    },
    {
      "point": "source",
      "weighting": "all250_fit_descriptive",
      "B_target_recognition": 0.0,
      "B_target_probability": 0.01764806640247304,
      "B_target_distance": 0.9479446010289128,
      "A_target_distance": 0.9479446010289128,
      "dChange": 0.0,
      "dID": 1.3563731078534033e-16
    },
    {
      "point": "legacy_alpha1_rho1",
      "weighting": "pooled33_C_source_occurrences",
      "B_target_recognition": 0.18181818181818182,
      "B_target_probability": 0.09340462343993391,
      "B_target_distance": 0.8870085399546304,
      "A_target_distance": 0.7876749585773177,
      "dChange": 0.47092641381774447,
      "dID": 0.20715567754291553
    },
    {
      "point": "legacy_alpha1_rho1",
      "weighting": "equal9_split_mean",
      "B_target_recognition": 0.19444444444444442,
      "B_target_probability": 0.09253495757371824,
      "B_target_distance": 0.8891692888058006,
      "A_target_distance": 0.7887272160114683,
      "dChange": 0.47535615981704876,
      "dID": 0.2111047728883442
    },
    {
      "point": "legacy_alpha1_rho1",
      "weighting": "all250_fit_descriptive",
      "B_target_recognition": 0.8181818181818182,
      "B_target_probability": 0.24495862978311617,
      "B_target_distance": 0.7216113644109328,
      "A_target_distance": 0.7216113644109328,
      "dChange": 0.4694158607139304,
      "dID": 0.1983275135749814
    },
    {
      "point": "new_fixed_budget",
      "weighting": "pooled33_C_source_occurrences",
      "B_target_recognition": 0.09090909090909091,
      "B_target_probability": 0.07864560400891973,
      "B_target_distance": 0.628064353467364,
      "A_target_distance": 0.5479869573784375,
      "dChange": 0.476089662743564,
      "dID": 0.4008400180029547
    },
    {
      "point": "new_fixed_budget",
      "weighting": "equal9_split_mean",
      "B_target_recognition": 0.09259259259259259,
      "B_target_probability": 0.07803607557776657,
      "B_target_distance": 0.6305906786544274,
      "A_target_distance": 0.5513723298850669,
      "dChange": 0.4764114278210928,
      "dID": 0.40037807182908614
    },
    {
      "point": "new_fixed_budget",
      "weighting": "all250_fit_descriptive",
      "B_target_recognition": 0.2727272727272727,
      "B_target_probability": 0.13827355206298503,
      "B_target_distance": 0.5245219395186749,
      "A_target_distance": 0.5245219395186749,
      "dChange": 0.4743001862206992,
      "dID": 0.36404490659351935
    }
  ],
  "n_eval_generated": 79200,
  "n_final_generated": 6000,
  "n_migration_candidates": 2816,
  "n_source_occurrences": 44,
  "max_objective_abs_error": 2.220446049250313e-16,
  "all_ten_matched_ED_worse_than_real_baseline": true,
  "main_matched_ED": 0.6456655632031821,
  "real_matched_ED": 0.5658492903896556,
  "solver_failure_events": [
    {
      "candidate_id": "1_119_19",
      "selected": false,
      "pareto": true,
      "status": "ABNORMAL_TERMINATION_IN_LNSRCH",
      "projected_gradient_inf": 1.909983227132983e-09,
      "upper_violation_max": 0.0,
      "global_optimality_certified": false
    },
    {
      "candidate_id": "7_230_57",
      "selected": false,
      "pareto": true,
      "status": "ABNORMAL_TERMINATION_IN_LNSRCH",
      "projected_gradient_inf": 1.1265386956615941e-09,
      "upper_violation_max": 2.220446049250313e-16,
      "global_optimality_certified": false
    },
    {
      "candidate_id": "7_209_54",
      "selected": false,
      "pareto": false,
      "status": "ABNORMAL_TERMINATION_IN_LNSRCH",
      "projected_gradient_inf": 1.0672471795203364e-09,
      "upper_violation_max": 2.220446049250313e-16,
      "global_optimality_certified": false
    }
  ],
  "independent_numeric_routes": {
    "LedoitWolf_XtX": {
      "calls": 120,
      "warning_count": 360,
      "warning_messages": {
        "divide by zero encountered in matmul": 120,
        "overflow encountered in matmul": 120,
        "invalid value encountered in matmul": 120
      },
      "max_numpy_einsum_error": 0.0,
      "max_blas_einsum_error": 0.0,
      "all_close": true,
      "max_operand_product_bound": 25598.85861267804,
      "trigger_examples": [
        {
          "left_shape": [
            231,
            83
          ],
          "right_shape": [
            83,
            231
          ],
          "max_abs_left": 8.083056378945786,
          "max_abs_right": 8.083056378945786,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            231,
            84
          ],
          "right_shape": [
            84,
            231
          ],
          "max_abs_left": 6.862156970318425,
          "max_abs_right": 6.862156970318425,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            231,
            84
          ],
          "right_shape": [
            84,
            231
          ],
          "max_abs_left": 6.862156970318425,
          "max_abs_right": 6.862156970318425,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        }
      ]
    },
    "LedoitWolf_X2tX2": {
      "calls": 120,
      "warning_count": 360,
      "warning_messages": {
        "divide by zero encountered in matmul": 120,
        "overflow encountered in matmul": 120,
        "invalid value encountered in matmul": 120
      },
      "max_numpy_einsum_error": 0.0,
      "max_blas_einsum_error": 0.0,
      "all_close": true,
      "max_operand_product_bound": 2621206.2490875227,
      "trigger_examples": [
        {
          "left_shape": [
            231,
            83
          ],
          "right_shape": [
            83,
            231
          ],
          "max_abs_left": 65.33580042521616,
          "max_abs_right": 65.33580042521616,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            231,
            84
          ],
          "right_shape": [
            84,
            231
          ],
          "max_abs_left": 47.08919828528975,
          "max_abs_right": 47.08919828528975,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            231,
            84
          ],
          "right_shape": [
            84,
            231
          ],
          "max_abs_left": 47.08919828528975,
          "max_abs_right": 47.08919828528975,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        }
      ]
    },
    "Logistic_scores": {
      "calls": 2033,
      "warning_count": 6099,
      "warning_messages": {
        "divide by zero encountered in matmul": 2033,
        "overflow encountered in matmul": 2033,
        "invalid value encountered in matmul": 2033
      },
      "max_numpy_einsum_error": 1.0658141036401503e-14,
      "max_blas_einsum_error": 1.0658141036401503e-14,
      "all_close": true,
      "max_operand_product_bound": 1129.9001076353763,
      "trigger_examples": [
        {
          "left_shape": [
            83,
            231
          ],
          "right_shape": [
            231,
            22
          ],
          "max_abs_left": 22.256889145701848,
          "max_abs_right": 0.12600587957984313,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            40,
            231
          ],
          "right_shape": [
            231,
            22
          ],
          "max_abs_left": 5.966499550626542,
          "max_abs_right": 0.12600587957984313,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            40,
            231
          ],
          "right_shape": [
            231,
            22
          ],
          "max_abs_left": 6.089655465996546,
          "max_abs_right": 0.12600587957984313,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        }
      ]
    },
    "Ridge_prediction": {
      "calls": 10125,
      "warning_count": 30375,
      "warning_messages": {
        "divide by zero encountered in matmul": 10125,
        "overflow encountered in matmul": 10125,
        "invalid value encountered in matmul": 10125
      },
      "max_numpy_einsum_error": 3.552713678800501e-15,
      "max_blas_einsum_error": 7.993605777301127e-15,
      "all_close": true,
      "max_operand_product_bound": 1505.3284261528804,
      "trigger_examples": [
        {
          "left_shape": [
            28,
            226
          ],
          "right_shape": [
            226,
            1
          ],
          "max_abs_left": 9.58185311086309,
          "max_abs_right": 0.10526680184780801,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            28,
            226
          ],
          "right_shape": [
            226,
            1
          ],
          "max_abs_left": 9.58185311086309,
          "max_abs_right": 0.1063134477384782,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            28,
            226
          ],
          "right_shape": [
            226,
            1
          ],
          "max_abs_left": 9.58185311086309,
          "max_abs_right": 0.14958314776591056,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        }
      ]
    },
    "Gaussian_generation": {
      "calls": 1206,
      "warning_count": 3618,
      "warning_messages": {
        "divide by zero encountered in matmul": 1206,
        "overflow encountered in matmul": 1206,
        "invalid value encountered in matmul": 1206
      },
      "max_numpy_einsum_error": 4.884981308350689e-15,
      "max_blas_einsum_error": 4.884981308350689e-15,
      "all_close": true,
      "max_operand_product_bound": 969.2456558597991,
      "trigger_examples": [
        {
          "left_shape": [
            40,
            231
          ],
          "right_shape": [
            231,
            231
          ],
          "max_abs_left": 4.017511422318294,
          "max_abs_right": 0.8509893539456291,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            40,
            231
          ],
          "right_shape": [
            231,
            231
          ],
          "max_abs_left": 3.9926974649381495,
          "max_abs_right": 0.8509893539456291,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            40,
            231
          ],
          "right_shape": [
            231,
            231
          ],
          "max_abs_left": 4.419892999984179,
          "max_abs_right": 0.8509893539456291,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        }
      ]
    },
    "Factor_generation": {
      "calls": 201,
      "warning_count": 603,
      "warning_messages": {
        "divide by zero encountered in matmul": 201,
        "overflow encountered in matmul": 201,
        "invalid value encountered in matmul": 201
      },
      "max_numpy_einsum_error": 0.0,
      "max_blas_einsum_error": 0.0,
      "all_close": true,
      "max_operand_product_bound": 33.52355055364405,
      "trigger_examples": [
        {
          "left_shape": [
            40,
            8
          ],
          "right_shape": [
            8,
            231
          ],
          "max_abs_left": 3.010312749054417,
          "max_abs_right": 0.7784892350372359,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            40,
            8
          ],
          "right_shape": [
            8,
            231
          ],
          "max_abs_left": 3.6726273781607843,
          "max_abs_right": 0.7784892350372359,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            40,
            8
          ],
          "right_shape": [
            8,
            231
          ],
          "max_abs_left": 3.267492844226844,
          "max_abs_right": 0.7784892350372359,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        }
      ]
    },
    "Copula_generation": {
      "calls": 201,
      "warning_count": 603,
      "warning_messages": {
        "divide by zero encountered in matmul": 201,
        "overflow encountered in matmul": 201,
        "invalid value encountered in matmul": 201
      },
      "max_numpy_einsum_error": 4.6629367034256575e-15,
      "max_blas_einsum_error": 4.6629367034256575e-15,
      "all_close": true,
      "max_operand_product_bound": 830.4299361296578,
      "trigger_examples": [
        {
          "left_shape": [
            40,
            231
          ],
          "right_shape": [
            231,
            231
          ],
          "max_abs_left": 4.017511422318294,
          "max_abs_right": 0.7265363261916528,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            40,
            231
          ],
          "right_shape": [
            231,
            231
          ],
          "max_abs_left": 3.9926974649381495,
          "max_abs_right": 0.7265363261916528,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            40,
            231
          ],
          "right_shape": [
            231,
            231
          ],
          "max_abs_left": 4.419892999984179,
          "max_abs_right": 0.7265363261916528,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        }
      ]
    },
    "Migration_conditional_adjustment": {
      "calls": 44,
      "warning_count": 132,
      "warning_messages": {
        "divide by zero encountered in matmul": 44,
        "overflow encountered in matmul": 44,
        "invalid value encountered in matmul": 44
      },
      "max_numpy_einsum_error": 0.0,
      "max_blas_einsum_error": 0.0,
      "all_close": true,
      "max_operand_product_bound": 17.523650773626706,
      "trigger_examples": [
        {
          "left_shape": [
            231,
            9
          ],
          "right_shape": [
            9,
            9
          ],
          "max_abs_left": 0.6239280584796588,
          "max_abs_right": 2.1422819401628823,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            231,
            9
          ],
          "right_shape": [
            9,
            9
          ],
          "max_abs_left": 0.6239280584796588,
          "max_abs_right": 2.1422819401628823,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        },
        {
          "left_shape": [
            231,
            9
          ],
          "right_shape": [
            9,
            9
          ],
          "max_abs_left": 0.6239280584796588,
          "max_abs_right": 2.1422819401628823,
          "messages": [
            "divide by zero encountered in matmul",
            "overflow encountered in matmul",
            "invalid value encountered in matmul"
          ]
        }
      ]
    }
  }
}
```

## 失败登记

本次已执行检查无失败；不代表下列现实门禁解除。

## 仍不可解除的结论边界

- Same 250 beers after inspecting v1: exploratory reanalysis, not new external/confirmatory validation.
- Original per-taster 0–6 ratings and normalization/attendance parameters are not identified; raw output remains NA.
- Q1 intervals are marginal processed-response intervals under exchangeability; not joint50 or automatic OOD/missingness guarantees.
- Q2 bootstrap frequency is empirical algorithm stability, not causal confidence; full-X reference groups are descriptive/transductive.
- Single within-style permutation has limited power; zero/negative loss changes do not prove no dependence.
- All five aggregate formulas are unverified; statistical residual bands are not physical identities.
- Missing Diacetyl baselines and missing MeSH/nonenal thresholds stay unknown; zero-bound assumptions are not observed certificates.
- Chemical feasibility and Pareto membership do not establish optimal brewing, true target style, real stale-hops nonincrease or sensory safety.
- New batches/producers, organizer answers, raw individual ratings, blinded tasting and brewing experiments remain unavailable.

## 范围与限制

- Q1：复核全部已存OOF/区间/缺失预测、训练状态、内外角色和选择运算；不是第二次完整330次嵌套训练。
- Q2：独立400次bootstrap全候选重拟合、全部重建组及匹配、五折森林与全部列/组置换。
- Q3：独立A/B变换、十配置生成与分布指标、原单位缺陷和全部目标/Pareto/预算选择；不调用作者生成器/核验函数。
- 独立只读核对来源：[原论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/)、[作者资料](https://zenodo.org/records/10653704)、[气味综述](https://www.mdpi.com/2304-8158/14/24/4287)。原始来源缓存不复制进审计或公开上传。
