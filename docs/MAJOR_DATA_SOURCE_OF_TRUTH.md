# MAJOR_DATA_SOURCE_OF_TRUTH

最后更新: 2026-11-29
真相源: 本文件是"专业目录"维度的入口索引。
审计上下文: `docs/PROJECT_PLANNING_REALIGNMENT_2026-06-16.md` §2.3-2.4
设计上下文: `docs/DESIGN_RULES_TRUSTED_CLI_2026-06-16.md` §4
执行上下文: `docs/ACTIVE_EXECUTION_BOARD_2026-06-17.md` §1.2-§1.4

---

## 1. 范围

本文件收敛以下三类信息:

- 教育部本科专业目录(国家级)
- 高校招生专业目录(校级)
- 专业衍生数据(排名/分数/就业，均带 provenance 证据分级)

---

## 2. 当前真相源路径

| 类别            | 路径                                                    | 格式     | 写入方式                  |
| --------------- | ------------------------------------------------------- | -------- | ------------------------- |
| 国家级专业目录  | `data/majors_catalog/national/<year>.json`              | JSON     | `scripts/update_national_catalog.py --apply`（官方 PDF） |
| 国家级当前      | `data/majors_catalog/national/latest.json`              | JSON     | 当前指向 2026 版（883 专业），与 `2026.json` 同内容 |
| 校级招生专业    | `data/majors_catalog/schools/<year>/<school_code>.json` | JSON     | 人工为主,来源高校招生章程 |
| 元数据          | `data/majors_catalog/METADATA.md`                       | Markdown | 人工维护                  |
| 已撤销/新设清单 | `data/majors_catalog/changes/2024-2026.md`              | Markdown | 人工维护                  |
| 专业排名(软科)  | `data/majors_catalog/rankings/<year>/<major_code>.json` | JSON     | `scripts/fetch_bcsr_rankings.py --year <year> --apply` |
| 专业排名(补齐)  | 同上（公安学/公安技术 5 专业）                          | JSON     | `scripts/fill_unmapped_rankings.py --apply` |
| 专业代码变更映射 | `data/majors_catalog/mappings/legacy_major_codes.json`  | JSON     | 人工维护（依官方目录变更） |
| 专业分数        | `data/majors_catalog/scores/<year>/<md5(name)[:8]>.json` | JSON    | 官方投档反推，`official_derived` |
| 专业就业        | `employment/` + `employment_official/`                  | JSON     | 估算/官方双证据严格分离    |

### 2.0 国家级目录版本现状（2026-11-28）

- `national/2024.json`：2024 版 692 专业历史快照，**作为 rankings/scores 覆盖测试基准，勿改**。
- `national/2026.json` + `national/latest.json`：教育部 2026 版官方目录，**883 专业 / 13 门类 / 93 专业类**，当前 loader 真相源。
- 官方来源（教育部 PDF）：2024 `s4930/.../W020240319305498791768.pdf`、2025 `s4930/.../W020250422312780837078.pdf`、2026 `s3882/.../W020260427440749576927.pdf`。
- 年度增量与交叉学科迁入清单见 `data/majors_catalog/changes/2024-2026.md`。
- 2026 新增 38 专业暂无衍生数据（scores/rankings/employment），留空不编造。

### 2.1 当前已落地范围（2026-06-18，历史）

执行 Phase 2 Batch 1/2/3 后，`P2-3` 已形成当前最小可信闭环：

- 已落地 `data/majors_catalog/` 包与 national loader/CLI（Batch 1）
- 已落地 `national/2024.json` + `national/latest.json`（13 个 curated subset, `coverage_mode=mvp_subset`）（Batch 1）
- 已新增 `schools/2026/10001.json` 校级招生目录样本，并显式带 `version` / `national_major_code` / `mapping_status`（Batch 2 + P2-3）
- 已新增 `changes/2024-2026.md`，作为版本化更新策略与风险标签解释入口（P2-3）
- loader / CLI 已显式暴露 `risk_tags`、`version_strategy`、`mapped_offering_count`、`unmapped_offering_count`（P2-3）
- 已落地 `major_validation` 接入 `audit_engine`（Batch 3）
- 已新增 CLI 子命令：
  - `gaokao-cli majors {status,lookup,verify,changes}`（Batch 1）
  - `gaokao-cli majors {school-status,school-verify --year}`（Batch 2）
  - `gaokao-cli audit run --province --plan --truth-root --catalog-root --json` 命中 `MAJORS.not_found` / `MAJORS.non_active`（Batch 3）
- `school-verify` 当前会把“仅隐式 code 命中、未显式声明 `national_major_code`”视为映射缺口，而不是默许通过（P2-3）

### 2.2 尚未落地

- 更多学校 `schools/<year>/` 批量目录（仅 1 所样本）
- 国家层第二批扩面（>13 个专业）
- 国家层 2026 版（当前是 2024 版快照）

---

## 2.3 专业排名真相源（2026-11-27 补齐）

- **主源：软科中国最好学科排名（BCSR）**，每年 10 月发布；
  `scripts/fetch_bcsr_rankings.py --year <year> --apply` 按
  `mappings/undergrad_to_bcsr.json`（92 本科专业类 → 94 软科学科）生成
  `rankings/<year>/<major_code>.json`，`evidence_level=official_release`。
  2024/2025/2026 各 687 份，零抓取失败。
- **补齐源：艾瑞深校友会网中国大学专业排名**，用于软科无对应学科的
  公安学类/公安技术类 5 个专业（030601K/030602K/030603K/083101K/083102K）；
  `scripts/fill_unmapped_rankings.py --apply` 逐年生成。`track` 区分研究型/应用型，
  发布方不公布分数，故 `score=null`（禁止编造）。
- **存档源：教育部第五轮学科评估网络整理版**（`rankings/<year>/*_moe.json`，82 份，2024），
  `evidence_level=seed_estimated` + 强免责声明，**不作为录取依据**。
- **【2026-12-11 新增】第五轮学科评估·官宣汇总（学科×高校维度，可溯源）**：
  `data/majors_catalog/discipline_eval_5th/`（`discipline_index.json` 按学科 /
  `by_school.json` 按学校 / `raw_records.json` 全 685 条）。数据源
  [zjsxply/China-Discipline-Evaluation](https://github.com/zjsxply/China-Discipline-Evaluation)
  收录的各校官方渠道自宣（195 校 / 139 学科，每条带等级原话+推测等级+出处 URL+存档）。
  `evidence_level=seed_estimated`，导入脚本 `scripts/import_discipline_eval_5th.py`。
  **与 `*_moe.json` 的区别**：`*_moe` 是"本科专业维度"(按 major_code, 与软科同 code 并列)，
  本目录是"一级学科×高校×等级"维度(带逐条出处)，两者口径不同、独立存放。
  因教育部官方不公开第五轮结果，全部为自宣盘点，仅供参考，不作为录取依据。
  **API 已接入**（2026-12-11）：`GET /api/data-query/disciplines`（学科列表）、
  `GET /api/data-query/disciplines/{discipline}/evaluation`（单学科各校等级，响应含
  DisciplineEvalItem：school/grade_raw/grade_inferred/时间/来源/URL/存档）。
  端点见 `admin/routes/sprint3_api.py`，契约测试 `test_sprint3_api_contract.py` 已纳入。
- 覆盖度（2026-12-14 实测，**不再表述为 692/692 全覆盖**）：
  `rankings/2026/` 783 份 / 883 专业 = 687 软科原始抓取 + 91 同学科口径补齐 + 5 校友会。
  仍缺 100 个且全部有据：67 个 2025/2026 新增（软科未发榜）、22 公安学类、11 公安技术类、
  12 交叉学科类（后三类无对应软科学科）。2024/2025 仍为 692 份口径（当年目录基准）。
  补齐脚本 `scripts/backfill_rankings_by_discipline.py`，补齐文件带 `backfilled_from`
  + `mapping_confidence`；2025/2026 新增专业被硬性拒绝补齐（门禁
  `test_new_majors_never_have_rankings` 保护）。
  API `GET /api/data-query/majors/{code}/rankings?year=<year>` 已透出
  `source / ranking_system / discipline_code / prev_rank / track / star`。
- **口径提示（勿误读）**：软科 BCSR 按研究生一级学科排名，80 个学科有榜；
  同一学科下多个本科专业共享同一份榜单（如 0202 应用经济学 → 13 个专业）。
  783 份 ≠ 783 个独立专业排名，真实独立榜单数 = 学科数 80 + 校友会 5。
- **金平果旁路（423 份，本科专业口径）**：`rankings_nseac/2026/` 独立存放，与 BCSR
  不混排，API 经 `alternate_rankings` 字段返回。2026-12-14 全量勘探核实：
  该年为 416 个唯一专业名（库内 423，差 7 为勘探期 56 个请求失败的误报），
  **无采集遗漏**。旧脚本 `--pages` 默认 30 页曾被疑为限制，实际 30 页已覆盖 2026
  全部榜单（索引 120+ 页是 2018-2026 九年累计），但已改为自动探测末页以防未来漏采。
- **双源合并覆盖 = 788 / 883**，双缺 95 个的构成（2026-12-14 实测）：
  · 67 个 2025/2026 新增 —— 软科与金平果 2026 年均未发榜
  · 25 个公安学类/公安技术类小众专业 —— 软科无对应一级学科，且金平果对这批专业
    **最新只到 2024 年**（禁毒学/公安情报学/公安管理学/涉外警务/公安视听技术等
    经逐条核实，索引里只有 2018-2024 条目，2025/2026 停更），不能当 2026 数据用
  · 3 个交叉学科类（未来机器人 / 交叉工程 / 医工学）—— 两源均无榜
  · **C 方案可行性结论（2026-12-14 复核已更新）**：cuaa.net 当日曾不可达
    （DNS 120.76.245.204，80/443 无响应），但**随后恢复**，已借此完成对现有 5 个
    公安专业数据的完整溯源核对，详见下条「校友会数据复核状态」。
    对 25 个停更小众专业，校友会是否覆盖仍待验证（金平果对这批只到 2024）。

- **校友会 5 专业数据复核状态（2026-12-14 首次溯源）**：
  工具 `scripts/verify_alumni_rankings.py`（`--offline` / `--online`）+ 门禁
  `tests/test_alumni_rankings.py`（14 项）。
  - 离线一致性：15 份 × 0 问题
  - 在线逐条溯源：**12/15 份表格逐行完全吻合，共 345 行**
    （档次/名次/学校/星级四项全中）
  - **3 份证据链仅部分可核**：`2024/083101K`、`2024/083102K`（共用 id=13254）、
    `2026/083102K`（id=23962）的 URL 指向「XX类专业排名」概览页，
    该页无榜单表格、只列各专业榜首 → 只能核对榜首，完整名单需替换为专业专属页 URL。
    **这是已知证据链缺口，不得据此宣称这 3 份已完整核验。**
  - 待人工确认：030603K 边防管理研究型榜首 2026 由中国人民警察大学变为甘肃政法大学，
    已核对发布页确认数据无误，但属排名变动。
- 年份真实性由 `data/majors_catalog/tests/test_rankings_coverage.py` 门禁保护：
  缺专业、复制旧年数据、伪造分数、丢 track 均会失败。
- **旁路源：金平果（中评榜）中国大学分专业竞争力排行榜**（2026-11-29 新增），
  中国科教评价网公开发布，`scripts/fetch_nseac_rankings.py` 抓取 423 个 2026 榜单写入
  `rankings_nseac/2026/`。**本科专业口径**（直接按专业名），与 BCSR「专业类→一级学科」
  映射口径不同，**独立存放、不混排**；只发布等级（5★+/5★/5★-/4★/3★）不发布分数，
  故 `score=null`；名次并列跳号按发布页原样保留。API 通过
  `alternate_rankings/alternate_source` 透出。
- **未采用：软科中国大学专业排名（BCMR）**。页面 Payload 仅含报告元数据，
  排名本体走需授权的 `/api/v2010/*`（实测 401），无法无授权批量抓取，未写入任何数据。

## 2.4 专业就业真相源（2026-11-29 扩展）

- **官方源：学职平台**（教育部学生服务与素质发展中心/学信网），
  `scripts/fetch_xz_speciality.py` 抓取就业满意度（按样本量加权）、从业/期望方向、
  创业行业、升学专业，落 `employment_official/<year>/`，`official_release`。
  2026-11-30 由 194 份扩展到 **770 份**（覆盖 2026 目录 767/883；2026-11-29 首轮 769 份，
  本轮重试学职平台有目录条目的 28 个缺口，仅 `080807T` 工业智能新增实质数据）；
  `scripts/normalize_employment_official.py` 统一补 `verified_by` 并清理空文件。
  学职平台目录快照版本化为 `data/majors_catalog/cache/xz_catalog_2026-10-15.json`（1,778 条），
  避免原始 `data/cache/` 被 .gitignore 忽略后无法复现。
  2026-12-01 新增 `scripts/enrich_employment_ratings.py`：从详情页 `basicVo` 补充
  `official.rating`（就业/综合/教学质量/办学条件四类学生评价分与样本量），770 份带字段、
  515 份有有效样本；`salary_index_scope` 仅标记薪酬指数口径，**不含薪酬数值**。
- **估算源：麦可思中国大学生就业报告**（`employment/2024/`，194 份 `seed_estimated`），
  无原始文件与 source_url，**仅覆盖精选专业**，带统一估算警示，不得作为精确值展示。
- **诚实边界**：官方不公布专业级直接就业率与薪资绝对值，官方区不含这两项；
  薪酬指数/升学指数/就业省份在平台仅 PNG 无结构化数值，未采集；
  208 份满意度样本量 <30，前端详情面板已加醒目的低置信度提示，且样本量必须随评分一起返回。

---

## 3. 两层数据模型

### 3.1 国家级(NationalMajor)

```python
NationalMajor:
  code: str                     # 教育部专业代码, e.g. "120201K"
  name: str                     # 官方名称, e.g. "工商管理"
  discipline: str               # 学科门类
  category: str                 # 专业类
  degree: str                   # 授予学位
  is_directional: bool          # 国家控制布点专业
  status: "active" | "renamed" | "merged" | "deprecated"
  year_added: int
  year_removed: int | None
  notes: str | None
  source_url: str
  last_verified_at: str          # ISO 日期
  risk_tags: list[str]          # e.g. non_active / removed_in_last_2y
```

### 3.2 校级(SchoolMajorOffering)

```python
SchoolMajorOffering:
  school_code: str
  school_name: str
  major_code: str
  major_name: str
  national_major_code: str | None
  admission_year: int
  province: str
  duration_years: int
  tuition_cny: int | None
  study_mode: str
  is_new: bool
  is_discontinued: bool
  mapping_status: "exact" | "mapped_alias" | "implicit_code_match" | "unmapped"
  risk_tags: list[str]          # e.g. missing_explicit_mapping / school_new_in_last_2y
  source: str
  last_verified_at: str         # ISO 日期
```

> **当前落地情况**：校级目录仍只有 `schools/2026/10001.json` 1 所样本，但该样本已满足版本化与映射显式化契约。

### 3.3 版本化更新与映射策略

- 国家目录必须同时维护 `national/<year>.json` 与 `national/latest.json`
- 校级目录必须使用 `schools/<year>/<school_code>.json`，且每个文件显式带 `version`
- 跨年变更统一登记到 `changes/2024-2026.md`
- 校级专业必须显式声明 `national_major_code`；仅靠 `major_code` 隐式命中不算“可信映射”
- `majors verify` / `majors school-verify` 必须输出 `version_strategy`，不能把版本策略只留在文档中

---

## 4. 接入策略

### 4.1 国家级

- **首选源**: 教育部 2024 年《普通高等学校本科专业目录》
- **兜底源**: 阳光高考/学位中心
- **抓取方式**: 不自动爬取,使用人工收录 + 摘录
- **校验**: `python3 scripts/gaokao-cli majors verify --json`

### 4.2 校级

- **首选源**: 各高校 2025/2026 招生章程
- **覆盖范围**: 首批 5-10 所重点高校
- **接入节奏**: 每所高校每年一次,5 月前完成
- **校验**: `python3 scripts/gaokao-cli majors school-verify --year <year> --json`
- **映射要求**: 每条 `offering` 必须显式带 `national_major_code` 与可解释的 `mapping_status`

---

## 5. 审计引擎集成

`AuditEngine.audit_plan` 新增 `major_validation` 一步：

- 命中 `MAJORS.not_found`（专业未在国家级目录中找到）
- 命中 `MAJORS.non_active`（专业已撤销/合并/改名）

详细见 `tests/test_audit_engine_major_validation_phase2.py`。

---

## 6. 下一阶段（当前最小可信闭环后的扩面清单）

> 已在 Batch 1/2/3 中**完成**的事项不再列入"必须收口"清单。

- 国家层扩面（>13 个专业）— **Batch 4 候选**
- 校级扩面（>1 所学校）— **Batch 4 候选**
- 国家层 2026 版快照（当前为 2024 版）— **Batch 4 候选**

---

## 7. 风险

- 国家级目录与校级目录语义混淆
- 教育部新设专业不进入旧目录(2024 之后新设)
- 跨年招生章程口径不一致
- 当前 13 个 curated subset 不应被误读为完整教育部目录
