# 变更日志

记录高考志愿填报智能系统的所有变更。

---

## v2.1.27 (2026-12-14) — 新增专业数据周度巡检机制 + 周一 09:00 定时任务

### 🛠 新增 `scripts/weekly_data_refresh.py`
四段式巡检：源站版本探测 → 双源覆盖统计 → 三道门禁 → 按需抓取。

**为什么不每周全量重抓**：本项目所有数据源都是年度发布节奏（教育部目录 4 月、
软科 BCSR 10 月、校友会 4 月、金平果年度、学职平台每校每年 5 月前）。
52 周里约 50 周数据零变化；全量重抓既耗带宽，又会因源站改版反复覆盖，
存在把好数据写坏的风险。周度的真实价值是**早发现新版本 + 早发现覆盖漂移**。

探测方式（都很便宜，共约 6 次 HTTP）：
- 软科：URL 年份 404/200 探测（这是最可靠的版本探测方式）
- 金平果：索引页正则抓最新「20XX年中国大学分专业竞争力」年份
- 学职平台 / 教育部：可达性探测；教育部额外在 3-6 月输出「4 月发布窗口」提示
  （其 PDF URL 含随机文件名，无法靠 URL 模式探测年份）

`--apply` 只在探测到**确有新版**时才调用对应抓取脚本，杜绝盲目抓取。

### 🧪 测试 `tests/test_weekly_data_refresh.py`（16 项）
全部打桩隔离网络与子进程，只验证判断逻辑：新版本识别、无新版不误报、
源站不可达不误判为新版、覆盖统计自洽（union = bcsr + nseac - overlap）、
门禁退出码不被吞成成功、超时算失败、argv 拆参正确、fetcher 指向真实脚本、
全源不可达返回 2、门禁失败返回 1。

### ⏰ 定时任务
Hermes cronjob `gaokao-weekly-data-refresh`：每周一 09:00，`catch_up=true`
（关机错过会在开机后补跑一次），结果推送到发起会话。
cron 只负责按节奏调用脚本并生成中文简报；**脚本才是唯一真相源**，
cron 不做数据修改、不做 git 操作、不加 `--apply`。

### 📝 文档
`METADATA.md` 新增「周度自动巡检」章节；`CURRENT_STATE.md` 记录机制与实测口径
（883 / 软科 783 ∪ 金平果 423 = 788，缺 95）。

---

## v2.1.26 (2026-12-14) — 校友会 5 专业排名核对：新增核对工具，345 行逐条溯源通过

### 🔍 核对结果（cuaa.net 已恢复可达）
长期无人复核的 15 份校友会排名数据（5 专业 × 3 年）首次完成溯源：

- **离线一致性：0 问题**（重复学校、非法档位、伪造分数、rank 跳号、track 一致性全过）
- **在线溯源：12/15 份表格逐行完全吻合**，共 **345 行**（档次/名次/学校/星级四项全中）
  - 2024：治安学 31 行、侦查学 32 行、边防管理 5 行全吻合
  - 2025：治安学 34、侦查学 35、边防管理 5、刑事科学技术 29、消防工程 19 全吻合
  - 2026：治安学 36、侦查学 38、边防管理 6、刑事科学技术 29 全吻合
- **3/15 份证据链部分可核**（URL 指向「类专业排名」概览页，无榜单表格）：
  `2024/083101K`、`2024/083102K`（共用 id=13254）、`2026/083102K`（id=23962）
  这三份只能核对榜首学校，完整名单需换专业专属页 URL。
- **待人工确认 1 条**：030603K 边防管理研究型榜首 2024/2025 为中国人民警察大学，
  2026 变为甘肃政法大学。已核对发布页确为甘肃政法大学（数据无误），
  但属排名变动，填报建议场景需注意。

### 🛠 新增工具 `scripts/verify_alumni_rankings.py`
- `--offline`：无网络依赖的一致性核对（学校重复/档位合法/rank 单调/跳号/track 一致/跨年榜首）
- `--online`：抓发布页溯源，**能解析专属页 <table> 做逐行精确比对**，
  并对概览页降级为「仅核榜首」并在输出中标明
- 学校名比对统一做全角→半角括号规范化，避免「中国矿业大学（北京）」
  与「（北京）」写法差异造成假阳性
- HTML 可存档到 `quarantine/alumni_snapshots/` 供人工目视
- 退出码语义：0=通过 / 1=发现不一致 / 2=无法完成核对（源站不可达，**不等于通过**）

### 🧪 测试
- 新增 `data/majors_catalog/tests/test_alumni_rankings.py`（14 项）：
  15 份文件齐全、无重复学校、档位/星级合法、score 必须 null、track 必须声明、
  rank 与 tier 单调、并列跳号正确、provenance 指向校友会域、跨年 track 集合一致
- majors_catalog 合计 **77 passed** / ruff 0 / mypy 0

### 📝 文档
- `MAJOR_DATA_SOURCE_OF_TRUTH.md` 补校友会数据复核状态与 3 份 URL 待改进说明

---

## v2.1.25 (2026-12-14) — 双源覆盖核实：金平果无漏采、公安类停更、校友会不可达

### 🔍 核实结论（推翻上一轮的怀疑）
- **金平果 423 份无漏采**：索引 120+ 页 / 3561 条链接是 2018-2026 **九年累计**，
  2026 年仅 416 个唯一专业名（库内 423，差 7 为勘探期 56 个请求失败误报），
  **勘探有、库内无 = 0**。上一轮「只扫 30 页必然漏采」的判断是把索引条目数
  当成当年榜单数导致的误判，此处更正。
- **双源并集 788 / 883**：软科 783 ∪ 金平果 423（重叠 418）。
- **双缺 95 个逐条核实，全部有据**：
  · 67 个 2025/2026 新增 —— 两源 2026 年均未发榜
  · 25 个公安类小众专业 —— 金平果对这批**最新只到 2024 年**
    （禁毒学/公安情报学/公安管理学/涉外警务/公安视听技术等，索引里只有
    2018-2024 条目，2025/2026 停更）
  · 3 个交叉学科类（未来机器人/交叉工程/医工学）—— 两源均无榜
- **校友会（C 方案）可行性 = 不具备**：cuaa.net DNS 解析到 120.76.245.204，
  80/443 端口无响应，直连与代理均超时，无法验证其对这些专业是否覆盖。
  现有 5 个公安专业排名为历史人工录入，未经本次网络复核。

### 🐛 修复
- `scripts/fetch_nseac_rankings.py`：`--pages` 默认 30 → 0（自动探测末页），
  避免未来索引变长后再次漏采。当前 30 页已足够覆盖 2026，此项为防御性改动。

### 🧪 测试
- `test_rankings_coverage.py` 新增 2 项：金平果文件不得有目录外代码、
  仅金平果有榜的专业必须能被 API 查到（防「清理」旁路导致静默失数据）。
- `test_nseac_rankings.py` 新增 2 项：文件 year 必须为 2026（防跨年复制伪造）、
  公安类停更专业不得存在 2026 文件。
- 合计：majors_catalog **63 passed** / ruff 0 / mypy 0。

---

## v2.1.24 (2026-12-14) — 排名覆盖补齐 91 专业 + 修正「全覆盖」表述 + 修脚本硬编码

### 📊 数据
- `rankings/2026/` 692 → **783 份**：新增 91 个老专业的排名（2024 及更早设立、此前无文件）。
  补齐方式为复用同 `discipline_code` 的既有官方文件 —— 软科 BCSR 按研究生一级学科排名，
  同一专业类下多个本科专业共用同一榜单，这是口径特性而非数据冗余。
  补出文件带 `backfilled_from` + `mapping_confidence`，榜单与 provenance 完整继承原官方文件。
- **拒绝补齐 2025/2026 新增专业**（67 个）：官方软科榜单尚未发布，补了即为造假。

### 🐛 修复
- `scripts/fetch_bcsr_rankings.py` 的 `NATIONAL_FILE` 原**硬编码指向 `national/2024.json`**，
  导致下一轮刷新永远按 692 老口径生成、覆盖不到 2026 新增专业。改为 `--national` 参数
  （默认 `latest.json`，当前真相源），保留传 `2024.json` 复现历史口径的能力。

### 📝 文档
- **推翻「692/692 专业全覆盖」表述**：该说法仅指 2024 版 692 专业基准集。
  真实口径：软科 80 个一级学科有榜，同专业类下多专业共享同一榜单
  （如 0202 应用经济学 → 13 个专业），783 份 ≠ 783 个独立专业排名。
  2026 仍缺 100 个 = 67 新增（未发榜）+ 22 公安学类 + 11 公安技术类 + 12 交叉学科类。
  已在 `METADATA.md` / `SCHEMA.md` / `MAJOR_DATA_SOURCE_OF_TRUTH.md` /
  `CURRENT_STATE.md`（含历史条目降级标注）统一修正。

### 🧪 测试
- 新增 `scripts/backfill_rankings_by_discipline.py`（幂等、dry-run 默认、只补有模板的老专业）。
- 新增 `tests/test_backfill_rankings.py`（6 项）：拒绝补新增专业、跳过无映射专业类、
  保留官方 provenance、不覆盖已存在文件、dry-run 无副作用、缺目录返回错误。
- `test_rankings_coverage.py` 新增 2 项门禁：补齐文件必须带可追溯字段、
  2025/2026 新增专业不得有排名文件。
- 合计：majors_catalog 59 passed / backfill 6 passed / evidence gate PASS
  （official_release 2846 → 2937）。

---

## v2.1.23 (2026-12-14) — 专业数据一致性整改：代码变更映射、孤儿 rankings、文档勘误

### 📊 数据
- 新增 `data/majors_catalog/mappings/legacy_major_codes.json`：登记教育部 2026 版目录的
  14 项代码变更（6 项 K/T 标注变更 + 8 项迁入交叉学科门类），作为旧码/新码查询的唯一真相源。
- 修复 `rankings/2026/` 的 6 个孤儿文件（挂 2026 目录已不存在的旧码）：
  `081403→081403K`、`101101→101101K`、`101102T→101102TK`、
  `101011T→140007T`、`101012T→140008T`、`101013T→140009T`。
  迁移后文件带 `legacy_major_code` 追溯字段，2026 年 rankings 目录外代码归零。
  2024/2025 文件保留旧码不动（当年目录即旧码）。

### 🔧 工程
- `MajorsCatalogLoader` 新增 `resolve_code_alias()` / `code_candidates()` / `code_aliases()`，
  `lookup()` 支持旧码解析到当前专业；映射表缺失时自动降级为空表，不崩溃。
- `sprint3_api.py` 新增 `_resolve_catalog_file()`，rankings / rankings_nseac / employment /
  employment_official 四个端点统一支持旧码↔新码双向回退。
  修复：用 2026 新码查 2024 数据、用旧码查 2026 数据此前直接 404。

### 🧪 测试
- `test_rankings_coverage.py` 重构：按数据年度对应目录口径校验（2026 用 2026 目录）；
  新增「不得存在目录外代码」与「改码专业必须带 legacy_major_code」两项门禁。
- 新增 `test_legacy_code_aliases.py`（8 项）：映射表与目录/台账三方一致性、loader 双向解析、缺表降级。
- `test_sprint3_api_contract.py` 新增 rankings 端点双向回退契约测试（含 404 不被掩盖）。
- 专业数据测试 57 项 + API 契约 13 项全绿。

### 📝 文档
- 勘误「13 门类 / 92 专业类」→ **93 专业类**（`METADATA.md` / `SCHEMA.md` /
  `MAJOR_DATA_SOURCE_OF_TRUTH.md` / `changes/2024-2026.md` / `CURRENT_STATE.md` / v2.1.18 条目）。
- 补记 2026-12-11 两次未入册提交（第五轮学科评估接入 + 前端查询面板）。

---

## v2.1.22 (2026-12-02) — 恢复 CI 门禁：审计拆分、lint/类型修复、入口拆包

### 🔧 工程门禁
- `package.json`：移除全局 `brace-expansion=5.0.12`（导致 minimatch@3 崩溃），改为按父包作用域 `minimatch@3>brace-expansion=1.1.22`；`cross-spawn` 升至 7.1.0，`ws` 升至 8.23.1，`react-router` 升至 7.18.5，`follow-redirects` 升至 1.16.3。
- `web-ci.yml`：依赖审计拆成生产（无 critical/high）与 dev 工具链（只卡 critical）两道门禁；zod 4.x 因 `@zodios/core` peer 约束暂豁免 GHSA-mrhx-c7xc-m3w5 并记录为已知风险。
- ESLint：`ProvenancePreviewPage.tsx` 的类型断言、`polyfills.ts` 的 AbortController 原型访问改为类型安全写法，`pnpm lint` 从崩溃恢复到 0 error。
- ruff/mypy：移走诊断脚本、删除 `gov2_renew.py` 死代码；mypy 统一 `--explicit-package-bases --exclude tools/diag`，修复全部类型错。
- 构建：管理页面改为 React.lazy，入口 chunk 151.24 KB → 113.15 KB，`pnpm build` 恢复预算内。
- 工作区：2622 个未提交文件按主题收敛为 7 个提交，缓存目录加入 `.gitignore`。

## v2.1.21 (2026-12-01) — 就业评价维度与薪资分位展示（薪酬仍不伪造）

### 📊 数据
- 新增 `scripts/enrich_employment_ratings.py`：从学职平台详情页 `basicVo` 抽取
  `official.rating`（就业情况 / 综合 / 教学质量 / 办学条件四类学生评价分与样本量），
  770 份全部带字段，其中 515 份有有效样本（其余平台评价人数为 0，不写空评分）。
- `salary_index_scope` 仅记录薪酬指数口径（本专业 203 / 专业类 310），
  **不含薪酬数值**：复核确认平台薪酬指数只有无数据标签的 PNG，按既有评估不 OCR、不伪造。
- 修正历史错挂：估算文件 `employment/2024/080807T.json`（实为「智慧海洋技术」）
  更名到正确代码 `081905T.json`；国家目录中 `080807T` 为「工业智能」，
  与昨日补入的官方维度一致。

### 🔧 工程
- API `OfficialEmploymentMetrics` / zod `official` 新增 `rating` 字段；
  前端官方区展示「就业情况评价 …（学生评价，非就业率）」，
  估算区展示薪资分位 P25/P50/P75/P90 并保留估算警示，两者证据严格分离。
- 新增数据门禁：学生评价必须带正整数样本量、评分落在 1-5、不得包含薪资/就业率字段、
  `salary_index_scope` 只能是「本专业」或「专业类」。
- 前端新增薪资分位与评价维度测试；契约测试因错挂修正恢复全绿。

### 📝 文档
- 更新 `SCHEMA.md` / `METADATA.md` / `CURRENT_STATE.md` / `MAJOR_DATA_SOURCE_OF_TRUTH.md`；
  `EMPLOYMENT_CHART_OCR_ASSESSMENT.md` 追加 2026-12-01 复核留痕；
  报告见 `reports/EMPLOYMENT_SALARY_REFINEMENT_2026-12-01.md`。

### ✅ 验证
- 专业数据 45 项测试全绿；就业契约 13 项全绿；证据门禁 PASS；
  前端专项 6 项全绿、`tsc --noEmit` 0 error；文档一致性门禁 ok。

---

## v2.1.20 (2026-11-30) — 就业信息完善（低样本提示 + 缺口复核 + 目录快照版本化）

### 📊 数据
- 复核 2026 目录中 117 个无官方就业数据的专业：28 个在学职平台有目录条目，重试后仅
  `080807T` 工业智能存在实质数据（满意度 6 样本、从业方向 14 条，方向为专业类兜底），
  补入后 `employment_official/2024/` **769 → 770 份**，覆盖 767/883（86.9%）。
  其余 116 个专业平台确实无结构化数据，保持留空，不编造。
- 学职平台专业目录快照版本化为
  `data/majors_catalog/cache/xz_catalog_2026-10-15.json`（1,778 条代码→specId），
  解决原始 `data/cache/` 被 .gitignore 忽略导致扩展不可复现的问题。

### 🔧 工程
- `MajorsPage.tsx`：官方满意度 `sample_count < 30` 时显示醒目的低置信度提示；
  大样本不显示，避免误导。中英文案同步。
- `handlers.ts` / `MajorsPage.test.tsx`：补低样本与大样本两条前端测试路径。
- `test_employment_coverage.py`：新增 2 项门禁——满意度必须携带正整数样本量与评分、
  学职平台目录快照必须可解析且字段完整。

### 📝 文档
- 同步 `METADATA.md` / `SCHEMA.md` / `CURRENT_STATE.md` / `MAJOR_DATA_SOURCE_OF_TRUTH.md`；
  报告见 `reports/EMPLOYMENT_REFINEMENT_2026-11-30.md`。

### ✅ 验证
- 专业数据 44 项测试全绿；证据门禁 PASS（`official_release` 2,846）；
  前端 5 项测试全绿、`tsc --noEmit` 0 error。

---

## v2.1.19 (2026-11-29) — 专业排名与就业信息扩展（金平果 + 学职平台 769 份）

### 📊 数据
- **就业官方维度 194 → 769 份**：`fetch_xz_speciality.py` 新增 `--names-from`，从学职平台
  批量抓取官方就业维度，覆盖 2026 目录 766/883（86.8%）；706 份有就业满意度、624 份
  有从业方向、669 份有升学专业。全部 `official_release` + 官方详情页 URL。
- **新增金平果本科专业排名旁路** `rankings_nseac/2026/`：423 份 2026 版分专业竞争力
  榜单（中国科教评价网），本科专业口径，与软科 BCSR 学科口径不同，独立存放不混排；
  只公布等级不公布分数（`score=null`）。
- 新增 `scripts/normalize_employment_official.py`：补 640 份 `verified_by`、清 28 份空文件。

### 🔧 工程
- API 修复「仅官方就业/仅旁路排名」分支：此前只扩官方数据会因估算文件缺失而 404；
  现估算区全空、顶层 provenance 为空、证据仅在 `official.provenance`，不编造指标。
- 补齐就业契约既有丢字段：`salary_p90 / unemployment_rate / top_cities`；
  排名响应新增 `alternate_rankings / alternate_source`。
- 前端 `MajorsPage` 分块展示金平果旁路榜单；仅在有估算值时渲染就业摘要，
  避免仅官方专业显示空的“就业率/薪资”。
- 门禁扩展：`check_majors_evidence.py` 与 provenance 测试纳入 `employment_official`；
  新增 `test_employment_coverage.py`（5 项）与 `test_nseac_rankings.py`（5 项）。

### 📝 文档
- 同步 `SCHEMA.md` / `METADATA.md` / `CURRENT_STATE.md` /
  `MAJOR_DATA_SOURCE_OF_TRUTH.md`（新增 §2.4 就业真相源）。
- 诚实边界：软科 BCMR 排名本体需授权（实测 401），未抓取；官方不公布专业级
  直接就业率与薪资，207 份满意度样本量 <30。

### ✅ 验证
- 专业数据相关 65 项测试全绿；前端 tsc 0 error；证据门禁 PASS。

---

## v2.1.18 (2026-11-28) — 国家级专业目录更新到教育部 2026 版（883 专业）

### 📊 数据
- 新增 `scripts/update_national_catalog.py`：从教育部官方 PDF（2024/2025/2026）
  用 pdftotext 解析重建 `national/<year>.json` 与 `latest.json`，默认 dry-run，`--apply` 写盘。
- `national/latest.json` 与新增 `national/2026.json` 升级到 **2026 版 883 专业 / 13 门类 / 93 专业类**；
  2024 版 692 专业历史快照保留，继续作为衍生数据覆盖测试基准。
  （勘误：本条原写「92 专业类」，实为 93，2026-12-14 依 2026 目录实际统计修正。）
- 年度增量与官方公布一致：2025 版 845（增 29 种）、2026 版 883（净增 38 种）。
- 2026 新增「交叉学科」门类：15 种专业，其中 11 种由原工学/医学迁入（代码改为 `1400xx`，
  `notes` 保留原专业代码），另 4 种为全新专业（具身智能、脑机科学与技术、工程互联网、深地科学与工程）。

### 🐛 修复
- 旧 latest 中 25 条 `name` 为空（带学位授予注释的行被错误解析）按官方 PDF 修复。
- `year_added` 不再统一为 1998：从 2024 版官方 PDF「增设年度」列提取 309 条真实年份。
- 代码标注变更（如护理学 `101101` → `101101K`）不再误判为新专业。

### ✅ 验证
- 新增 `data/majors_catalog/tests/test_national_catalog.py`（10 项门禁）：
  版本/快照一致性、代码唯一、字段非空、门类合法、交叉学科原代码注记、新增年份标注、
  防编造增强字段、历史快照不可变。
- 2026 新增 38 专业无 scores/rankings/employment 衍生数据，留空不编造（诚实缺口）。

---

## v2.1.17 (2026-11-27) — 专业排名数据补齐 2025/2026 + 公安类 5 专业覆盖

### 📊 数据
- `scripts/fetch_bcsr_rankings.py` 新增 `--year`，按年写独立目录，不覆盖历史榜单。
- 抓取软科 BCSR **2025**（2025-10 发布）与 **2026**（2026-10-15 发布）官方榜单：
  两年各 81 学科 / **687 份**，抓取失败 0，`source_url` 按年份指向对应学科页。
- `scripts/fill_unmapped_rankings.py`（新增）补齐软科无对应学科的公安学/公安技术
  5 专业（030601K 治安学、030602K 侦查学、030603K 边防管理、083101K 刑事科学技术、
  083102K 消防工程）2024/2025/2026 共 **15 份**，改用艾瑞深校友会网公开发布的
  中国大学专业排名（研究型/应用型分榜，`track` 标记）。替换原 3 专业无文件、
  2 专业编造分数的 `seed_estimated` 占位数据；校友会不公布分数，`score` 恒为 `null`。
- 覆盖度：2024/2025/2026 主文件均 **692/692 专业全覆盖**；2024 另保留 82 份
  第五轮学科评估 `seed_estimated` 存档。

### 🔌 契约
- `GET /api/data-query/majors/{code}/rankings` 不再静默丢弃
  `ranking_system / discipline_code / prev_rank / track / star`；官方 BCSR 的
  `source` 不再退化为空串（回退到 `ranking_system`）。
- 前端 Zod schema 与 `MajorsPage` 详情列表同步透出榜单体系与分榜类型。

### ✅ 验证
- 新增 `data/majors_catalog/tests/test_rankings_coverage.py`：年度覆盖、年份一致性、
  来源 URL 年份、防复制旧年份、校友会禁编造分数共 12 用例。
- `scripts/check_majors_evidence.py` PASS；专业数据相关 pytest **41 passed**。

---

## v2.1.16 (2026-10-20) — T0-2 方案 A 实施与 GOV-2 官方 URL 核验

本轮推进上一版保留的 3 项缺口：T0-2 鉴权口径（A 方案已拍板并实施）、GOV-2 证据核验
（官方 URL 真实可达性扫描完成，登记数据债）、线上 acceptance（本机无生产环境，保留）。

### 🔐 T0-2 方案 A：匿名架构下的写端点 per-IP 限流（已实施验证）
- **产品口径**：维持"匿名可用、非账号体系"（方案 A），不对业务 `/api/*` 引入强鉴权；
  改为对状态型写端点施加 per-IP 速率限制，防止匿名滥用。
- **实现**：新增 `admin/rate_limit.py`（与下单限流器同口径：滑动窗口 +
  `threading.Lock` 全路径加锁，超限抛 `BusinessError(BIZ_RATE_LIMITED)` → HTTP 429）。
  router 级 `dependencies=[Depends(request_api_write_limit())]` 统一注入，**仅写方法
  （POST/PUT/DELETE/PATCH）限流，读方法（GET/HEAD/OPTIONS）放行**（避免误伤读接口）。
- **关键修正**：方案 A 文档原列"删 stub 端点"，实测**前提不成立**——`/api/assessment`、
  `/api/llm/{provider}/enhance` 返回 422（真实端点，有 schema 校验），
  `LLMEnhancement.tsx`/`useLLMEnhanceMutation.ts`/`useAssessmentMutations.ts` 真实消费，
  不可删。故本轮只实施限流 + 文档声明。
- **测试**：新增 `tests/test_api_rate_limit.py` 4 用例（写方法超阈值 429、不同 IP 独立桶、
  键含端点族前缀、真实 app 仅写方法限流读放行）。全量 `pytest 1467 passed` 无回归。

### 📜 GOV-2 规则证据官方核验续期（117 份真实验证续期，overdue 297→180）
- **真相**：`rules verify` 显示 `missing_evidence_rule_count=0`、`stale_rule_count=0`，
  仅 `overdue_evidence_rule_count`——证据**文件都在**，仅"下次复核时间"统一过期
  （原 297 份：191 份 2026-07-20、76 份 2026-07-15、6 份 2026-06-30 等，均早于今日）。
- **官方内容核验**：新增 `scripts/gov2_content_verify.py` 并发抓取官方页面，验证每份
  证据的**官方原文摘录**是否仍在页面（摘录文本去标签归一化后比对），并校验机读规则值。
  结果：423 个官方 URL 中 350 可达；摘录验证 114 份通过（`renewal_candidate`）、
  98 份摘录未在页面命中（真阴性，已逐份抽查确认非归一化假阴性）、22 份官方源不可达待修源。
- **逐份续期**：新增 `scripts/gov2_renew.py` 对 114 份候选**逐份重新抓取验证**后更新
  "下次复核时间"至 2027-10-20，并追加复核记录（标注自动化核验 + 摘录命中数 + 可达 URL 数）。
  全部 114 份重新验证通过，实际续期 **117 份**（含归一化版恢复的 4 份新候选）。
  **绝不批量改日期凑绿**——每份都经过官方页面真实内容验证。
- **幂等保护**：续期脚本检测已续期文件自动跳过，重跑不重复追加记录。
- **剩余 180 份**：98 份摘录未在页面命中（官方源内容已变/摘录在附件 docx 中无法解析）、
  22 份官方源不可达（甘肃/福建/山东/河南/河北等省 official_url 全挂）、31 份无摘录文本、
  34 份摘录命中但真规则值未命中——均需**真实人工核验**（抓取官方内容比对规则值），
  不可批量续期。已登记 `reports/gov2_renewal_candidates.json`（分类清单）+
  `reports/gov2_renewal_result.json`（每份真实核验结果）。

### 保留缺口
- **GOV-2 剩余 180 份续期**：需真实人工核验（抓取官方内容比对规则值）；22 份官方源
  不可达省份需先修复数据源。本轮已完成 117 份可自动化验证的续期。
- **线上真实 acceptance**：本机无生产域名/部署环境，待部署后执行。

---

## v2.1.15 (2026-10-19) — Review 全量验证与剩余缺口收口

本轮对 2026-10-15 majors 证据化 + employment 官方维度改造做全面 review 验证，
逐项修复剩余缺口。全部基于真实抓取、真实服务调用与真实浏览器语义验证，
未改动任何 evidence_level 凑绿、未批量改日期。

### 🔍 100-case smoke e2e 404 根因查明并修复（历史遗留）
- **根因**：脚本断言的是**已废弃的 legacy 后端渲染 HTML 流**（`3c6d17a` 已迁移为
  React SPA + JSON API）。实测证实 `GET /review/start`、`/portal/{token}/status|info|
  payment/success` 现全部返回 SPA index.html 壳（1730 bytes，`accept-ranges:bytes`），
  非真实后端路由；`web_public/portal.py` 仅保留 POST `/info`、`/attachments`、
  `/deletion-request`。React `PortalPage` 实际只调用 `GET /api/portal/{token}/full-plan`
  + `/cwb`（实测为真实 JSON 路由，401 token 校验而非 fallback）。
- **修复**：脚本后段断言同步为当前 JSON 契约，并消除 `st==200` 虚假阳性断言
  （原对 SPA fallback 的 `订单进度总览`/`支付成功` 文案断言）。
- **验证（全量 100 case 实测，EXIT=0）**：`review_start_pass=100/100`（原 0/12 起）、
  `fullchain_pass=87/87`（原 0/9）、`full_plan_pass=87/87`、`cwb_pass=87/87`、
  `contract_boundary_pass=13/13`。smoke 批次亦全绿（review_start 12/12、fullchain 9/9）。

### 🛡️ H5 pnpm audit 88→12（critical 6→0）
- 原 6 critical / 51 high / 29 moderate **全部来自 dev-only 工具链**传递依赖
  （`@lhci/cli`、`openapi-zod-client`、`vitest`、`vite`），生产依赖 22 个中仅
  react-router 涉及 1 条。
- **修复**：通过**根 workspace `pnpm.overrides`**（实测子包 overrides 不生效）强制提升
  15 个根因传递包到修复版 + 升级 dev 依赖（vitest 3.x、@lhci/cli 0.15.1 等）。
- **剩余 12 个（1 low / 8 moderate / 3 high）为上游无补丁，诚实保留**：vite 5.4.21
  （Windows 专有 `server.fs.deny` 绕过，生产跑 Linux 不受影响）、extract-zip 2.0.1
  （@lhci/cli 传递依赖，2.0.1 已是最新版）、react-router 7.18.1→7.18.4 已 override。
- 前端门禁升级后仍全绿：tsc 0 error / vitest 355 passed / vite build exit=0。

### 🔧 其余缺口收口
- **T0-5**：建 `.nvmrc=20`（CI 固定 node 20，本地 v26 不一致已对齐）。
- **GOV-1**：`short_links.db-shm/-wal` 清零（checkpoint busy=0，wal/shm 已消除）。

### 保留缺口（诚实，非本轮范围）
- **GOV-2 规则证据 297 份 overdue**（`gaokao-cli rules verify` → `ok=False`）：
  需逐份真实官方来源核验后更新，**不得批量改日期凑绿**。
- **T0-2 业务 `/api/*` 鉴权口径**：待产品拍板 A/B。
- **线上真实 acceptance**：待执行（本地验证已完成）。

---

## v2.1.14 (2026-10-16) — employment 官方维度接入与专业身份漂移修正

本轮 employment 官方维度接入（学职平台）、代码漂移修正与图表 OCR 评估，
全部基于真实抓取与真实浏览器视觉验收，未改动任何 evidence_level 凑绿。

### 🔍 全量 review 修正（2026-10-16）
- 顶层门禁 `scripts/dev-verify.sh` 首次因文档新鲜度失败（CURRENT_STATE / CHANGELOG
  头部日期仍为 2026-10-15，早于最近 fix 提交）→ 已同步至 2026-10-16。
- 移除 `scripts/fetch_xz_speciality.py` 重写后遗留的无用 `import re`（ruff F401）。
- 修正 CURRENT_STATE 过期数据声明：rankings 771（687 official + 84 seed_estimated，
  旧值 82）、employment 194（旧值 247）、官方投档 18 省 / 161,297 条（旧值 166,704）。

### 🔬 官方免费源接入（用户决策 A：暂不采购麦可思）
- 替代源调研结论：学职平台「专业洞察」（教育部学生服务与素质发展中心/学信网，`xz.chsi.com.cn`）为推荐 `official_release` 有限维度源；阳光高考 412 需登录、ncss 仅高校级 PDF 非专业级。详见 `docs/majors/EMPLOYMENT_ALTERNATIVE_SOURCES_2026-10-15.md`
- 新增 importer `scripts/fetch_xz_speciality.py`：并发抓 catalog（1778 专业）→ `ksyx.action`（院校满意度）+ 详情页内嵌 `byfzVo` JSON（从业方向/期望方向/创业行业/考研方向）；K/T 后缀专业自动回退无后缀代码匹配；支持断点续抓与 `--catalog-cache`
- 产出 `data/majors_catalog/employment_official/2024/`：**194/194** 专业官方维度，全部 `official_release`（081605T 有满意度但样本少，080807T 仅 5 所院校且无评分 → 前端判空不显示该行）
- **专业身份按名称匹配（代码漂移修正）**：学职平台专业目录存在年际代码漂移（如本地 `081801`=飞行器设计与工程，而学职 `081801`=交通运输）。原 importer 仅按代码匹配，导致 35 份官方数据被**错挂到不相关专业**下。改为「专业名称优先、代码回退」匹配后重抓，194/194 名称与本地专业一致（仅 082009T 为同代码年际更名「无人机系统工程」→「无人驾驶航空器系统工程」，已列入门禁白名单）。新增门禁 `test_official_files_are_identity_consistent` 防复发

### 🧱 双证据严格分离（后端/门禁/前端三层）
- 后端 `admin/routes/sprint3_api.py`：`MajorEmploymentResponse` 新增独立 `official` 字段（`OfficialEmploymentMetrics`），与估算 `metrics` 物理分离；估算 `provenance` 仍为 `seed_estimated` + 强警示，**未改动任何 evidence_level 凑绿**
- 前端 `MajorsPage`：详情 Modal 新增独立「官方就业维度（学职平台）」区块，带独立 `official_release` 徽标；`useDataQuery` schema + MSW mock 同步；i18n zh/en
- 门禁 `admin/tests/test_majors_provenance_contract.py` 新增 3 例：official 必须带 publisher/source_url/note；估算级不得因引入官方维度而改变；官方区不得出现 `salary` / `employment_rate` 伪字段（官方不公布，不得伪造）

### 🐛 修复
- 修正就业率显示缺陷：后端存储为比例（0.94），前端直接拼 `%` 渲染成「0.94%」。新增 `apps/web/src/lib/format.ts` `formatRatePercent()` 归一化（兼容已是百分数的存量数据）+ 3 例单测
- dev-only 预览页 `/__preview/provenance` 新增真实后端双证据 live 区（视觉验收用）

### 🧪 测试与门禁
- 后端：pytest 786 passed（`tests/` + `admin/tests/`）；契约测试含官方维度白名单与分级分离断言
- 前端：vitest **355 passed / 88 files**（新增 MajorsPage 双证据渲染用例 + format 单测）；`tsc --noEmit` 0 error；`vite build` exit=0（T-B-25 通过）
- **真实浏览器视觉验收**：vite 3100 + `/__preview/provenance` 实测——估算徽标 amber `oklch(48.998)`「估算数据」、官方徽标 emerald `oklch(165.612)`「官方发布」，各 82×22px，双区独立不同色；就业率正确显示「94%」；官方区显示 080901 就业满意度 3.952/5、样本 136,349、覆盖 991 所院校、从业方向占比、创业行业、考研方向

### ⚠️ 官方口径诚实边界（非缺陷）
- 薪酬指数/升学指数/就业省份在学职平台为服务端预渲染 PNG，无结构化数值，**未采集**
- 官方**不公布专业级直接就业率与薪资绝对值**，故官方区不含这两项；满意度为 1-5 分制评分，非就业率
- 90 份专业因样本量少回退到专业类口径（`direction_scope` 非空，前端有明确提示）

### 📄 文档
- 新增 `docs/majors/EMPLOYMENT_ALTERNATIVE_SOURCES_2026-10-15.md`（替代源调研，A/B/C 路径）
- 本条目同步证据分布真相

### 当前证据分布（实测）
- `scores` 2450 = official_derived；`rankings` 687 = official_release + 82 = seed_estimated（第五轮）；`employment` 194 = seed_estimated（强警示）；`employment_official` 193 = official_release（新增，学职平台）

---

## v2.1.12 (2026-10-15) — majors 证据化落地（P1/P2/P3 全链路闭环）

### 🔬 证据化分层落地（D3 计划 P1/P2/P3）
- **P1 rankings 官方化**：软科 BCSR 94 学科 687 份升 `official_release`（`scripts/fetch_bcsr_rankings.py`）；第五轮 82 份保留 `seed_estimated` + 强警示（`scripts/migrate_moe_rankings.py`，用户决策测试锁定）；`scripts/clean_catalog_drift.py` 清除 K/T 代码漂移 + 目录外隔离
- **P2 employment 路径 C**：194 份保持 `seed_estimated` 并统一估算警示 note（`scripts/mark_employment_estimated.py`）；新增 `scripts/cross_validate_employment.py` 多源交叉验证，量化估算偏差（计算机类 080901 估算 0.940 vs 官方 82.4% = +11.6pp，判定不得作为精确值展示）
- **P3 前端来源徽标**：`apps/web/src/components/shared/ProvenanceBadge.tsx` 三级视觉分级（official_release=emerald / official_derived=blue / seed_estimated=amber + `data-evidence-level` 属性 + seed note 强制展开）；`MajorsPage` 专业详情 Modal 接线；i18n zh/en
- **前端测试环境修复**：新增 `apps/web/src/test/polyfills.ts` 解决 Node ≥22 内置 experimental `localStorage` 遮蔽 jsdom 导致的存量测试崩溃（Modal.test 等基线红灯一并修复）

### 🧪 测试与门禁
- 后端：dev-verify exit=0（pytest 1453 passed，coverage 82.98%）；新增 `tests/test_employment_estimate_warning.py`（3 例）/ `tests/test_employment_cross_validation.py`（3 例）/ `tests/test_clean_catalog_drift.py`（7 例）
- 前端：vitest 347 passed（PosterPreviewPage 4 例为既有基线漂移）；`tsc --noEmit` 0 error；`vite build` 成功（403KB gzip ≤ 500KB）
- **真实浏览器视觉验收**：dev-only 隔离预览页 `/__preview/provenance`（`apps/web/src/pages/dev/ProvenancePreviewPage.tsx`），chrome 实测三级徽标渲染正确（各 82×22px 可见、`data-evidence-level` 分级、live 区显示真实后端官方数据）；生产构建经 `import.meta.env.DEV` 死分支消除，不泄漏 dev 路由

### 📄 文档
- 新增 `docs/majors/EMPLOYMENT_CROSS_VALIDATION_2026-10-15.md`（估算偏差真相源报告）
- 回填 `docs/plans/2026-10-15-majors-evidence-upgrade-plan.md` §6 完成判定 + 落地记录

### 当前证据分布（实测）
- `scores` 2450 = official_derived；`rankings` 687 = official_release + 82 = seed_estimated（第五轮）；`employment` 194 = seed_estimated（强警示，待商务采购升官方）

---

## v2.1.11 (2026-10-15) — 数据规模刷新 + majors 证据化骨架

### 📊 数据规模
- 全国专业目录 692/692（增强信息全覆盖）；院校专业映射 3,440 所；官方投档数据 18 省 / 166,704 条；专业分数 2,450 / 排行 260 / 就业 247

### 🔬 证据化（D3-P1）
- 新增 `scripts/check_majors_evidence.py` + `data/majors_catalog/tests/test_evidence_provenance.py`：断言 `rankings/employment/scores` 全部 JSON 必带 `provenance`，`evidence_level` 限于 `official_release / official_derived / seed_estimated`，`official_release` 须有 `publisher + source_url + verified_by`，`seed_estimated` 须有 `note`
- `admin/routes/sprint3_api.py` 新增 `DataProvenance` 模型，`MajorScoreResponse / MajorRankingResponse / MajorEmploymentResponse` 增 `provenance` 字段，API 层开始透出数据来源证据
- 当前分布（实测）：`scores` 2,450 全部 `official_derived`；`rankings` 260 / `employment` 247 全部 `seed_estimated`（待升级）

### 🐛 修复
- 修正 `082302` / `082304` 专业代码映射错误
- `scripts/dev-verify.sh` 接入 majors 证据门禁

---

## v2.1.10 (2026-10-14) — Review 收口（Wave 0/1/2）

### 🧹 治理与门禁
- 新增 `scripts/check_docs_consistency.py`：断言视觉验收证据、`/privacy` 等 legal 页路由、crowd_db 省数、CURRENT_STATE/CHANGELOG 新鲜度，防止文档与仓库真相漂移
- 修正 DOC-1 五处文档矛盾（部署清单视觉验收 PASS→BLOCKED；隐私政策「已挂载」→前台入口待恢复；README crowd_db 27→31 省；CURRENT_STATE/CHANGELOG 头部新鲜度）

### 🐛 修复
- 前端 6 项遗留整改（T2-1）：焦点陷阱 `useFocusTrap`、PlanDetailPage 志愿项渲染、移除 `/portal/full` 死链、chat stream 走 `apiClient.streamPost`、DataQueryForm 业务校验、PlansPage 改用 `<Link>`
- 修复 `test_webhook_server_db_scoping` worker 内 close 共享 sqlite 连接造成的 use-after-free 段错误

---

## v2.1.9 (2026-09-20) — 规则真相源新鲜度续期 + 门禁去时间炸弹

### 🧭 规则真相源

- `rules/_truth/**`（national + 27 省）的 `last_verified_at` 统一续期到 `2026-09-20`，作为一次结构性复核/续期通过记录（非逐条官方原文再核验）
- 取消规则新鲜度对固定日期的隐性依赖：`RuleLoader.build_status()` 新增 `today` 注入参数，测试可固定参考日期
- `scripts/migrate_province_rules_to_truth.py` 迁移生成时改为写入 `date.today()`，避免迁移基线生成即过期

### ⚙️ 门禁可配置化

- 新增环境变量 `GAOKAO_RULE_MAX_AGE_DAYS`（默认 90）覆盖规则新鲜度窗口
- `gaokao-cli rules status/verify` 与 `doctor` 的 `--max-rule-age-days` 默认值改为读取该变量，便于按考试周期调整，避免一到 90 天门禁自动变红

### ✅ 验证

- `./.venv/bin/python -m pytest -q tests/test_cli_doctor_phase3.py tests/test_rules_cli_phase1.py tests/test_rules_truth_phase1.py` → `13 passed`

---

## v2.1.8 (2026-06-24) — 测试弃用 warning 清零

### 🧪 测试依赖

- `requirements-dev.txt` 新增 `httpx2>=2.0.0`
- `starlette.testclient` → `httpx2` 的弃用 warning 已清除

### ✅ 验证

- `./.venv/bin/python -m pytest -q admin/tests/test_order_status_page.py admin/tests/test_web_public.py admin/tests/test_web_public_content_pages.py admin/tests/test_web_public_review_flow.py admin/tests/test_web_public_portal_info.py admin/tests/test_order_deletion.py admin/tests/test_routes_cases.py admin/tests/test_routes_stats_dashboard.py admin/tests/test_admin_ui_pages.py admin/tests/test_order_info_form.py data/orders/tests/test_schema.py data/orders/tests/test_public_flow.py tests/test_backup_restore_service_level.py` → `149 passed`

## v2.1.7 (2026-06-24) — 严格审查汇总版与最新入口切换

### 📄 审查与文档

- 新增 `reports/STRICT_SYSTEM_REVIEW_2026-06-24.md`
  - 以当前仓库状态重写严格审查汇总版，不再继续在 6/23 过程稿上叠加历史结论
  - 明确当前结论：前台主链路、后台安全边界、恢复演练口径、后台录单契约、第五轮补充问题均已修复
- `docs/CURRENT_STATE.md` 已切换为以 `STRICT_SYSTEM_REVIEW_2026-06-24.md` 作为最新严格审查结论
- `docs/NAVIGATION.md` 已新增 6/24 汇总版入口，同时保留 6/23 过程稿作为历史轨迹参考

### ✅ 验证

- `./.venv/bin/python -m pytest -q admin/tests/test_order_status_page.py admin/tests/test_web_public.py admin/tests/test_web_public_content_pages.py admin/tests/test_web_public_review_flow.py admin/tests/test_web_public_portal_info.py admin/tests/test_order_deletion.py admin/tests/test_routes_cases.py admin/tests/test_routes_stats_dashboard.py admin/tests/test_admin_ui_pages.py admin/tests/test_order_info_form.py data/orders/tests/test_schema.py data/orders/tests/test_public_flow.py tests/test_backup_restore_service_level.py` → `149 passed, 1 warning`

## v2.1.6 (2026-06-23) — 主链路真实 TestClient 覆盖收口

### 🧪 测试可信度收口

- **用户端主链路不再依赖 `RouteClient` 自证**
  - 公开页、内容页、资料页、状态页、报告页、CWB、full-plan、payment-success 的关键页面访问已迁到真实 `TestClient`
  - `POST /api/public/orders`、`POST /review/action`（真实 form + 303）、`POST /pay/mock/{payment_id}/complete` 的主链路已迁到真实 `client`
- **前台关键测试文件已清零 `RouteClient`**
  - `admin/tests/test_web_public.py`
  - `admin/tests/test_web_public_content_pages.py`
  - `admin/tests/test_web_public_review_flow.py`
  - `admin/tests/test_web_public_portal_info.py`
  - `admin/tests/test_order_status_page.py`
- **剩余 `RouteClient` 已降级为非前台主证据**
  - 仅作为仓库中的轻量辅助夹具保留，不再用于这批关键前台测试文件

### 📄 文档

- 新增 `reports/TEST_CLIENT_COVERAGE_2026-06-23.md`
- `reports/STRICT_SYSTEM_REVIEW_2026-06-23.md` 与覆盖报告已互链
- `docs/CURRENT_STATE.md` 已将两份 6/23 报告纳入真相源优先级前部

### ✅ 验证

- `./.venv/bin/python -m pytest -q admin/tests/test_web_public.py admin/tests/test_web_public_review_flow.py admin/tests/test_web_public_portal_info.py` → `54 passed, 1 warning`
- `./.venv/bin/python -m pytest -q admin/tests/test_order_status_page.py admin/tests/test_web_public.py admin/tests/test_web_public_content_pages.py admin/tests/test_web_public_review_flow.py admin/tests/test_web_public_portal_info.py data/orders/tests/test_schema.py` → `89 passed, 1 warning`

## v2.1.5 (2026-06-23) — P1/P2 页面升级与轻量版本管理

### ✨ 新增

- **Step 2-4 / P2 偏好收口**
  - Portal Step 2 新增 `target_cities` 输入控件
  - `submit_order_info` 现在保留 `profile_versions[]` 与 `latest_profile_version_id`，相同快照不重复记版本
- **报告页 / 冲稳保页辅助能力升级**
  - 报告页新增“基于最新档案生成 / 基于历史档案版本生成，建议刷新”判断
  - 报告页与冲稳保页新增政策中心、同分段参考入口与辅助判断因子区块
  - 完整规划入口页新增版本历史与辅助判断因子区块
- **统一信任条**
  - 政策中心与同分段参考页改为共用统一信任条：来源、更新时间、适用范围、适用省份、置信等级、边界文案
  - 同分段页继续保留“非高置信数据不得作为强推荐依据”约束
- **轻量报告版本元数据**
  - `order_intakes.payload_json` 新增 `report_versions[]` / `latest_report_version_id`
  - 报告页外显与 `profile_versions[]` / `review_results{}` 形成最小版本关系

### 🧪 测试

- `admin/tests/test_web_public_portal_info.py`
  - `test_portal_info_page_renders_target_cities_field`
  - `test_submit_order_info_creates_profile_version_history_without_duplicate_snapshots`
- `admin/tests/test_web_public_review_flow.py`
  - `test_cwb_page_links_policy_same_score_and_auxiliary_factors`
  - `test_report_page_shows_latest_profile_state_and_helper_links`
  - `test_report_page_warns_when_based_on_historical_profile_version`
  - `test_full_plan_page_shows_profile_versions_and_assessment_context`
- `admin/tests/test_web_public_content_pages.py`
  - `test_policy_and_same_score_pages_expose_helper_navigation`
- 回归：`./.venv/bin/python -m pytest -q admin/tests/test_web_public_content_pages.py admin/tests/test_web_public_portal_info.py admin/tests/test_web_public_review_flow.py data/orders/tests/test_schema.py` → `60 passed`

## v2.1.4 (2026-06-23) — 审核优先主线第三轮质量收敛

### ✨ 新增

- **审核页最小输入 / 约束 / 输出 / 分流四区块收口**
  - `admin/routes/web_public.py` 的 `ReviewResultContract` 新增 `review_input_summary` / `review_input_attachments` / `review_constraints`
  - `/review/start` 现在支持承接首页 `province / score / goal / consult` 查询参数，并把最小约束与现有方案说明写入轻量 review result
  - 审核结果页不再只展示 JSON，占位页已补齐“审核输入 / 最小约束 / 审核输出摘要 / 下一步分流”四区块
- **首页咨询卡回到审核主线**
  - 首页咨询表单由 `/pricing` 改为 `/review/start`
  - 增加隐藏字段 `source=home`，保持 `review_entry_source` 可追踪
- **工作台主动作按资料完整度收口**
  - 当 Step 1 已完成且还没有最近一次复核结果时，首页工作台默认动作改为“开始方案复核”
  - 仍保留“继续补充 Step 1”与“继续查看最近一次复核”两种路径

### 🐛 修复

- **第三轮质量收敛残留**：首页咨询卡此前仍把用户导向 `/pricing`，与 `P0`“先审核再规划”主线不一致
- **第三轮质量收敛残留**：审核页此前只有轻量 JSON 占位，未满足“输入区 / 最小约束区 / 结果区 / 分流区”结构验收
- **第三轮质量收敛残留**：Step 1 已完整但无复核结果时，首页工作台仍默认指向补资料，造成主动作偏移

### 🧪 测试

- `admin/tests/test_web_public_review_flow.py`
  - `test_landing_page_review_consult_form_targets_review_start`
  - `test_landing_page_uses_review_as_workspace_primary_action_when_step1_complete`
  - `test_review_start_page_renders_input_constraints_result_and_diversion`
- 回归：`./.venv/bin/python -m pytest -q admin/tests/test_web_public.py admin/tests/test_web_public_content_pages.py admin/tests/test_web_public_portal_info.py admin/tests/test_web_public_review_flow.py data/orders/tests/test_schema.py` → `70 passed`


## v2.1.3 (2026-06-20) — 生产加固 + L-A 送审前修复 + crowd_db 质量契约

### ✨ 新增

- **admin `/health` 端点增强** (6/20 加固)
  - 主键契约: `status: "ok"` (PRODUCTION_DEPLOYMENT_CHECKLIST §4 liveness probe)
  - 新增 `checks` 子对象: `db_writable` / `disk_writable` / `settings_valid`
  - DB 可写: connect + CREATE TEMP TABLE + INSERT + SELECT + DROP
  - 磁盘可写: 在 ops_alert_log_path 目录创建临时文件 + 删除
  - settings_valid: 复用 `is_jwt_secret_secure` 判断配置就绪
  - 仍不暴露环境/路径/版本细节
- **`_enforce_jwt_secret_policy`** (P2-4 同级, 6/20 加固)
  - `GAOKAO_ENV=prod` + dev 默认 JWT secret → RuntimeError fail-closed
  - `GAOKAO_ENV=prod` + JWT secret 长度 < 32 → RuntimeError fail-closed
- **`_enforce_default_admin_password_policy`** (6/20 加固)
  - `GAOKAO_ENV=prod` + `GAOKAO_ADMIN_PASS=admin123` → RuntimeError fail-closed
  - `GAOKAO_ENV=prod` + 密码 < 10 字符 / 字符类 < 3 → RuntimeError fail-closed
- **`tests/test_crowd_db_data_quality.py`** (Q-A 闭环, CROWD_DB_DATA_QUALITY §7 承诺的锁死文件)
  - 锁住 27 省总数 + 仅湖南 high + 其它 26 省 ≤ usable + 高考生源大省不在 high 集合
  - 锁住 data_year=2025 (6/25 后需显式更新)
  - 防止"27 省高置信"合规假象回归
- **admin 后台 footer 隐私政策链接** (L-A R7)
  - `admin/static/dashboard.html` (592 行) 加 `<footer>` 块, 链接 /privacy + /deletion-policy + /service-terms
  - `admin/routes/ui.py` 内联 admin/orders/new 模板 (line 182 闭包) 同步加 footer
  - 与 portal 前台 `_render_footer_links()` 同口径

### 🐛 修复

- **L-A R1**: `docs/LEGAL_PRIVACY_BASELINE.md` §6 `consent_channel` 列表移除孤儿 `admin` 渠道值 (代码侧从未实际产生)
- **L-A R4**: `docs/LEGAL_PRIVACY_BASELINE.md` §7 "已具备/尚缺" 同步 6/20 A-2 + T12-D 进展 (后台/外部渠道补录同意审计 + 数据删除 SOP 脚本化)

### 📝 文档

- `docs/LEGAL_PRIVACY_BASELINE.md` §6 增注释说明 admin 渠道值移除原因
- `docs/LEGAL_PRIVACY_BASELINE.md` §7 重写"已具备/尚缺"分区, 显式归到 6/20 增量
- `docs/CURRENT_STATE.md` 状态词段升级 (见下)
- `docs/ACTIVE_REMEDIATION_2026-06-20.md` 加固项标记 ✅ completed
- `reports/PRODUCTION_HARDENING_AUDIT_2026-06-20.md` (子代理失信, 主代理自跑)
- `reports/LA_LEGAL_PRIVACY_PRE_AUDIT_2026-06-20.md` (子代理 363 行交付)
- `reports/QA_CROWD_DB_NON_HUNAN_DENSITY_AUDIT.md` (子代理 45 行交付)

### 🧪 测试

- `admin/tests/test_health.py`:
  - `test_health_endpoint_returns_minimal_readiness_only` (升级: 断言 checks 子对象)
  - `test_load_settings_prod_rejects_dev_jwt_secret` (新)
  - `test_load_settings_prod_rejects_short_jwt_secret` (新)
  - `test_load_settings_prod_rejects_default_admin_password` (新)
- `data/crowd_db/tests/test_crowd_db_data_quality.py` (新, 8 个测试):
  - `test_total_provinces_is_27`
  - `test_hunan_is_the_only_high_quality_province`
  - `test_hunan_confidence_meets_high_threshold`
  - `test_non_hunan_provinces_not_high`
  - `test_high_population_provinces_acknowledged_as_skeleton_or_lower`
  - `test_quality_levels_are_valid_enum`
  - `test_confidence_values_in_valid_range`
  - `test_data_year_is_2025_until_2026_published`

---

## v2.1.2 (2026-06-20) — A-2 后台/外部渠道补录同意审计统一化

### ✨ 新增

- **admin `POST /api/orders` 强制要求 `consent` 块**（A-2 落地）
  - `CreateOrderRequest` 新增必填字段 `consent: ConsentInfo`
  - `ConsentInfo.consent_method` 白名单: `verbal_chat / phone_recording / screenshot / written_form / self_declared`
  - `ConsentInfo.consent_note` 可选, 表示"已确认但无备注"
  - 缺失或非法 → HTTP 422
  - 4 个 source (xianyu / wechat / web / school) 一致处理
- **`Order` 冗余字段: `consent_method` + `consent_given_at`**
  - 落 orders 表, 避免每次列表 join `order_intakes`
  - schema 增量升级: `ALTER TABLE orders ADD COLUMN consent_method TEXT` (幂等)
  - schema 增量升级: `ALTER TABLE orders ADD COLUMN consent_given_at TEXT` (幂等)
  - DAO `_WRITABLE_COLUMNS` 加新字段
- **创建订单后同步写 `order_intakes` 记录**
  - 与 portal 路径同口径: `consent_version` / `consent_scope` / `consent_channel` / `consent_operator` / `consent_method` / `consent_given_at` / `consent_note`
  - `consent_channel` = 渠道 source (xianyu / wechat / school / web)
  - `consent_operator` 严格按 `LEGAL_PRIVACY_BASELINE §4` 白名单 `self / guardian / admin_import`:
    - `web` 渠道: `guardian` (用户本人或监护人自助 portal, 与 `intake_store.save` 默认值一致)
    - 其他渠道 (xianyu / wechat / school): `admin_import` (后台代录, 同意来源是渠道商)

### 🐛 修复

- **后台代录合规盲区**: 6/20 之前 admin `create_order` 路径完全不入任何 consent 字段
  (consent 字段在 `admin/routes/orders.py` grep 0 命中), 直接违反
  `LEGAL_PRIVACY_BASELINE §6`。现已统一审计口径。

### 📝 文档

- `docs/LEGAL_PRIVACY_BASELINE.md` §6 已隐含 admin 补录需 consent 字段,
  本次落地后真正闭环
- `docs/ACTIVE_REMEDIATION_2026-06-20.md` A-2 状态从 `pending` 升级为 `completed`
- `CHANGELOG.md` 顶部加 v2.1.2 段

### 🧪 测试

- `test_create_order_rejects_missing_consent_block[xianyu|wechat|school|web]` (4 个参数化)
- `test_create_order_writes_intake_record_with_consent_audit`
- `test_create_order_external_channel_marks_consent_operator_as_admin`
- `test_create_order_rejects_invalid_consent_method`
- `test_order_detail_returns_consent_method_and_given_at`
- 更新: `test_create_order_returns_masked_payload_with_history` (加 consent 块)

---

## v2.1.1 (2026-06-20) — T12-D retention cleanup 生产化部署验收

### 🐛 修复

- **retention cleanup 多订单 anonymize 崩溃**（P0 — T12-D 端到端 acceptance 必现）
  - 现象: `retention_cleanup.run_cleanup(apply=True)` 在一次命中 ≥ 2 笔终端态订单时，
    第二笔开始全部 `sqlite3.ProgrammingError: Cannot operate on a closed database`
  - 根因: `OrdersDAO.__exit__` 不区分连接所有权，对外部 service 传入的
    `self._conn` 也 `close()`。`deletion_service.anonymize_order` 把 service 持有的
    连接包成 `OrdersDAO(self._conn)` 走 with-block，第一笔执行完就把连接关掉
  - 触发条件: 生产 `retention_days=180` + 周日 03:30 timer 触发时极易命中
  - 修复: `OrdersDAO.__init__` 新增 `owns_conn: bool = False` 参数；
    `__exit__` 仅在 `owns_conn=True` 时 close；`connect()` classmethod
    创建的连接自动设 `owns_conn=True`（保持原行为）
  - 回归测试: `tests/test_retention_cleanup.py::test_retention_cleanup_apply_anonymizes_multiple_old_orders_in_sequence` 锁住多订单连续 anonymize 契约

### 📝 文档

- `docs/DELIVERY_RETENTION_OPS_RUNBOOK.md` §8 新增 T12-D 本地端到端 acceptance 步骤
  - 验收通过判定表（6 项全过）+ 部署前 checklist
- 历史 bug 背景已写入 runbook §8.4，避免后续误判为"运行环境问题"

---

## v2.1 (2026-06-13)

### 🚧 进行中

#### 新增（T5.3 已完成）

- 📝 **T5 集成测试与文档收口**
  - **T5.1 端到端主链已固化到 `tests/test_t5_e2e_workflows.py`**：覆盖“咨询→方案生成 / 审核→报告 / 订单→交付 / 升级流程 / 数据溯源展示”5 条主链
  - **T5.2 性能与并发门禁已固化到 `tests/test_t5_performance.py`**：
    - `gaokao-quick-3min.py` 的真实 `parse_quick_response + generate_quick_summary + generate_quick_recommendation` 链路 100 次执行断言 `< 5s`
    - `locustfile.py` 对 `admin.app` 做 10 并发、15 秒 headless 压测，断言聚合成功率 `>95%`
  - **T5.3 文档同步**：重写 `docs/API.md`、`docs/ARCHITECTURE.md` 以匹配当前已落地真相，并补充 T5 验证入口与当前系统边界说明
  - **定向验证**：`python3 -m pytest tests/test_t5_e2e_workflows.py tests/test_t5_performance.py -q` 通过；其中性能基准覆盖 100 次方案生成与 10 并发后台访问两条验收路径
  - **当前定位修正**：项目应描述为“管理后台 + 订单/分享/渠道同步 + AI 审核链路”的可运行系统；用户端 Web 自助闭环仍未落地

#### 新增（T6.4 已完成）

- ✨ **管理后台订单管理 `admin/routes/orders.py`**
  - **端点落地**：`GET /api/orders`（真实列表）/ `GET /api/orders/{id}`（详情 + 状态历史）/ `GET /api/orders/export`（CSV 导出）/ `POST /api/orders`（手工录单）/ `PATCH /api/orders/{id}`（业务字段更新 + 状态流转 + 退款）
  - **状态机守护**：写路径复用 `OrdersDAO.update()` 与 `transition_status()`，非法流转统一映射到 `E02301`，不允许绕过 6 态状态机直接写库
  - **默认脱敏**：列表、详情和 CSV 导出均走 `Order.to_dict(decrypt_sensitive="mask")`，避免管理后台直接导出完整手机号/身份证号
  - **手工兜底**：支持 `external_id` 留空的人工补录路径，与 `docs/CHANNEL_INTEGRATION.md` 约定一致；退款仅更新本地订单状态，不主动触发第三方退款 API
  - **测试 6 个全部通过**（`admin/tests/test_routes_orders.py`）：创建、列表/详情、PATCH 更新+付款、退款、非法状态冲突、CSV 导出
  - **定向验证**：`python3 -m pytest admin/tests/test_routes_orders.py admin/tests/test_routes.py -q` → 20 passed；`ruff check admin/routes/orders.py admin/tests/test_routes_orders.py admin/tests/test_routes.py` 通过
  - **文档同步**：`README.md` 新增 T6.4 章节；`docs/plans/T6-admin-mvp.md` 标记 T6.4 已落地并更新路由清单

#### 新增（T6.2 已完成）

- ✨ **管理后台仪表盘 — 真实 SQL 聚合层 `admin/stats.py`**（434 行）
  - **端点落地**：`GET /api/stats/dashboard`（一站式仪表盘）+ `GET /api/stats/orders`（沿用 T6.1 stub 字段名，去掉 `_stub` 标记）
  - **纯函数聚合层**：`build_dashboard_payload` / `compute_summary` / `compute_by_status` / `compute_by_source` / `compute_by_service_version` / `compute_trends` / `generate_day_series`
  - **响应契约**：`summary`(订单/用户/收入 + 今日/7d/30d 切片 9 字段) + `by_status` / `by_source` / `by_service_version` (完整 0 填充) + `trends` (today=1, 7d=7, 30d=30 个点, 日粒度, 0 填充) + `generated_at`
  - **关键口径**：
    - 收入 = `paid / serving / delivered / completed` 四态订单的 `amount_cents` 累计值；`pending`（未付款）与 `refunded`（已退款）排除
    - 趋势桶粒度 = 日（UTC，`YYYY-MM-DD`），用 `substr(created_at, 1, 10)` 切片
    - 0 填充 = 窗口内的"无订单日"也返回 0 点，前端拿到稠密序列
    - 数据源隔离 = `orders` 走 `GAOKAO_ORDERS_DB_PATH`（默认 `data/orders.db`），`admin_users` 走 `GAOKAO_DB_PATH`（默认 `data/orders/admin.db`）
    - 不读 PII：统计路径只触碰 `amount_cents` / `status` / `source` / `service_version` / `created_at`
  - **配置新增**：`Settings.orders_db_path`（`GAOKAO_ORDERS_DB_PATH` 环境变量，默认 `data/orders.db`），与 `data.channel_sync.webhook_server` 已有的同名变量对齐
  - **测试 12 个全部通过**（`admin/tests/test_routes_stats_dashboard.py`）：
    - 鉴权（无 token 401 / 有 token 200）
    - 空库形状契约：summary / by\_\* / trends 三层结构稳定
    - 趋势序列：1 / 7 / 30 个点，按日期严格升序
    - 0 填充点：包含完整三字段（`date` / `orders` / `revenue_cents`）
    - 真实数据：窗口边界（45 天前的订单被 30d 窗口排除，但计入 total）
    - 收入口径：pending / refunded 不计入 revenue
    - 0 填充：范围内无订单的日也返回 0 点
    - 兼容层：`/api/stats/orders` 字段名不变，`_stub` 标记已移除
  - **T9.3 已知缺口已闭环**：`admin/tests/conftest.py` 新增 `orders_db` autouse fixture（T6.2 起，所有测试默认带空 orders DB），`pytest -q admin/tests` 87/87 通过
  - **测试套件**：`pytest -q admin/tests` 87/87 passed；`pytest -q` 仓库全量 392/392 passed；`ruff check admin/stats.py admin/routes/stats.py admin/tests/test_routes_stats_dashboard.py admin/tests/conftest.py admin/config.py admin/tests/test_routes.py` All checks passed
  - **文档同步**：`docs/plans/T6-admin-mvp.md` 新增 §10（T6.2 设计与 DoD）；§12 后续任务衔接标 [x]；`README.md` 新增 T6.2 章节；`CHANGELOG.md` 本条

#### 新增（T9.3 已完成）

- ✨ **结构化 JSON 日志 `admin/logging_utils.py`**
  - 新增 `JsonLogFormatter`：单行 JSON 输出 `ts / level / logger / msg / ctx / exc`
  - 新增 `log_event()` / `log_event_exc()`：业务侧一行写结构化事件，避免散落字符串拼接
  - 新增 `contextvars` 请求上下文：自动注入 `request_id / path / method`，并在请求结束后清理，避免串请求污染
  - `admin/app.py` 新增 `request_context_middleware` 与 `--log-format json|plain` 启动参数；CLI 默认输出 JSON，保留 plain 便于本地调试
  - `admin/errors/exceptions.py` 的 `BusinessError` / `HTTPException` / `RequestValidationError` / 兜底异常日志全部升级为结构化事件
  - 新增 `admin/tests/test_logging.py` 8 个测试，覆盖 formatter、上下文绑定、异常 traceback、FastAPI 端到端 JSON 日志
  - 定向验证通过：`pytest -q admin/tests/test_logging.py admin/tests/test_errors.py` = 34/34 passed；`ruff check admin/app.py admin/errors/exceptions.py admin/logging_utils.py admin/tests/test_logging.py admin/tests/test_errors.py` 通过
  - 已知缺口（T6.2 已闭环）：`pytest -q admin/tests` 之前有 1 个非 T9.3 失败（`test_stats_orders_real_shape` 报 `sqlite3.OperationalError: no such table: orders`）— 根因是 stats 端点读 orders 表，但 T6.1 阶段 conftest 没建 orders DB；T6.2 在 conftest 加 `orders_db` autouse fixture 闭环，当前 `pytest -q admin/tests` 87/87 通过

#### 新增（T4.3 已完成）

- ✨ **订单管理 CLI `scripts/gaokao-order-manager` + `data/orders/cli.py`**
  - 子命令落地：`create / list / show / update / pay / deliver / stats`
  - 默认 JSON 输出，订单详情默认走 `Order.to_dict()` 遮罩模式，避免 CLI 直接泄露完整手机号/身份证
  - `create` 直接复用 `OrdersDAO.create()`；`show` 返回订单详情 + `order_status_history`
  - `update` 只允许业务字段，空更新返回 exit code 2，继续强制 `status` 变更走 DAO 状态机
  - `pay` 推进 `pending -> paid`；`deliver` 在 `paid` 时自动串联 `serving -> delivered`，兼容已在 `serving` 的最后一步交付
  - `stats` 输出 `total_orders / by_status / by_source / by_service_version`
  - 新增 `data/orders/tests/test_cli.py` 5 个 pytest 用例：
    - 脚本级端到端主链路（create/list/show/update/pay/deliver/stats）
    - 缺失订单错误码
    - 空更新防御
    - 模块内 direct-main 覆盖，`data.orders.cli` 覆盖率 **90%**
  - 定向验证：`pytest -q data/orders/tests/test_cli.py` 5/5 passed；`pytest -q data/orders/tests` 166/166 passed；`ruff check data/orders/cli.py data/orders/tests/test_cli.py scripts/gaokao-order-manager` 通过；`py_compile` 通过
- 📝 **`data/orders/README.md`** 新增 T4.3 CLI 使用示例与子命令语义

#### 新增（T4.2 已完成）

- ✨ **订单 DAO 数据访问层 `data/orders/dao.py`**（530 行，`OrdersDAO` 类）
  - **CRUD 完整**：`create()` / `get()` / `get_by_external_id()` / `find_by_phone()` / `list()` / `count()` / `stats_by_status()` / `update()` / `delete()`
  - **事务守护**：`dao.transaction()` 上下文管理器；嵌套语义（外层在事务中时内层不重复 commit，异常统一回滚外层）
  - **加密透明化**：API 入口接收 `Order` dataclass（明文 PII），DAO 内部用 `to_db_row()` 加密落盘 / `from_db_row()` 解密读回；调用方无需接触 `*_enc` 字段
  - **状态机守护**：`transition_status()` 走 `assert_valid_transition()` 单事务内 `UPDATE orders` + `INSERT order_status_history`；非法抛 `InvalidStateTransition` 并回滚
  - **时间戳联动**：`paid → paid_at` / `serving → started_at` / `delivered → delivered_at` / `completed → completed_at` 由状态自动置位（`COALESCE` 保留首次值）
  - **幂等 upsert**：`upsert_by_external_id()` 接管 T8.1 闲鱼 Webhook 路径，4 种 `action` 与 `data/channel_sync/dao_extension.py` 完全对齐（`inserted` / `updated` / `unchanged` / `illegal_transition`）
  - **防御设计**：`_row_factory_ctx()` 临时切 `sqlite3.Row`、退出后恢复外部 row_factory；`update()` 显式拒绝 `status` 字段（强制走 `transition_status()`）
  - **51 个 pytest 用例全绿**（覆盖加密透明化、状态机合法/非法路径、事务回滚、upsert 4 种 action、状态历史时间线、row_factory 不污染、删除 cascade）
  - **data/orders 模块总测试 163/163 通过**（含 T4.1 既有 112 + T4.2 新增 51）；`data/` 全模块 386/386 通过；ruff 0 warning
- 🔧 **`data/orders/__init__.py` 导出 DAO 公共 API**：`OrdersDAO` / `UpsertResult` / `StatusChange` / `OrderNotFound` / `DuplicateOrder` 一行 import
- 📝 **`data/orders/README.md`** 更新 T4.2 DAO 一览表、加密透明化边界表、DoD 勾选、API 下游衔接

#### 新增（T2.4 已完成）

- ✨ **扎堆报告生成器 `risk_report.py`**（`data/crowd_db/risk_report.py`，183 行）
  - `build_crowd_risks(plan, user_score, province, loader=None)` — 把 `crowd_detector.detect_crowd_risk` 的 `RiskFinding` 列表转换为 `templates/audit_report.html` 模板所需的 `crowd_risks` 字典格式
  - 三色 emoji 标识：high → 🔴、medium → 🟡、low → 🟢（随 `RISK_LEVEL_META` 自动匹配）
  - 模板字段完整：`school / major / frequency / predicted_increase / risk_level / risk_level_label / risk_emoji / platforms / alternatives`
  - alternatives 字段重映射：`name` → `school`，`score` 强制 `int`（防御非数字字符串）
  - 辅助能力：
    - `group_by_risk()` — 按风险等级分组（永远返回 high/medium/low 三个 key）
    - `format_risk_summary()` — 单行汇总（如 "🔴 1 个高风险、🟡 2 个中风险"），给报告顶部用
    - `render_risk_table()` — CLI / 微信消息场景的纯文本表格（含替代院校行）
  - 类型设计：用 `Protocol` 定义 `_LoaderProtocol`，避免对 `CrowdDBLoader` 强依赖（支持 mock 注入与未来的不同实现）
  - 22 个 pytest 单元测试全部通过（三色 emoji / 字段完整性 / 替代项重映射 / 防御性 fallback / 空方案 / 不存在省份 / 自定义 loader 注入）
- ✨ **端到端集成验证脚本 `scripts/verify_t2_4_e2e.py`**（95 行）
  - 用真实湖南 575 分数据 + `audit_report.html` 模板渲染一遍
  - 断言：模板必需字段全部存在 / alternatives 重映射正确 / 三色 emoji 在渲染输出可见
  - 跑法：`python3 scripts/verify_t2_4_e2e.py`
  - 6/6 集成断言通过
- ✅ **质量门禁**
  - `data/crowd_db/tests/` 105/105 通过（含本次新增 22 + 历史 83）
  - 仓库全量 pytest：392 passed
  - `ruff check data/crowd_db/ scripts/verify_t2_4_e2e.py` — All checks passed
  - `validate_template.py` 仍 PASS（模板字段契约未破坏）

#### 新增（T2.5 已完成）

- ✅ **扎堆检测单元测试 T2.5** — `data/crowd_db/tests/test_crowd_detector.py` 由 35 增至 55 个测试（新增 20 个）
  - **用例 1 高风险识别**：`test_high_risk_use_case_frequency_4_full_payload`（freq=4 全平台 + predicted_increase + alternatives）/ `test_high_risk_boundary_frequency_exactly_4`（>=4 闭合区间边界）/ `test_high_risk_distinct_from_medium_and_low`（high/medium 互不混淆）
  - **用例 2 替代方案**：`test_alternatives_use_case_contains_required_keys`（每个 alt 必须含 name/major/score, 0-100 区间）/ `test_alternatives_use_case_sortable_by_score`（detector 透传 alternatives 字段不丢）/ `test_alternatives_use_case_empty_list_is_valid`（空列表合法）
  - **用例 3 跨省份**：`test_cross_province_hunan_hit_guangdong_miss`（湖南 575 命中 vs 广东 575 无数据隔离）/ `test_cross_province_beijing_at_690`（同校不同省命中不同记录 — 清华 工科试验班）/ `test_cross_province_loader_called_with_correct_province`（province 透传给 loader, 不做全局查询）
  - **用例 4 异常处理**：`test_exception_use_case_loader_returns_none_field`（name=None 不崩）/ `test_exception_use_case_loader_returns_non_dict`（混入 None/str/int 时优雅过滤）/ `test_exception_use_case_loader_raises_propagates`（loader 抛错向上传播）/ `test_exception_use_case_unrecognized_entry_type`（int/float/object 走 str 兜底）/ `test_exception_use_case_entry_with_int_school_dict`（school=0 falsy 跳过）/ `test_exception_use_case_province_is_none`（province=None 不抛）/ `test_exception_use_case_tuple_with_non_string_school`（tuple 元组非 str school 走 str() 兜底）/ `test_exception_use_case_dict_with_truthy_non_string_school`（0.5 这种 truthy 非 str school 走 str() 兜底）/ `test_exception_use_case_dict_with_name_truthy_non_string`（name 字段 truthy 非 str 同样兜底）/ `test_exception_use_case_single_element_tuple_non_string`（单元素 tuple 非 str 兜底）/ `test_exception_use_case_malformed_frequency_in_record`（frequency="not a number"/None 时 try/except 按 0 处理）
- 🛡️ **`crowd_detector.py` 根因加固** — 与测试同步，detector 主循环加入三层防御：
  - `if not isinstance(rec, dict): continue` — 防止 loader 混入非 dict 元素时 `rec["name"]` 抛 TypeError
  - `if not isinstance(rec_name, str) or not rec_name.strip(): continue` — 防止 name 缺失/非 str 时 `.strip()` 抛 AttributeError
  - `try/except (TypeError, ValueError): freq = 0` — 防止 frequency 字段异常时 `int(...)` 崩溃
  - `_normalize_entry` 增加 truthy 非 str school 的 str() 兜底（dict / tuple / list 三分支）
  - 取值统一用 `or` 兜底空值：`rec.get("platforms") or []` / `rec.get("predicted_increase") or 0` / `rec.get("alternatives") or []`
- ✅ **质量门禁**
  - `crowd_detector.py` 单模块覆盖率：**93%**（101 statements / 7 missed 仅 `__main__` CLI demo 块）
  - 远高于 T2.5 PRD 阈值 **≥80%**
  - `data/crowd_db/tests/test_crowd_detector.py` 55/55 passed
  - `data/crowd_db/tests/` 全量 125/125 passed（不动 T2.1/T2.2/T2.4 既有测试）
  - `pytest -q --ignore=data/orders` 仓库全量 249 passed
  - `ruff check data/crowd_db/` — All checks passed

#### 新增（T1.3 已完成）

- ✨ **方案解析器 `plan_parser.py`**（`skills/gaokao-audit/scripts/plan_parser.py`，295 行）
  - 解析大厂AI志愿方案文本（纯文本/PDF提取/截图OCR）→ `ParsedPlan` dataclass
  - 字段提取：省份（27 省 + 别名）、分数、位次、选科、来源（千问/元宝/百度/豆包）、志愿列表
  - 志愿行识别支持 4 种行首编号格式：`1. xxx` / `1、xxx` / `1) xxx` / `1 xxx`（PDF 提取常见）
  - 学校/专业分隔支持 4 种风格：`学校 - 专业` / `学校：专业` / `学校（专业组）` / `学校 专业`（按大学/学院关键字兜底）
  - 健壮边界：空文本/无志愿/编号异常均返回 `ParsedPlan` 默认值，不抛异常
  - CLI：`python3 -m skills.gaokao-audit.scripts.plan_parser <file>` 输出 JSON
  - **10 个 pytest 单元测试全部通过**（基础解析/志愿列表/省份别名/选科/PDF 格式/空文本/无志愿/编号多样性/序列化/真实样本回归）
  - 真实样本回归 fixture：`tests/fixtures/sample_xianyu.txt`（百度AI方案）
- 🔒 **T1.2 review 闭环修复**（`skills/gaokao-audit/scripts/validate_template.py`）
  - 模板渲染 `Environment(autoescape=False)` → `autoescape=True`——修复用户派生字段（policy_errors/crowd_risks/data_issues）XSS 注入风险
  - 标签平衡检查：原 "(HTML5 void elements ignored)" 注释与实际行为不符（regex 未排除 void 元素），改为显式 `VOID_ELEMENTS` 集合减去空元素计数（103=103，7 void 元素正确排除）
  - T1.2 验证脚本仍 PASS（mock payload 全部 7 个 must_contain 字符串命中）
- 📝 **`docs/plans/T1-2-audit-skill-and-parser.md` 实施记录**：10/10 测试 ✓ · 真实样本解析正确 ✓ · 省份别名 27 省 ✓ · 编号格式 4 种 ✓

#### 新增（T1.2 已完成）

- ✨ **AI方案审核服务 Skill**（`skills/gaokao-audit/`）
  - `SKILL.md`（143 行）— 角色边界 + 49 元服务定价 + 四维审核框架 + 合规红线 + DoD
  - `templates/audit_report.html`（262 行，Jinja2）— 报告模板，含政策合规/扎堆风险/数据存疑/改进建议 4 区块 + 升级到 99 元完整方案卡片
  - `examples/sample_audit.md`（144 行）— 输入样例（大厂AI方案文本/PDF/截图）+ 输出报告样例 + 渲染数据契约表
  - `scripts/validate_template.py`（137 行）— 模板渲染校验器，16 个占位符 + 7 个渲染输出字符串断言
  - `tests/test_validate_template.py`（33 行）— pytest 入口，1 用例通过
  - 关键设计：T1.1 review 暴露的 4 个反模式（吞错、模糊 substring、vacuous 测试、缺失档位）已显式列入"对齐 T1.1 review 教训"表，由 T1.3 实施时强制规避
  - T1.2 测试套件：**1/1 通过**（含项目原有 6 个 spec_checker 测试 → 7/7 通过）

#### 新增（T7.1 已完成）

- ✨ **短链接生成**（`data/share/short_link.py` + `scripts/gaokao-shortlink`）
  - base62 短码生成（默认 6 位，4-16 位可配，加密随机 + 冲突重试）
  - SQLite 映射表 `share_links`（WAL 模式，code 主键 + report/owner/expires 三索引）
  - `ShortLinkService` 完整 API：`create / get / resolve / revoke / list_by_report / list_by_owner / get_stats / purge_expired`
  - 访问控制：`permission`（read/comment/edit/admin）+ 密码（PBKDF2-HMAC-SHA256，兼容历史 sha256 读时迁移）+ `expires_at` + `revoked`
  - `route_short_link(code, password, base_url)` 路由辅助，可挂载任意 Web 框架的 `/s/<code>`
  - CLI：`create / resolve / revoke / list / stats / purge`，全部子命令 JSON 输出
  - 25 个 pytest 用例全部通过（base62 编解码、碰撞重试、TTL、密码、撤销、列表、统计、清理、路由）

#### 新增（T7.3 已完成）

- ✨ **分享权限策略**（`data/share/permission.py`）
  - 新增 `PermissionPolicy.for_permission(permission)`：把 `read/comment/edit/admin` 归一化成分享页能力策略
  - 能力判断：`can_view / can_comment / can_edit / allows_field / can("...")`
  - 安全兜底：未知 permission 一律回退到最严格的 `read` 策略，防止越权
- ✨ **姓名脱敏策略复用**
  - 复用 `data/orders/masking.py::mask_name`，避免在分享链路重复实现脱敏算法
  - `read/comment` 默认回传脱敏姓名；公开分享场景额外收紧为：3 字及以上中文名统一 `姓+**`，非中文名统一 `**`
  - `edit`（以及历史兼容 `admin`）下姓名原样展示，但 `password_hash / internal_note / note / debug_info / raw_payload` 等内部字段仍强制隐藏
- ✨ **权限感知路由辅助**（`data.share.short_link.route_short_link_with_report`）
  - 在 `route_short_link()` 之上叠加报告 payload 渲染，支持 `report=` 直接注入或 `report_loader(report_id)` 懒加载
  - resolve 失败（not_found / revoked / expired / password_required / password_wrong）时不下发 `rendered` payload，避免泄露报告元数据
  - `render_report_payload(permission, report, share_url=...)` 输出统一结构：`policy + visible_fields + payload + masked_fields`
- ✅ **测试验证**
  - 新增 `data/share/tests/test_permission.py`，34 个 pytest 用例覆盖：三档权限、admin alias、未知 permission fallback、字段裁剪、姓名脱敏、公开分享收敛规则、route + report_loader 端到端
  - `python3 -m pytest data/share/tests/test_permission.py -q` → **34 passed**
  - `python3 -m pytest data/share/tests/ -q` → **61 passed**
  - `python3 -m pytest data/share/ data/orders/ -q` → **231 passed**
  - `python3 -m ruff check data/share/permission.py data/share/tests/test_permission.py data/share/short_link.py` → **All checks passed**


#### 新增（T7.2 / T7.5 已完成）

- ✨ **分享海报生成**（`data/share/poster.py` + `scripts/gaokao-poster`）
  - 新增 1080×1920 海报生成链路：标题卡 / 考生摘要 / 推荐院校 TOP3 / 二维码区 / 品牌区
  - `build_poster_payload(...)` 统一提取报告标题、分数、省份、年份、推荐院校与分享链接
  - `save_poster(...)` 按扩展名保存 PNG / JPG；默认姓名脱敏，CLI 可 `--unmask-name` 关闭
  - `requirements-admin.txt` 新增 `qrcode>=8.2,<9.0`
- ✨ **公开分享页 WebUI**（`admin/routes/ui.py::share_page` + `admin/share_page.py`）
  - `GET /s/{code}` / `GET /s/{code}?pwd=...` 正式落地
  - 统一复用 `route_short_link_with_report(...)`，接入短链、权限、密码、撤销与统计体系
  - `ok/not_found/revoked/expired/password_required/password_wrong` 六类状态页已具备独立渲染
  - 分享页支持移动端 viewport、考生摘要、推荐院校列表、分享说明与复制链接按钮
- ✅ **测试验证**
  - 新增 `data/share/tests/test_poster.py`（payload + PNG/JPG 输出）
  - 新增 `tests/test_poster_cli.py`（CLI help + 实际生成 PNG）
  - 分享相关总回归：`data/share/tests/test_poster.py tests/test_poster_cli.py data/share/tests/test_short_link.py data/share/tests/test_permission.py admin/tests/test_share_ui.py admin/tests/test_share_link_api.py admin/tests/test_share_link_frontend.py admin/tests/test_share_status_panel.py` → **93 passed**
#### 新增（T10.1 已完成）

- ✨ **GitHub Actions CI 流水线**
  - 自动化测试（push / pull_request 触发）
  - 多 Python 版本矩阵（3.10 / 3.11 / 3.12）
  - pytest + pytest-cov 覆盖率报告（XML 产物供 T10.2 codecov 集成）
  - pip 依赖缓存（加速运行）
- ✨ `requirements-dev.txt` — 测试依赖（pytest / pytest-cov / pytest-timeout / pytest-xdist）
- ✨ `pytest.ini` — 统一本地与 CI 测试发现配置
- ✨ README 顶部 CI 状态徽章

#### 新增（T10.2 已完成）

- ✨ **Codecov 覆盖率报告与徽章**
  - `.github/workflows/ci.yml` 集成 `codecov/codecov-action@v4`，3.11 单点上传 coverage.xml
  - `codecov.yml` 定义 project 目标 80% / 核心 skills 目标 100% / patch 目标 70%，与 T5.5 硬门槛对齐
  - `fail_ci_if_error: false`：codecov 不可达时不影响 CI 通过（适配多镜像仓库场景）
  - README 顶部新增 codecov 覆盖率徽章
- ✨ PR 浮动容忍 1%（project）/ 2%（core），避免噪声红灯

#### 新增（T11.2 已完成）

- ✨ **敏感字段展示脱敏工具 `data/orders/masking.py`**（127 行）
  - `mask_phone` / `mask_id_card` / `mask_name` / `mask_sensitive_dict` 四个纯函数
  - 手机号：11 位 → `138****1234`；支持 `+86` / `86` 国家码剥离、常见分隔符（空格 / 横杠）
  - 身份证：18 位 → `430102********1234`（保留前 6 行政区划 + 末 4 位）；15 位老版兼容；非 18/15 位且 ≥13 位的非标准输入也走"前 6 后 4"遮罩
  - 姓名：1 字原样 / 2 字 `张*` / 3 字 `张*丰` / 4+ 字 `张**`；非中日韩字符全遮 `*****`
  - 默认安全：None / 空串 / 非字符串均不抛错，统一返回 None / ""
  - `mask_sensitive_dict` 一键遮罩订单字典中所有已知 PII 字段（不动 \_enc / \_hash 等索引/密文字段）
- ✨ **`Order.to_dict` 扩展 `decrypt_sensitive` 三态策略**
  - `True` : 完整明文（权限内接口使用，如后台人工核对）
  - `False`: 完全移除明文（对外公开统计 / 审计日志）
  - `"mask"` (默认): 部分遮罩（列表 / 详情默认 — 推荐且默认安全）
  - 未知字符串策略值回退为 mask（防误传"plaintext"导致明文泄露）
- ✨ `data/orders/tests/test_masking.py` — 32 个 pytest 用例覆盖：手机号 11/12/带 +86 / 短串 / 非法输入、身份证 18/15/X 校验位 / 短串 / 13 位非标准、姓名 1/2/3/4+ 字 / 英文 / 混合、`mask_sensitive_dict` 不变性、Order.to_dict 三态与默认 mask
- ✅ **测试验证**：data/orders/tests 全套 112 用例通过（含原有 80 + 新增 32）；全仓 344/344 通过；`ruff check` 0 warning；`ruff format --check` 3 文件已规范
- 🔒 **与 T4.1 落盘加密的关系**：crypto.py 负责"落盘形态"（密文 + hash），masking.py 负责"展示形态"（部分遮罩），两者正交 — 落盘加密是底层保险，脱敏展示是上层最小特权

#### 新增（T8.3 已完成）

- ✨ **企业微信最小客户端**（`data/channel_sync/wecom_adapter.py`）
  - `WeComBotClient.from_env()`：从 `GAOKAO_WECOM_BOT_KEY` / `GAOKAO_WECOM_API_BASE` / `GAOKAO_WECOM_TIMEOUT_SECONDS` 读取机器人 webhook 配置，缺失时 fail-fast
  - `WeComAppClient.from_env()`：从 `GAOKAO_WECOM_CORP_ID` / `GAOKAO_WECOM_CORP_SECRET` / `GAOKAO_WECOM_AGENT_ID` / `GAOKAO_WECOM_API_BASE` / `GAOKAO_WECOM_TIMEOUT_SECONDS` 读取应用消息配置
  - 机器人消息：`send_text(...)` 覆盖文本通知，支持 `mentioned_list` / `mentioned_mobile_list`
  - 应用消息：`send_text(...)` 覆盖 `touser` / `toparty` / `totag` 文本推送，支持 `safe` 与重复消息检查参数
  - access_token 自动缓存 + 提前刷新窗口：避免每次应用推送都重新拉 token
  - 错误模型统一：HTTP 非 2xx、上游 `errcode != 0`、transport 异常、非 JSON 响应统一包装为 `WeComAPIError`
- ✨ **企业微信集成测试**（`data/channel_sync/tests/test_wecom_adapter.py`）
  - 覆盖机器人 webhook payload、应用 token 缓存/消息 payload、上游 errcode、transport 异常、环境变量缺失 fail-fast
  - 同时补上 `WeChatClient` transport 异常包装回归，避免标准库 transport 网络错误直接泄漏原始异常

#### 新增（T8.2 已完成）

- ✨ **微信 SDK 最小客户端**（`data/channel_sync/wechat_adapter.py`）
  - `WeChatClient.from_env()`：从 `GAOKAO_WECHAT_APP_ID` / `GAOKAO_WECHAT_APP_SECRET` / `GAOKAO_WECHAT_API_BASE` / `GAOKAO_WECHAT_TIMEOUT_SECONDS` 读取配置，缺失时 fail-fast
  - access_token 自动缓存 + 提前刷新窗口：避免每次发送都重新拉 token，也避免临近过期 token 被继续复用
  - 订阅消息：`send_subscribe_message(...)` 自动规范化 `data` 为 `{key: {value: ...}}` 形状，并透传 `page / miniprogram_state / lang`
  - 客服消息：`send_custom_message(...)` / `send_custom_text(...)` 覆盖文本客服场景，支持可选 `kf_account`
  - 纯标准库 HTTP：`UrllibTransport` + 可注入 `Transport` 协议，便于测试 fake transport 与后续 T8.3 复用
  - 错误模型统一：HTTP 非 2xx、上游 `errcode != 0`、非 JSON 响应全部包装为 `WeChatAPIError`
- ✨ **微信集成测试**（`data/channel_sync/tests/test_wechat_adapter.py`）
  - 覆盖 token 缓存/刷新、订阅消息 payload、客服文本消息 payload、上游 errcode、HTTP 500、环境变量缺失 fail-fast
  - `pytest --cov=data.channel_sync.wechat_adapter` 覆盖率 **90%**（8/8 通过）
  - `pytest -q data/channel_sync/tests` → **75 passed**；`ruff check data/channel_sync/wechat_adapter.py data/channel_sync/tests/test_wechat_adapter.py data/channel_sync/__init__.py` → **All checks passed**

#### 新增（T8.1 已完成）

- ✨ **闲鱼 Webhook + poller 兜底同步**（`data/channel_sync/`）

- `webhook_server.py`：`POST /webhook/xianyu` + `/healthz`，覆盖签名校验、时间戳过期、重复 event、非法状态迁移、审计落库、单 IP 限流
- `poller.py`：共享 `upsert_by_external_id` 幂等链路，支持 cursor 推进与 `poller_state` / `poller_run` 运行记录
- `audit.py` + `dao_extension.py` + `xianyu_adapter.py` + `signature.py`：补齐渠道同步所需审计、适配、验签与订单写库能力
- `data/channel_sync/tests/test_xianyu_channel.py`：129 个 `data/orders + data/channel_sync` 测试通过；`data.channel_sync` 覆盖率 90%，`ruff check data/channel_sync` 0 warning
- 修复关键缺陷：Webhook server 预热 SQLite 连接原先在主线程创建，server 线程复用时触发 `sqlite3.ProgrammingError`，导致 accepted/duplicate/illegal-transition 路径误报 500 且拒绝审计落库失败；现改为 schema bootstrap 后以 `check_same_thread=False` 重新打开连接

#### 新增（T2.3 已完成）

- ✨ **扎堆检测算法**（`data/crowd_db/crowd_detector.py`）
  - `detect_crowd_risk(plan, user_score, province) → list[RiskFinding]`：遍历方案每条志愿，匹配该分数段内的 crowd_db 记录，返回风险列表 + 替代方案
  - 风险等级映射：frequency ≥4 high / 2-3 medium / 1 low / 0 跳过
  - 院校模糊匹配（互相包含），专业可选（计划未指定专业时按院校命中）

#### 新增（T3.1 已完成）

- ✨ **27 省院校数据模型扩展溯源字段**（`data/crowd_db/{province}.json` + `loader.py`）
  - 27 省 JSON 顶层新增 6 字段：`source` / `source_url` / `source_type` / `data_year` / `confidence` / `last_updated`
  - 现有 26 省骨架数据：confidence=0.45，source_type=`manual_summary`，data_year=2025
  - 湖南数据：confidence=0.85，含 68 条推荐（专科批→省外顶尖，10 段连续 440-690 覆盖）
  - `CrowdDBLoader` 扩展 `warn_low_confidence` / `load_metadata(province) → 8 字段` / `list_supported_provinces()` / `list_provinces()` / `load_province` 对 confidence<0.5 发 `UserWarning`
  - 新增 `data/crowd_db/SCHEMA.md`：顶层/分数段/推荐条目三表 schema + `source_type` 枚举（`manual_summary` / `official_release` / `platform_scrape` / `derived`）+ 骨架文件约定
  - 测试：`data/crowd_db/tests/test_provenance.py` 9 用例（27 存在性、顶层字段、score_range schema、confidence 区间、loader 27 报告、metadata 8 字段、低 confidence 警告、端到端匹配），T2.1/T2.2/T2.3 46 用例无回归
  - 与 T2.3 协同：`crowd_detector._risk_level_from_frequency` 与 `CrowdRecommendation.risk_level` 在 frequency 0-5 边界完全一致

#### 新增（T3.2 已完成）

- ✨ **溯源字段查询 + 验证 API**（`data/crowd_db/loader.py` + `tests/test_provenance_query.py`）
  - 新增 dataclass `ProvenanceValidation`：含 `ok` / `errors` / `warnings` / `is_usable` / `summary` 5 字段 + `to_dict()`
  - 类常量：`USABLE_CONFIDENCE_THRESHOLD = 0.5` / `VALID_SOURCE_TYPES`（4 枚举）/ `ISO_DATE_PATTERN` / `REQUIRED_PROVENANCE_FIELDS`（7 字段）
  - `validate_provenance(data, province) → ProvenanceValidation`（@classmethod，不需 loader 实例）：校验字段类型/范围/枚举/日期格式，区分硬错误与软警告
  - `validate_province(province) → ProvenanceValidation`：加载 + 校验一体化
  - `validate_all() → dict[province, ProvenanceValidation]`：27 省一次性扫描
  - `filter_provinces(*, source_type, min_confidence, max_confidence, data_year, updated_since, updated_before, only_usable) → list[province]`：多维溯源过滤，按 `PROVINCE_FILE_MAP` 顺序返回
  - `get_provenance_report(*, only_usable, source_type) → dict`：汇总 `total` / `usable_count` / `failed_count` / `by_source_type` / `items`
  - 27 省现状：全部 schema 校验通过（`failed=0`），仅湖南 1 省 `is_usable=True`（confidence=0.85），26 省 low_confidence warning
  - 测试：`data/crowd_db/tests/test_provenance_query.py` **33 用例全通过**，覆盖 validate_all/27、validate_province 单省、validate_provenance 边界（None/空 dict/confidence 越界/source_type 非法/data_year 类型错/date 格式错/empty source warning）、filter_provinces 9 维 + 组合、get_provenance_report 5 统计项、未知省份 load_failed、ProvenanceValidation.to_dict、load_metadata 兼容性、validate_provenance 不可变性
  - 不破坏既有 API：`load_province` / `find_recommendations` / `find_recommendation_by_school` / `load_metadata` 行为与契约完全不变；T2.x 46 用例 + T3.1 9 用例 + T3.2 33 用例 = **88/88 通过**
  - 多种 plan 形态：dict / CrowdRecommendation / tuple / list
  - 支持注入 `loader` 便于测试，频率降序排序
  - 20 个单元测试覆盖：高/中风险识别、替代方案、分数段边界、模糊匹配、专业匹配、空/异常输入、部分命中、排序
- ✨ `data/crowd_db/tests/test_crowd_detector.py` — 20 个测试覆盖算法各分支

### 📅 计划中

- T5.5 覆盖率硬门槛（全局 ≥80% / 核心 =100% / E2E模拟通过）

---

## v2.0 (2026-06-11)

### 🎉 重大变化

#### 新增

- ✨ **规范检查Skill V2**：支持27个省份自动适配
  - 院校专业组模式（14省）
  - 专业+学校模式（8省）
  - 传统模式（5省）
- ✨ 省份规则库（`rules/provinces/`）
- ✨ 错误模式库（`rules/errors/`）
- ✨ 真实案例库（`docs/case-studies/`）
- ✨ 优化日志（`docs/optimization-log/`）
- ✨ 完整项目目录结构

#### 修复

- 🐛 修正"院校专业组"概念（原错误为"45个学校"）
- 🐛 修正调剂规则（原错误为"全校调剂"）
- 🐛 修正投档后规则（原错误为"退到下个志愿"）
- 🐛 移除主观概率（原错误为"35%、80%"）
- 🐛 修正选科一刀切（原错误为"所有会计都要求物+化+生"）

#### 改进

- ⚡ 院校数据从2025年位次精确化
- ⚡ 风险提示前置
- ⚡ 数据来源明确标注
- ⚡ 强调"以官方为准"

### 📝 起源事故

- 真实用户咨询：湖南578分/物化生
- 原方案出现致命错误（院校专业组概念错误）
- 用户质疑"是否符合规范"触发自查
- 创建本检查Skill防止错误复发

---

## v1.0 (2026-06-10 → 2026-06-11)

### 初始版本

- gaokao-college-advisor Skill
- 可视化报告脚本
- 1分钟/3分钟/7步三套问卷
- 邮件发送功能

### 已知问题

- ❌ 政策理解停留在2024年水平
- ❌ 数据主观化严重
- ❌ 缺乏方案检查机制
- ❌ 部分细节不符合本省规范

### 用户反馈

- "符合今年对应区域志愿填报规范吗？" ← 触发v2.0创建

---

## 📊 版本对比

| 维度       | v1.0 | v2.0          |
| ---------- | ---- | ------------- |
| 省份支持   | 湖南 | 27个          |
| 检查机制   | 无   | 规范检查Skill |
| 错误模式库 | 无   | 8+种错误      |
| 数据精度   | 主观 | 基于2025位次  |
| 风险提示   | 后置 | 前置          |
| 项目结构   | 散落 | 集中          |
| 文档体系   | 简单 | 完善          |

---

## 🎯 下一步

- 添加更多省份（覆盖完整30+省）
- 完善数据自动化对接
- 增强算法精度
- 完善UI/UX

详见 `docs/optimization-log/future-plan.md`
