# crowd_db 官方核验数据补录计划（D 计划）

> 状态：计划（未执行）
> 制定时间：2026-09-22
> 前置：C4 方案 C（双轴：`quality_level` 统计丰富度 + `verification_level` 官方核验）已实施。
> 目标：通过可核验的官方来源，把 `verification_level` 从 `manual` 逐省升级为
> `official`（或多源 `cross_checked`），使"高置信"表述有真实证据支撑。

---

## 1. 现状（2026-09-22）

- 31 省 `quality_level` 全为 `high`（即统计丰富度达标）。
- 31 省 `verification_level` 全为 `cross_checked`：`score_distribution` 为 `official_release`
  （官方分数线/一分一段），但推荐项为 `manual_summary`（LLM 平台/公开推荐汇总）。
- 因此当前对外只能表述为「A级（数据充分），待官方复核」，**不得**称"高置信"。

`verification_level` 推导规则（已实施，见 `data/crowd_db/risk_report.py`）：

```text
source_type == official_release                         -> official      (官方核验)
source_type in {official_cross_checked,cross_checked,...} -> cross_checked (交叉核验)
其它非空 source_type                                     -> manual        (待官方复核)
无 source_type                                           -> unknown
```

---

## 2. 补录定义：什么才算「官方核验」

一个省份达到 `official` 需同时满足：

1. `source_type` 改为 `official_release`；
2. JSON 内新增结构化证据字段（临时命名）：

```json
"official_evidence": {
  "publisher": "湖南省教育考试院",
  "url": "https://.../2026-...",
  "doc_title": "2026年普通高校招生...",
  "fetched_at": "2026-09-22",
  "verified_by": "<负责人>",
  "fields_verified": ["score_distribution", "recommendations"]
}
```

3. 证据 URL 可公开访问且为省级考试院 / 阳光高考等官方入口；
4. 证据覆盖的核心字段（分数段 / 位次 / 投档规则）与数据一致。

> 严禁：把未核验数据标为 `official`；`quality_note` 里"已完成官方复核"这类文字
> 若无结构证据，一律视为未核验。

---

## 3. 分期与交付

| 阶段 | 范围 | 产出 | 验收 |
|---|---|---|---|
| D0 模板与门禁 | 全省 | `official_evidence` schema + `scripts/check_crowd_db_official_evidence.py`（校验字段完整、URL 非空、verified_by 非空） | 脚本对缺失证据的省报 FAIL |
| D1 试点 | 湖南 | 湖南 `source_type=official_release` + 证据 | `quality_summary` 湖南 `verification_level=official` |
| D2 高密度省 | 广东/山东/河北/江苏/浙江/河南/四川/湖北/福建/安徽 | 逐省证据 | `by_verification_level.official >= 10` |
| D3 其余省 | 剩余 20 省 | 逐省证据 | `official >= 27`（直辖市/自治区视官方入口可得性可降为 `cross_checked`） |
| D4 门禁收紧 | 全部 | CI 增加证据门禁；文档口径切换 | 文档"高置信"仅用于 `official` 省 |

---

## 4. 验收与回归

- `python -m data.crowd_db.quality_summary --human` 的 `verification_counts` 随阶段增长。
- 新增/更新测试：`data/crowd_db/tests/test_verification_level.py`
  - 证据完整 → `official`；缺 URL/verified_by → 保持 `manual`；
  - `by_verification_level` 与文档口径一致。
- 文档回写：`docs/CROWD_DB_NATIONALIZATION_SOURCE_OF_TRUTH.md`、`data/crowd_db/SCHEMA.md`、
  `docs/CURRENT_STATE.md`。

---

## 5. 风险与边界

- **时效**：2026 高考季已结束，官方页面可能归档；需尽快抓取并留档快照。
- **人力**：31 省逐省核实成本高，建议按省份优先级分批，未完成的省保持 `manual`。
- **不做假**：任何"补录"都必须有可核验 URL；无法核验的省宁可长期停留 `manual`。
- **口径**：`quality_level`（统计）与 `verification_level`（核验）永远正交，不得互相代替。

---

## 6. 待确认

1. D 计划启动时间与负责人？
2. 是否接受直辖市/自治区在官方入口不足时使用 `cross_checked`（多官方源交叉）？
3. `official_evidence` 字段命名与存放位置（省份 JSON 顶层还是 metadata 子对象）？

---

## 7. 执行回写（2026-09-22）

### D0 已完成
- 落地 `official_evidence` schema（顶层字段，见 `data/crowd_db/SCHEMA.md` §6.6）。
- 新增一致性门禁 `scripts/check_crowd_db_official_evidence.py`：声明 `official_release`
  却无完整证据的省份 FAIL；并提供 `verification_counts` 分布。已接入 `dev-verify`。
- `verification_level` 改为**证据感知**（`_compute_verification_level`）：
  综合 `source_type` + `official_evidence` + `score_distribution.source_type` + `trusted_sources`。
- 基线实测：`verification_counts = {'cross_checked': 31}`，一致性问题 0。
- 新增测试 `tests/test_crowd_db_official_evidence.py`（4 例）。

### D1（湖南试点）待办与前提
- 现状：湖南 `score_distribution=official_release` + 推荐项 `manual_summary` → `cross_checked`。
- 要升到 `official` 需满足：顶层 `source_type=official_release` **且** 推荐项也来自可核验官方来源，
  再补完整 `official_evidence`。**仅补 score_distribution 的 URL 不足以 official。**
- 可选近期动作：为 31 省逐省补 `official_evidence`（至少覆盖 `score_distribution`），
  使证据结构化、可审计——但 `verification_level` 仍需推荐项官方化后才会变 `official`。

### D1 试点发现（2026-09-22）
- 湖南 `score_distribution.source_type=official_release`，但 `source_url=https://m.163.com/...`（聚合站，非官方）。
- 31 省普查：多数 `score_distribution.source_url` 为省考试院官方域名，但至少 7 省使用非官方聚合站
  （`gk100.com` ×4、`163.com` ×3、`eol.cn`、`sina.com.cn` 等）。
- 结论：**`source_type` 声明不可作为核验依据**。`verification_level` 已改为以结构化
  `official_evidence` 为准；D2 后 31 省均补证据 → 全 `cross_checked`。
- D1 首批需处理：把非官方 `score_distribution.source_url` 换为省考试院官方链接，并补
  `official_evidence`。

### D1 湖南试点结果（2026-09-22，已完成）
- 官方来源核实：`https://www.hunan.gov.cn/hnszf/hnyw/zwdt/202606/t20260626_34013590.html`
  （湖南省人民政府门户网站，2026-06-26）载明：历史本科 446、物理本科 400、专科 200；
  600+ 历史 2139、物理 18876 —— 与 `hunan.json` 的 `bachelor_score_line` /
  `score_line_at_600` 完全一致。
- 变更：修正湖南 `score_distribution.source_url`（m.163.com → 官方 gov 页）；
  新增顶层 `official_evidence`（`verified_by: agent:opencode`，
  `fields_verified: [bachelor_score_line, score_line_at_600]`）。
- 结果：湖南 `verification_level=cross_checked`（推荐项仍人工，故非 official）；
  `verification_counts = {manual: 30, cross_checked: 1}`。
- 下一步 D2：按同法补高密度省（每省需真实抓取官方页并核对数值）。

### D2 完成（2026-09-22，31/31）
- 逐省联网核验并落 `official_evidence`（`verified_by: agent:opencode`，`fetched_at: 2026-09-22`），
  每省一个提交，共 25 个 D2 提交（+ D1 湖南 1 个）。
- 订正了多处错误数值（本科线/600+ 与官方不符的省：粤/鲁/冀/鄂/皖/赣/黔/滇/甘/新/陕/吉/琼），
  并把非官方 `source_url`（163/gk100/eol/sina/sohu 等）替换为省考试院/省政府官方链接。
- 3+3 省（京/沪/津/浙/鲁/琼）**未重构 subject 键**，仅在 `official_evidence.note` 标注口径。
- 部分 600+ 来自官方图片/PDF 转录，已在 note 注明（河北标 ≈）。
- 状态：`verification_counts = {cross_checked: 31}`；门禁通过。
- 遗留（D3+）：推荐项仍 `manual_summary`，故未达 `official`；3+3/文理省的 subject 键模型需另立计划重构。

### D3 推荐项官方化可行性（2026-09-22，已评估）
- 结论：**不可行**。推荐项 `score_ranges/recommendations` 来源为 LLM 平台公开推荐汇总，
  官方考试院不发布"推荐院校/扎堆热度"，无官方来源可锚定。
- 已落地守卫（不是把推荐项标官方）：
  - `official` 判定要求 `official_evidence.fields_verified` 覆盖推荐项
    （`evidence_covers_recommendations`）。
  - 门禁新增：声明 `official_release` 但未覆盖推荐项 → FAIL。
- 结果：31 省维持 `cross_checked`（分数线官方；推荐为公开讨论估计）。
- 报告：`reports/CROWD_DB_D3_RECOMMENDATION_OFFICIALIZATION_FEASIBILITY_2026-09-22.md`。
- 后续可选：P3 产品侧"非官方估计"免责（可立即做）；P1 接入官方投档/录取数据反推竞争度（需立项）。

### D3-P1-0 数据源调研结果（2026-09-22）
- 详见 `reports/CROWD_DB_D3_P1_0_DATA_SOURCE_SURVEY_2026-09-22.md`。
- 31 省中约 **15 省可自动化**获取院校级投档线（京/沪/浙/鲁/琼/粤/苏/湘/鄂/冀/晋/黑/渝/黔/桂）。
- **位次**仅 浙/鲁/粤/黔/皖 官方直接给出；其余需用一分一段表换算。
- **受限省**：津/赣/川/滇/甘/陕/藏（登录或仅本人或不公开）、吉（未见）、皖/闽/新（图片 OCR）。
- 建议 P1 第一批：贵州、浙江、山东、广东、黑龙江、广西（结构化 + 含位次优先）。

### D3-P1-1 代码骨架（2026-09-22，已完成）
- `data/enrollment/`：`EnrollmentRecord`（校验+dict 往返）、`EnrollmentLoader`（按省 JSON）、
  `competition`（rank_percentile / score_lift / competition_index / aggregate_by_school）、README、13 个测试。
- 当前**无真实数据**（`list_provinces()` 返回空）；待第一批省份官方投档线接入后填充。
- 下一步：按 P1-0 报告第一批（贵州/浙江/山东/广东/黑龙江/广西）落样例数据 →
  校验字段稳定性 → 接 `score_distribution` 位次 → 竞争度替换 `frequency`。

### D3-P1-2 贵州试点（2026-09-28，已完成）
- 官方来源：贵州省招生考试院「2026 普通类本科批投档情况」两份 PDF（物理 337 页 / 历史 99 页）。
- 落库 `data/enrollment/guizhou.json`：**22,815 条**（物理 17,050 / 历史 5,765），
  含 院校/专业/招考类型/投档数/投档最低分/**投档最低位次** + provenance。
- 质量校验：无低分高位次/高分低位次异常，无重复键；聚合 top 院校（清华/北大/人大…）合理。
- 端到端：`EnrollmentLoader` 加载 → `aggregate_by_school` 竞争度排序验证通过。
- 下一步 P1-2 其余省：浙江/山东/广东/黑龙江/广西（按 P1-0 第一批）。

### D3-P1-2 第一批 6 省完成（2026-09-28）
- 贵州（22,815，含位次）、浙江（18,543，含位次）、山东（23,852，仅位次）、
  广东（6,043，含分数+排位）、黑龙江（4,702，投档分）、广西（5,858，仅分数）。
- 合计 **~81,800 条** 官方投档记录；`data/enrollment/` 端到端可用。
- 待办：黑龙江/广西/贵州等补 `score_distribution` 位次换算；浙江/山东/广东可直接竞争度；
  第二批（北京/上海/海南/江苏/湖南/湖北/河北/山西/重庆）与图片 OCR 省（安徽/福建/新疆）。

### D3-P1-2 第二批进展（2026-09-28）
- 已完成：**江苏**（5,094）、**北京**（1,531）、**湖南**（6,253）、**河北**（27,283）。
- 合计已接入 **10 省 / ~122,000 条**（贵州/浙江/山东/广东/黑龙江/广西/江苏/北京/湖南/河北）。
- 修正：无位次省 `aggregate_by_school` 改为按投档分降序排序。
- 待做：上海/海南/湖南/湖北/河北/山西/重庆（第二批余 7）；
  湖南主批次（非"第二次征集"）文章待定位；随后图片 OCR 省（皖/闽/新）、
  无位次省位次换算、竞争度接入 crowd_db 推荐。

### D3-P1-2 第二批完成（2026-09-29，14 省 / 150,400 条）
- 新增 4 省：**山西**（6,239，PDF 两份：物理/历史）、**海南**（2,958，xls 标准分 900 制）、
  **湖北**（5,327，PDF 两份：物理/历史）、**重庆**（13,902，PDF 两份：物理/历史）。
- 累计 **14 省 / 150,400 条**（京/渝/粤/桂/黔/琼/冀/黑/鄂/湘/苏/鲁/晋/浙）。
- 各省解析要点：
  - 山西：`pdftotext -layout` 抽文本，5 列（代号/名称/科类/专业组/最低分），最低分小数点后为同分排序（仅取整数分）；63 行"未投档"（最低分空）已跳过。
  - 海南：xls（xlrd），列 院校专业组代码/名称/投档最低分/科目要求；subject 置 `综合`（3+3 无首选科），900 分制标准分；科目要求存 `subject_req`。
  - 湖北：PDF 抽文本，组代号含字母（如 `F05703`），列 组代号/组名/再选要求/投档最低分 + 同分排序；`第NN组` 从 school 名剥离；exam_type 标注国家/高校/地方专项。
  - 重庆：PDF 抽文本，专业+学校模式，列 院校代号/院校名/专业代号/专业名/投档最低分 + 同分排序；专业代号含字母（如 `51A`）；预科/民族班/中外合作标注 exam_type。
- 各省均过质量校验：无重复键、分数区间合理（预科/民族降分线已单独标注）。
- **上海**（1,590 条，综合，580+ 隐藏）：35 张官方图片 OCR + 列 x 坐标聚类解析。
- 累计 **15 省 / 151,990 条**，P1-0 可自动化省全部完成。
- **安徽**（5,407 条，含位次）：PDF 扫描图片 OCR（zizzs.com 托管 PDF），列 x 坐标聚类。
- **福建**（3,279 条）：官方 zip→PDF（165 页扫描图片）OCR，列 x 坐标聚类。
- 累计 **17 省 / 166,083 条**（京/渝/粤/桂/黔/琼/冀/黑/鄂/湘/苏/鲁/晋/沪/皖/闽/浙）。
- 剩余：新疆（xjzk.gov.cn 投档 PDF 待定位）+ 受限省（津/赣/川/滇/甘/陕/藏/吉）+ 无省位次换算扩面 + 竞争度正式接入 crowd_db 推荐。

### D3-P1-3/4 位次换算 + 竞争度桥接（2026-09-28，已完成代码）
- 位次换算：`data/enrollment/rank.py::score_to_rank`（一分一段线性插值），仅写 `estimated_rank`（不与官方 `min_rank` 混用）。
  回填结果：黑龙江 1867、江苏 1810、广西 1107 条；北京/浙江/山东/广东/贵州 0（benchmarks 不足或已有位次）。
- 竞争度桥接：`data/enrollment/bridge.py`
  - `build_school_lookup(records, total_candidates=...)` / `lookup_for_province(province)`
  - `enrich_recommendations(province, recommendations, ...)` 为推荐项附加 `official_competition`
    （`min_rank`→`estimated_rank`→`min_score` 优先级；`source` 标注来源）。
- 边界：**不改变 crowd_db `verification_level`**（推荐项仍 `manual`）；官方竞争度用于替代/佐证 `frequency`。
- 测试：43 passed。
