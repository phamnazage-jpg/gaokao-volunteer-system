# crowd_db「31 省全 high」降级影响评估（2026-09-22）

> 背景：2026-09-21 全面 Review 的 C4 发现——`data/crowd_db` 31 个省级 JSON 的
> `quality_level` 全部为 `high`，但 **31 个省 `source_type` 全部为 `manual_summary`**
> （无 `official_release`），且 high 判定公式不校验来源，只校验统计丰富度。
> 本文件只做**降级影响评估**，不修改任何数据，供你拍板。

---

## 1. 当前机制

`data/crowd_db/risk_report.py:_compute_quality_level`（约 116-160 行）：

```text
high   : confidence>=0.80 且 score_ranges>=8 且 recs>=40 且 alts>=60 且 bands>=3
usable : confidence>=0.65 且 score_ranges>=6 且 recs>=24 且 alts>=24
low    : confidence>=0.5
skeleton: 其它
```

**没有对 `source_type` / 官方来源 / 复核证据的任何校验。** 而
`data/crowd_db/SCHEMA.md:190-198` 与 `docs/CROWD_DB_NATIONALIZATION_SOURCE_OF_TRUTH.md:62`
却要求 high 具备"省级官方入口已完成年度复核"。二者矛盾，是 C4 的核心。

实测（2026-09-22）：

```text
province_count: 31, high: 31
source_type 分布: {'manual_summary': 31}   # 无 official_release
青海: score_distribution 字段存在但 benchmarks=[]（空壳）
```

---

## 2. 若把 high 门槛收紧为「必须 official_release」

**直接结果：31/31 省从 high 降为 usable**（仍满足 usable 门槛），
`by_quality_level` 从 `{high:31}` 变为 `{usable:31}`。

### 2.1 破坏面（代码/测试）

| 影响对象 | 具体断言/逻辑 | 是否需改 |
|---|---|---|
| `data/crowd_db/tests/test_crowd_db_data_quality.py` | `HIGH_TRUST_PROVINCES` 硬编码 31 省；`test_high_quality_province_whitelist` 断言 high 集合 == 31 省；`test_hunan_confidence_meets_high_threshold` 断言湖南 high；山东/广东 high | **必改**（约 5-8 个用例） |
| `data/crowd_db/tests/test_quality_summary.py` | `by_quality_level` 需含 `high`（dict 恒含键，值为 0，可能仍过）；`hunan.quality_level == "high"` | **必改** |
| `data/crowd_db/tests/test_high_trust_thresholds.py` | 3 个档位阈值用例当前已 skip（数据只有 high）；降级后 usable 档反而可能被激活 | 需复核 |
| `data/crowd_db/tests/test_provenance_query.py` | 若断言 high/provenance 级别 | 需复核 |
| `admin/tests/test_routes_cases.py`、`test_sprint3_api_contract.py` | 若经 API 暴露 quality_level | 需复核 |

### 2.2 破坏面（文档）

至少 6 处明确写「31 省全部 high」需改写：

- `docs/CURRENT_STATE.md`（31 high / 0 usable / 0 skeleton）
- `docs/CROWD_DB_NATIONALIZATION_SOURCE_OF_TRUTH.md`（升级轨迹与结论）
- `data/crowd_db/README.md`（旧口径 27 省/白名单）
- `data/crowd_db/SCHEMA.md`（high 定义与证据要求）
- `docs/plans/2026-06-23-national-high-trust-crowd-db-plan.md`、`2026-06-25-...-enhancement-plan.md`（历史计划）
- 本轮 review 报告

### 2.3 产品/合规影响

- 若 `quality_level` 进入面向用户的推荐/置信度文案，31 省用户会看到置信度下降（从 A 级到 B 级）。
- 但**合规上是收紧**：不再把"LLM 平台汇总、无官方复核"的数据对外标为高置信。

---

## 3. 方案选项

| 方案 | 做法 | 改动量 | 风险 | 合规 |
|---|---|---|---|---|
| **A（最小）** | 保留 high 判定与 31 省标签，但**删除文档中"官方已复核"措辞**，新增字段说明 high = 统计丰富度而非官方核验；补 `source_type`/`evidence_basis` 字段 | 小（文档 + 1 字段） | 低 | 中（标签不变，仅澄清） |
| **B（最严）** | high 门槛增加 `source_type == official_release`，31 省全部降为 usable | 大（代码 + 8+ 测试 + 6 文档） | 中 | 高 |
| **C（推荐）** | 引入**双轴**：`quality_level`（统计丰富度，保持现判定）＋ `verification_level`（official / cross_checked / manual）；high 仅在 `verification_level==official` 时对外称"高置信" | 中（新增字段/判定 + 文档） | 低 | 高（诚实分层） |
| **D（补数据）** | 为 31 省逐省补官方来源证据，使 `source_type=official_release` 成立 | 很大（内容工作，需外部核实） | 高（时效/人力） | 高 |

### 关键权衡

- **B** 最"干净"，但代价是 31 省同时降级 + 大量测试/文档返工，而 2026 高考季已结束，短期业务价值有限。
- **C** 在不动摇现有统计判定、不制造大面积红测的前提下，把"统计丰富"和"官方核验"解耦——既消除 C4 的误导，又保留未来补官方证据后升级的路径。
- **A** 是 C 的降级版（不新增轴，只澄清文案），成本最低但治标。

---

## 4. 建议

**推荐 C**：`_compute_quality_level` 保持现有统计判定不动，另加
`verification_level`（由 `source_type` + 是否存在官方复核证据推导）：
- 对外/文档中，"高置信"仅在 `verification_level == official` 时使用；
- 当前 31 省为 `manual`，则以"统计充分（待官方复核）"表述；
- 单测改为断言**双轴**而非把 31 省写死进 high 白名单，天然消除 C4 且不制造降级噪音。

**若你更看重上线合规从严，选 B**；**若只求消除误导、不动结构，选 A**。

## 5. 需要你拍板的点

1. 选 A / B / C / D？
2. 若选 B：是否接受 31 省全部从 A 级降为 B 级（含用户可见置信度文案）？
3. 若选 C：`verification_level` 是否允许基于现有 `source_type` 自动推导（无需人工逐省补证据）？
4. 是否需要同步改 `SCHEMA.md` 的 high 定义与 `CROWD_DB_NATIONALIZATION_SOURCE_OF_TRUTH.md` 的口径？

> 本评估未改动任何数据/代码；确定方案后再实施。

---

## 6. 决策回写（2026-09-22）

**已采用方案 C**（双轴），并安排 D 计划补数据：

- 实施：
  - `quality_level` 判定不变（31 省仍 high）；`high` 标签由「A级（高置信）」改为「A级（数据充分）」。
  - 新增 `verification_level` / `verification_label` / `quality_display`，由 `source_type` 推导
    （`data/crowd_db/risk_report.py::_compute_verification_level`）。
  - `quality_summary` 增加 `by_verification_level`；trace CLI 输出改为 `quality_display`。
  - 当前实测：`verification_counts: manual=31`；对外表述为「A级（数据充分），待官方复核」。
  - 文档口径更新：`data/crowd_db/SCHEMA.md` §6.4/§6.6、`docs/CROWD_DB_NATIONALIZATION_SOURCE_OF_TRUTH.md`。
- 后续：**D 计划** = `docs/plans/2026-09-22-crowd-db-official-verification-backfill-plan.md`
  逐省补官方证据，把 `verification_level` 由 manual 升为 official/cross_checked。

> 未改动任何省份 JSON 数据；31 省仍为 high + manual。

### 6.1 更新（2026-09-22，D0 落地后）
- D1 试点发现：部分省 `score_distribution.source_type=official_release` 却指向 163/gk100 等聚合站，
  声明不可信。故改为**以结构化 `official_evidence` 为准**；D1 后湖南实测 `cross_checked`，其余 30 省 `manual`。
- 对外表述：**「A级（数据充分），待官方复核」**；补全 `official_evidence` 后才可升级。
- D0 门禁 `scripts/check_crowd_db_official_evidence.py` 已接入 `dev-verify`。
