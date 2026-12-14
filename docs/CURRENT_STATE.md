# CURRENT_STATE

最后更新: 2026-12-14
当前 HEAD: 以 `git rev-parse HEAD` 为准（2026-12-14 专业数据一致性整改基线；此前 2026-12-11 第五轮学科评估接入 `a57103a1` + 前端面板 `53b7e495`；2026-12-02 修复基线 `271be481`）

状态词（2026-12-14 专业数据域实测；全量门禁以 CI 最后一次运行为准）: `majors_catalog 测试 57 passed / sprint3 API 契约 13 passed / majors evidence gate PASS / docs gate GREEN`。全仓状态词仍见 2026-12-02 条目（`pytest 1504 passed / admin/tests 250 passed / vitest 357 passed / tsc 0 error / ruff 0 / mypy 0 / build exit 0 / Playwright E2E 4 浏览器 120 passed + 4 skipped`）。线上真实 acceptance 待执行。

2026-12-14 专业数据一致性整改（当前真相）:

- **代码变更映射落地**：新增 `data/majors_catalog/mappings/legacy_major_codes.json`，
  登记 2026 版目录的 14 项代码变更（6 项 K/T 标注 + 8 项迁入交叉学科），作为旧码↔新码
  查询的唯一真相源，与 `changes/2024-2026.md` §6/§7 逐条对齐。
- **孤儿 rankings 修复**：`rankings/2026/` 6 个文件原挂 2026 目录已不存在的旧码
  （`081403`/`101101`/`101102T`/`101011T`/`101012T`/`101013T`），已迁到新码并补
  `legacy_major_code`；2026 年 rankings 目录外代码归零。2024/2025 保留旧码（当年口径）。
- **loader/API 双向回退**：`MajorsCatalogLoader.lookup()` 支持旧码解析；
  `sprint3_api._resolve_catalog_file()` 让 rankings / rankings_nseac / employment /
  employment_official 四端点支持「新码查旧年」与「旧码查新年」，此前均 404。
- **门禁补强**：`test_rankings_coverage.py` 改为按数据年度对应目录口径校验，新增
  「无目录外代码」「改码专业必须带 legacy_major_code」两项；新增
  `test_legacy_code_aliases.py`（8 项）；API 契约补 rankings 双向回退用例。
- **文档勘误**：「13 门类 / 92 专业类」→ **93 专业类**（实际统计 93，
  见 METADATA / SCHEMA / 真相源文档 / changes 台账 / CHANGELOG v2.1.18）。
- **仍存缺口（诚实）**：2026 新增 38 专业无 rankings/employment 数据；
  `rankings` 2026 覆盖 783/883（692 官方抓取 + 91 同学科补齐），缺 100 个均有据；
  2026 新增 38 专业中仅 7 个有投档分。

2026-12-14 排名覆盖整改（当前真相）:

- **补齐 91 个老专业**：`rankings/2026/` 692 → 783 份。补齐方式为复用同 discipline_code
  的既有官方文件（软科 BCSR 按一级学科排名，同专业类下多专业共用同一榜单），
  脚本 `scripts/backfill_rankings_by_discipline.py`；补出的文件带 `backfilled_from`
  + `mapping_confidence`，榜单内容与 provenance 完全继承原官方文件，未新增或改动任何排名数据。
- **硬性拒绝造假**：`backfill_rankings_by_discipline.py` 拒绝补齐 2025/2026 新增专业
  （官方榜单未发布），门禁 `test_new_majors_never_have_rankings` 与
  `test_backfill_rankings.py`（6 项）双重保护。
- **修正"692/692 全覆盖"表述**：该说法仅指 2024 版 692 专业基准集，不是 2026 目录
  883 全覆盖。真实口径：软科 BCSR 研究生一级学科 80 个学科有榜，同一学科下多个本科专业
  共享同一份榜单（如 0202 应用经济学 → 13 个专业），783 份 ≠ 783 个独立专业排名。
  2026 仍缺 100 个 = 67 新增（未发榜）+ 22 公安学类 + 11 公安技术类 + 12 交叉学科类。
- **修复 `fetch_bcsr_rankings.py` 硬编码**：`NATIONAL_FILE` 原固定指向 `national/2024.json`，
  下一轮刷新会继续按 692 老口径生成、永远覆盖不到 2026 新增专业。现改为
  `--national` 参数，默认 `latest.json`（当前真相源），可显式传 `2024.json` 复现历史口径。
- **验证**：majors_catalog 59 passed（+2 新门禁）/ `test_backfill_rankings.py` 6 passed /
  evidence gate PASS（official_release 2937，较整改前 +91）/ 真实 HTTP 抽查补齐专业 200、
  新增专业 404。

2026-12-14 双源覆盖核实（当前真相）:

- **金平果 423 份无漏采**：120+ 页索引、3561 条链接实为 2018-2026 九年累计；
  2026 年唯一专业名 416 个，库内 423（差 7 为勘探期 56 个请求失败的误报），
  **勘探有库内无 = 0**。旧脚本 `--pages` 默认 30 已够覆盖 2026，但已改为
  自动探测末页（`--pages 0`）以防未来年份增多后漏采。
- **双源并集 788 / 883**：软科 783 ∪ 金平果 423（重叠 418）。
- **双缺 95 个构成（逐条核实，非采集遗漏）**：
  · 67 个 2025/2026 新增 —— 软科与金平果 2026 年均未发榜
  · 25 个公安类小众专业 —— 金平果对这批**最新只到 2024 年**（禁毒学/公安情报学/
    公安管理学/涉外警务/公安视听技术等逐条核实只有 2018-2024 条目），
    2025/2026 停更，不能当 2026 数据用
  · 3 个交叉学科类（未来机器人/交叉工程/医工学）—— 两源均无榜
- **C 方案（补公安类）可行性 = 待重测**：校友会 cuaa.net 在 2026-12-14 探测时
  曾不可达（DNS → 120.76.245.204，80/443 无响应，直连与代理均超时），
  但同日稍后恢复，已借此完成现有 5 个公安专业数据的完整溯源核对（见下条）。
  对 25 个停更小众专业是否覆盖，仍待验证。

2026-12-14 周度数据巡检机制（当前真相）:

- **新增 `scripts/weekly_data_refresh.py`**：周度探测 + 覆盖统计 + 门禁编排。
  - 探测 4 个源是否发布新版：软科（URL 年份探测 404/200）、金平果（索引页年份正则）、
    学职平台（可达性）、教育部（可达性 + 4 月窗口提示）
  - 统计双源覆盖（软科 ∪ 金平果），检测目录外代码与口径漂移
  - 编排 3 道门禁：majors evidence / docs consistency / majors_catalog tests
  - `--apply` 仅在探测到**确有新版**时才调用抓取脚本，避免瞎抓写坏数据
  - 退出码 0/1/2 区分正常 / 有异常 / 无法巡检
- **为什么不每周全量重抓**：所有源都是年度发布节奏（教育部 4 月 / 软科 10 月 /
  校友会 4 月 / 金平果年度 / 学职平台每校每年 5 月前）。52 周里约 50 周数据零变化，
  全量重抓纯耗带宽且反复覆盖会因源站改版把好数据写坏。周度价值在「早发现新版」+
  「早发现漂移」，不在「重抓」。
- **定时**：Hermes cronjob `gaokao-weekly-data-refresh`，每周一 09:00，
  带 catch_up（关机错过会在开机后补跑一次），结果推送本会话。
- **验证**：`tests/test_weekly_data_refresh.py` 16 项（探测逻辑打桩、覆盖统计自洽、
  门禁退出码不被吞、argv 拆参正确、fetcher 指向真实脚本）；
  实跑 `weekly_data_refresh.py` 输出「无异常」，
  覆盖口径 883 / 软科 783 ∪ 金平果 423（重叠 418）= 788，缺 95。

2026-12-14 校友会 5 专业排名溯源核对（当前真相）:

- **工具**：`scripts/verify_alumni_rankings.py`（`--offline` 无网络 / `--online` 抓页）
  + 门禁 `data/majors_catalog/tests/test_alumni_rankings.py`（14 项）。
- **离线一致性：0 问题**（重复学校 / 非法档位 / 伪造分数 / rank 单调 / 跳号 /
  track 声明 / 跨年 track 集合一致 全部通过）。
- **在线逐条溯源：12/15 份表格逐行完全吻合，共 345 行**
  （档次、名次、学校、星级四项全中）：
  · 2024：治安学 31、侦查学 32、边防管理 5
  · 2025：治安学 34、侦查学 35、边防管理 5、刑事科学技术 29、消防工程 19
  · 2026：治安学 36、侦查学 38、边防管理 6、刑事科学技术 29
- **3 份证据链仅部分可核（已知缺口，不得宣称已完整核验）**：
  `2024/083101K`、`2024/083102K`（共用 id=13254）、`2026/083102K`（id=23962）
  的 URL 指向「XX类专业排名」概览页 —— 该页无榜单表格、只列各专业榜首，
  只能核对榜首学校。完整名单需替换为专业专属页 URL（2026 年未找到专属页，
  该年似已改为只发概览页）。
- **待人工确认**：030603K 边防管理研究型榜首 2026 由中国人民警察大学变为
  甘肃政法大学。已核对发布页确认数据无误，属真实排名变动。


2026-12-11 第五轮学科评估接入（历史）:

- `data/majors_catalog/discipline_eval_5th/`：685 条（101 学科 / 160 校），
  每条带等级原话 + 推测等级 + 出处 URL，`evidence_level=seed_estimated`
  （教育部官方不公开第五轮，全部为各校官方渠道自宣汇总），仅供参考不作录取依据。
- API：`GET /api/data-query/disciplines`、`GET /api/data-query/disciplines/{discipline}/evaluation`。
- 与 `rankings/*_moe.json`（本科专业维度 82 份）口径不同，**独立存放不混排**。
- 前端 `DisciplineEvalPanel` 已挂到数据查询页，含"官方不公开"强免责警示。


验证命令（可复跑）:
```bash
.venv/bin/python -m pytest -q
pnpm --filter @gaokao/web typecheck && pnpm --filter @gaokao/web lint && pnpm --filter @gaokao/web test
pnpm --filter @gaokao/web build
.venv/bin/python -m ruff check . --exclude .venv,.worktrees,tools/diag
.venv/bin/python -m mypy . --explicit-package-bases --exclude tools/diag
pnpm audit --prod --audit-level=high --ignore GHSA-mrhx-c7xc-m3w5
```

## 已知风险与边界（2026-12-02）

- **限流是进程内字典**：登录 5 次/300s（用户名+IP）+ 20 次/IP，重启清零，多 worker/多实例时配额翻倍。当前 Docker 单进程配置可接受；扩多实例前必须改共享存储（Redis）。
- **CSP 仍允许 `unsafe-inline`**：旧服务端后台的内联脚本依赖它，Swagger 也需要。管理员 token 已不再写 localStorage/URL（见下方安全项），但 CSP 收紧需先给旧页面加 nonce，列入后续迭代。
- **zod 3.x 一处高危豁免**：GHSA-mrhx-c7xc-m3w5（超大集合校验内存耗尽），修复需升 zod 4.x。但 `@zodios/core@10.9.6` peer 仅支持 zod 3.x，升级需重构 `api-client.ts`（26 处调用），列入后续迭代。生产门禁已显式豁免并记录。
- **dev 工具链漏洞**：`@lhci/cli>lighthouse>extract-zip/body-parser`、`vite`、`@lhci/cli>ws` 等共 5 high，均在 devDependencies，不影响生产产物；审计门禁只卡 dev critical。
- **双后台 UI 待产品决策**：`/admin/login`、`/dashboard`、`/admin/orders/new` 仍由 FastAPI 服务端 HTML 页占用，React 后台在相同路径不可达；README 当前声明保留旧后台，两套 token 存储并存。收敛前需明确保留哪套，不要静默删除有完整测试覆盖的旧页面。
- **Portal token**：jti 吊销表与验证时检查已实现（迁移 4 `add_portal_token_revocations`）；TTL 仍为 30 天，token 出现在 URL path 但已在日志层脱敏（`sanitize_path`）。缩短 TTL 会影响已发出 token，需产品决策。

## 本轮安全改进（2026-12-02）

- 管理员 token 不再写入 localStorage，也不再通过 URL query 传递（`admin/routes/ui.py`）。
- portal token 在 access log / business error log / rate limit log 中统一脱敏（`admin/logging_utils.sanitize_path`），附回归测试。


2026-12-01 就业评价维度与薪资分位（当前真相）:

- **薪酬复核结论**：穷举学职平台详情页内嵌 JSON 键，确认 `byfzVo.salaryImgVo` 仍只有
  `imgId` / `statsByXk` / `showColorDesc`，无结构化薪酬数值；维持"不 OCR、不伪造"结论。
  仅记录 `salary_index_scope`（本专业 203 / 专业类 310）作为口径标记。
- **新增官方评价维度**：`scripts/enrich_employment_ratings.py` 从 `basicVo` 抽取
  `official.rating`（就业 / 综合 / 教学质量 / 办学条件，各含 1-5 分与样本量），
  770 份带字段、515 份有有效样本；前端明确标注"学生评价，非就业率"。
- **薪资分位展示**：估算区显示 P25/P50/P75/P90（来自既有 194 份 `seed_estimated`），
  与估算警示同时出现，不与官方区混排。
- **历史错挂修正**：`employment/2024/080807T.json`（实为智慧海洋技术）更正为
  `081905T.json`，与国家目录一致；`080807T` 保留昨日补入的工业智能官方数据。
- **验证**：专业数据 45 项、就业契约 13 项、前端 6 项测试全绿；tsc 0 error；
  证据门禁 PASS；报告 `reports/EMPLOYMENT_SALARY_REFINEMENT_2026-12-01.md`。

2026-11-30 就业信息完善（历史）:

- **补 1 份真实官方数据**：对 117 个无官方就业数据的专业逐一复核，其中 28 个在学职平台
  目录有条目，重试后仅 `080807T` 工业智能有实质数据（满意度 6 样本、14 条从业方向，
  `direction_scope=自动化类` 表示从业方向为专业类兜底），写入后官方就业文件 **770 份**
  （覆盖 2026 目录 767/883，86.9%）。其余 116 个专业平台确实无数据，保持留空不编造。
- **低样本置信度提示**：前端详情面板对 `sample_count < 30` 的官方满意度显示醒目提示
  （中英双语），大样本不显示；数据层测试强制满意度记录必须携带可核验的样本量。
- **可复现性**：学职平台目录抓取结果版本化为
  `data/majors_catalog/cache/xz_catalog_2026-10-15.json`（1,778 条），不再依赖被
  .gitignore 忽略的原始缓存。
- **验证**：专业数据 44 项测试全绿、证据门禁 PASS（official_release 2,846）、
  前端 5 项测试全绿、tsc 0 error。详见 `reports/EMPLOYMENT_REFINEMENT_2026-11-30.md`。

2026-11-29 专业排名与就业信息扩展（历史）:

- **就业官方维度大幅扩展**：`scripts/fetch_xz_speciality.py` 增加 `--names-from`，
  从学职平台（教育部学生服务与素质发展中心/学信网）批量抓取，`employment_official/2024/`
  由 194 份扩展到 **769 份 `official_release`**（覆盖 2026 目录 766/883，86.8%）；
  706 份有就业满意度、624 份有从业方向、669 份有升学专业。
- **证据工程闭环**：新增 `scripts/normalize_employment_official.py` 统一补 `verified_by`
  （640 份）并移除 28 份无实质数据的空文件；`check_majors_evidence.py` 与
  `test_evidence_provenance` 的 KINDS 纳入 `employment_official`。
- **API/前端修复“仅官方数据”分支**：此前就业端点以 `employment/` 估算文件存在为前提，
  只扩官方会 404；现改为估算区全空、顶层 provenance 为空、证据仅在 `official.provenance`；
  同时补齐 `salary_p90/unemployment_rate/top_cities` 等既有契约丢字段。
- **新增金平果本科专业排名旁路**：`scripts/fetch_nseac_rankings.py` 抓取中国科教评价网
  2026 版分专业竞争力榜单 423 份，写入 `rankings_nseac/2026/`。本科专业口径，与软科
  BCSR 学科口径不同，**独立存放、不混排**；只公布等级不公布分数（`score=null`）。
  API 通过 `alternate_rankings/alternate_source` 透出，前端详情页分块展示。
- **软科 BCMR 未采用（诚实边界）**：页面 Payload 仅含报告元数据，排名本体走需授权的
  `/api/v2010/*`（实测 401），无法无授权批量抓取，故未写入任何数据。
- 新增门禁：`test_employment_coverage.py`（5 项）、`test_nseac_rankings.py`（5 项）、
  `test_rankings/employment` 仅官方分支契约；相关 65 项测试全绿。

2026-11-28 国家级专业目录更新到 2026 版（历史）:

- **目录升级**：`national/latest.json` 与新增的 `national/2026.json` 由教育部官方 PDF
  （2026 年 4 月发布）重建，**883 专业 / 13 门类 / 93 专业类**；2024 版 692 专业快照保留。
- **可复现脚本**：`scripts/update_national_catalog.py` 下载 2024/2025/2026 官方 PDF、
  pdftotext 解析、继承旧增强字段，`--apply` 才写盘（默认 dry-run）。
- **年度增量**：2025 目录 845（较 2024 官方 816 增 29 种），2026 目录 883（净增 38 种），
  与教育部公布数字一致。2026 新增「交叉学科」门类，15 种专业中 11 种由原工学/医学迁入
  （代码 `083xxx`/`1010xx` → `1400xx`，`notes` 保留 `原专业代码`）。
- **数据质量修复**：旧 latest 有 25 条 `name` 为空（学位注释行解析错误），已按官方 PDF 修复；
  `year_added` 从 2024 官方 PDF「增设年度」列提取 309 条真实年份，不再统一为 1998。
- **缺口（诚实）**：2026 新增 38 专业无 scores/rankings/employment 衍生数据，留空不编造；
  排名覆盖测试仍以 2024 快照 692 为基准。`data/majors_catalog/tests/test_national_catalog.py`
  新增 10 项门禁防回退。

2026-11-27 专业排名数据补齐（历史）:

- **新增 2025/2026 软科 BCSR 官方榜单**：`fetch_bcsr_rankings.py` 支持 `--year`，
  两年各抓取 81 个学科、写盘 687 份/年，失败 0；`source_url` 指向对应年度学科页。
- **补齐 5 个公安类专业排名**：公安学/公安技术类在软科映射表为 `confidence=none`，
  原 3 专业无文件、2 专业为编造分数的 `seed_estimated` 占位；现用校友会公开发布的
  2024/2025/2026 专业排名（研究型/应用型分榜，`track` 标记，`score=null`）替换，
  共 15 份，`evidence_level=official_release` + 发布页 URL。
- **覆盖度（2026-11-27 历史快照，已被 2026-12-14 取代）**：2024/2025/2026 主文件均 692/692 专业全覆盖
  〔**注：该「全覆盖」仅指 2024 版 692 专业基准集，并非 2026 目录 883 全覆盖；
  2026-12-14 已补至 783/883，缺口 100 个均有据，详见文档顶部〕；2024 另有 82 份 `_moe`
  第五轮存档（`seed_estimated`）。证据门禁 PASS；专业数据测试 41 passed。
- **契约修复**：`rankings` API 不再丢弃 `ranking_system / discipline_code /
  prev_rank / track / star`，`source` 对官方 BCSR 不再退化为空串；前端 Zod 与
  详情页同步透出榜单类型。
- 新增 `data/majors_catalog/tests/test_rankings_coverage.py` 防复制旧年份、防编造分数。

2026-10-19 Review 全量验证与缺口收口（历史）:

- **100-case smoke e2e 404 根因查明并修复**：根因是 100-case 脚本断言的是**已废弃的 legacy 后端渲染 HTML 流**（`3c6d17a` 已迁移为 React SPA + JSON API）。实测证实：`GET /review/start` 现返回 SPA index.html 壳（`content-type:text/html` + `accept-ranges:bytes`，中文内容由 JS 异步渲染，HTML grep 取不到）；`GET /portal/{token}/status|info|payment/success` 全是 SPA fallback（1730 bytes index.html），非真实后端路由（仅 `web_public/portal.py` 有 POST `/info`、`/attachments`、`/deletion-request`）。React `PortalPage` 实际只调用 `GET /api/portal/{token}/full-plan` + `/cwb`（真实 JSON 路由，401 token 校验非 fallback）。已将脚本后段断言同步为当前 JSON 契约（实测确认 `/api/portal/{token}/full-plan`、`/cwb` 为真实 JSON），并消除 `st==200` 虚假阳性断言。**修复后 smoke 全绿：`review_start_pass=12/12`（原 0/12）、`fullchain_pass=9/9`（原 0/9）、`full_plan_pass=9/9`（原 0/9）、`cwb_pass=9/9`（原 0/9）、`contract_boundary_pass=3/3`、EXIT=0**。
- **T0-5 `.nvmrc` 已建**：CI 固定 node 20（`web-ci.yml:23 node-version: '20'`），本地 v26 不一致；已建 `.nvmrc=20` 对齐。
- **H5 pnpm audit 88→12（critical 6→0）**：原 6 critical / 51 high / 29 moderate 全部来自 **dev-only 工具链**（`@lhci/cli`、`openapi-zod-client`、`vitest`、`vite` 等传递依赖），生产依赖 22 个中仅 react-router 涉及 1 条。已通过**根 workspace `pnpm.overrides`**（子包 overrides 不生效，已实测验证）强制提升 15 个根因传递包到修复版 + 升级 dev 依赖（vitest 3.x、@lhci/cli 0.15.1 等）。剩余 12 个（1 low / 8 moderate / 3 high）为**上游无补丁**：vite 5.4.21（Windows 专有 `server.fs.deny` 绕过，生产跑 Linux 不受影响）、extract-zip 2.0.1（@lhci/cli 传递依赖，2.0.1 已是最新版）、react-router 7.18.1→7.18.4 已 override。前端门禁（tsc/vitest/vite build）升级后仍全绿。
- **GOV-1 `short_links.db-shm/-wal` 清零**：`checkpoint busy=0`（无并发连接），wal/shm 已消除。
- 仍保留缺口（诚实，非缺陷）：**GOV-2 规则证据 297 份 overdue**（`ok=False`，需逐份真实官方来源核验，不得批量改日期凑绿）；**T0-2 业务 `/api/*` 鉴权口径**（待产品拍板 A/B）；**线上真实 acceptance 待执行**。

2026-10-15 majors 证据化落地（当前真相）:

- **P1 rankings 官方化**：软科 BCSR 94 学科 687 份升 `official_release`；第五轮 84 份保留 `seed_estimated` + 强警示；K/T 代码漂移清除 + 目录外隔离。
- **P2 employment 路径 C**：194 份保持 `seed_estimated` + 统一估算警示；多源交叉验证量化偏差（计算机类 +11.6pp），判定不得作为精确值展示。
- **employment 官方维度接入（2026-10-15 决策 A）**：用户暂不采购麦可思，改用官方免费源学职平台「专业洞察」（教育部学生服务与素质发展中心/学信网）引入可结构化维度。新增 `scripts/fetch_xz_speciality.py` + `data/majors_catalog/employment_official/2024/`（**194/194** 专业，全部 `official_release`）。**专业身份按名称匹配**（代码漂移修正：学职目录存在年际代码漂移，原按代码匹配曾致 35 份数据错挂，已改名称优先并加门禁 `test_official_files_are_identity_consistent`）。**双证据严格分离**：估算 `metrics` 仍 `seed_estimated` + 强警示，官方维度走独立 `official` 字段与独立区块/徽标，未改动任何 evidence_level 凑绿。官方口径诚实边界：满意度为 1-5 分制评分（非就业率）；薪酬指数/升学指数/就业省份为服务端 PNG 无结构化数值，未采集（OCR 方案已评估否决，见 `docs/majors/EMPLOYMENT_CHART_OCR_ASSESSMENT.md`）；官方不公布专业级直接就业率与薪资绝对值，故官方区不含这两项。
- **P3 前端来源徽标**：`ProvenanceBadge.tsx` 三级视觉分级（emerald/blue/amber + `data-evidence-level`），`MajorsPage` 详情接线；真实浏览器视觉验收通过（dev-only `/__preview/provenance` 隔离预览，chrome 实测三级徽标可见 + 颜色分级 + live 真实后端数据；生产构建 DCE 不泄漏 dev 路由）。
- **证据分布（2026-10-15 实测，已被 2026-11-27 补齐更新）**：`scores` 2450 = official_derived；`rankings` 687 = official_release / 82 = seed_estimated；`employment` 194 = seed_estimated；`employment_official` 194 = official_release。当前值见本节顶部 2026-11-27 条目。
- 前端测试环境根因修复：Node ≥22 内置 `localStorage` 遮蔽 jsdom → 新增 `apps/web/src/test/polyfills.ts`；另修 jsdom/undici AbortSignal 跨 realm 不匹配（vitest#8374）。
- 计划完成判定回填：`docs/plans/2026-10-15-majors-evidence-upgrade-plan.md` §6 全 [x]。

2026-10-15 数据现状（历史，**已被 2026-12-14 覆盖度整改取代**，见文档顶部）:

- 全国专业目录 692/692（增强信息全覆盖）〔按 2024 版口径；2026 版已 883 专业〕；院校专业映射 3,440 所；官方投档数据 18 省 / 161,297 条；专业分数 2,450；专业排行 2024：774 份（687 软科 + 82 第五轮 + 5 校友会）/ 2025、2026：各 692 份（687 软科 + 5 校友会）〔**2026 已补至 783 份，见顶部**〕；专业就业 194（seed_estimated）+ 194 官方维度（official_release）。
- **证据化分层（2026-11-27 实测，历史）**：`scores` 2,450 份全部 `official_derived`（源自 `data/enrollment/` 官方投档）；`rankings` 三年主文件 692/692 全覆盖〔**该「全覆盖」表述已被推翻：软科为一级学科口径，80 学科有榜，同专业类下多专业共享同一榜单；2026 补至 783/883，缺口 100 个均有据**〕，`official_release` 692 份/年（687 软科 + 5 校友会），2024 另有 82 份 `seed_estimated` 第五轮存档；`employment` 194 `seed_estimated`（麦可思估算，带统一警示）；`employment_official` 194 `official_release`（学职平台）。下一步（需商务决策）：employment 估算升级为官方/商业数据源。
- Review 收口剩余未闭环（不得计入完成）：T0-2 业务 `/api/*` 鉴权口径（待产品拍板 A/B）、T0-5 Node 24 兼容（`.nvmrc` 未建）、H5 前端 `pnpm audit`（实测 6 critical / 51 high，web-ci 该步上线即红）、GOV-1 残留（`short_links.db-shm/-wal`）、EXT B1–B11 线上验收。
- 规则证据数据债（GOV-2 硬失败下的真实状态）：`gaokao-cli rules verify` → `ok=False`，`overdue_evidence_rule_count=297`。续期必须逐份真实核验官方来源后更新，不得批量改日期凑绿。

2026-10-14 Review 收口（当前真相）:

- 本轮按 `docs/plans/2026-10-13-review-closure-plan.md` 收口 review 遗留项：Wave 0（T0-1/T0-3/T0-4/T0-6）、Wave 1（T1-* 门禁）、Wave 2（T2-1 前端 6 项、T2-6 残留清理、webhook 并发用例段错误修复）已提交。
- 后端：`GAOKAO_SKIP_INSTALL=1 bash scripts/dev-verify.sh` exit=0（pytest + coverage + ruff + mypy 全绿）；business main chain smoke 为门禁显式 non-blocking（`dev-verify.sh:122`），因公开页删除而 `review_start_pass=0/12`，待按新前端路由重写。
- 前端：`tsc --noEmit` / `eslint` / `vite build` 全绿；`vitest` **342 passed（86 files）**，coverage Stmt 84.63% / Branch 80.58%。
- 文档一致性门禁新增 `scripts/check_docs_consistency.py`（视觉验收证据、legal 页路由、crowd_db 省数、CURRENT_STATE/CHANGELOG 新鲜度），并修正 DOC-1 五处矛盾至 current truth。

2026-09-20 复核（历史）:

- 关键架构变更（2026-07-08, `3c6d17a`）：后端渲染的公开 HTML 前端已整体删除；`/`、`/pricing`、`/checkout/*`、`/privacy`、`/service-terms`、`/portal/*`、`/pay/*` 等 GET 页面现返回 404。FastAPI 仍保留：`/health`、`/docs`、`/openapi.json`、`/api/*`、后台 `/admin/login`、`/admin/*`、`/dashboard`，以及公开分享页 `GET /s/{code}`（无效 code 才 404）。
- 用户端前端真相：`apps/web`（React/Vite）。本地 Gitea 占用 3000 时建议跑 `127.0.0.1:3001`。详见 `docs/LEGACY_BACKEND_FRONTEND_REMOVAL_2026-07-08.md`。
- 后端：`GAOKAO_SKIP_INSTALL=1 bash scripts/dev-verify.sh` exit=0（pytest + coverage + ruff + mypy 全绿）。
- 规则真相源：`rules/_truth/**` 的 `last_verified_at` 已续期到 2026-09-20；新鲜度窗口新增环境变量 `GAOKAO_RULE_MAX_AGE_DAYS`（默认 90）；`RuleLoader.build_status()` 支持 `today` 注入；迁移脚本改为写入生成当日，避免基线生成即过期。
- crowd_db 双轴口径（2026-09-22，C4 方案 C）：`quality_level`（统计丰富度，31 省仍 high）与 `verification_level`（官方核验：以结构化 `official_evidence` 为准；D2/D3 后 31 省均 `cross_checked`，推荐项无法官方化）正交；`high` 标签改为「A级（数据充分）」，未达 `official` 前**不得**称"高置信"。D1 试点发现部分省 score URL 指向 163/gk100 等聚合站，详见 D 计划。补数据计划见 `docs/plans/2026-09-22-crowd-db-official-verification-backfill-plan.md`。
- 前端：`pnpm typecheck` / `lint` / `test`（329 passed）/ `build` 全绿；Playwright 默认 E2E 全 4 项目（chromium/webkit/firefox/mobile-chrome）`120 passed / 4 skipped / 0 failed`（webkit 依赖已由 apt 补齐：`libgstreamer-plugins-bad1.0-0` / `libflite1` / `libavif16` / `libwoff1`）。
- 已知失效门禁（2026-09-21 实测）：
  - `apps/web/e2e/real-backend-smoke.spec.ts` 断言陈旧（期望后端旧页面 `<h1>高考志愿…>`，实际 `apps/web` 渲染“升学助手”），`GAOKAO_E2E_REAL_BACKEND=1` 下必失败；默认被 `test.skip` 跳过，CI 不拦截。
  - `scripts/score_range_fullchain_100_e2e.py`（dev-verify 内 business main chain smoke）因 7/8 删除公开页而 `review_start_pass=0/12`，被标记 non-blocking。
  - 两者都需按新前端路由重写或退役。
- 第二轮 Review（2026-09-21，报告 `reports/REVIEW_REPORT_2026-09-21_COMPREHENSIVE_E2E_AND_PRODUCTION_READINESS.md`）新增 **Critical 2 项**（`audit run` 对 山西/内蒙古/陕西/宁夏 抛 KeyError 崩溃且 rules 27 省 ≠ crowd_db 31 省；`data/share/tests` 74 个测试因自研断言器不 raise 而 fail-open）与多项 High（core=100% 取巧、crowd_db high 标签无官方来源校验、LLM 覆盖门禁假阴性、`/api/*` 业务接口无鉴权、前端 401 无全局处理/登出不清 QueryCache）。
- P0 修复回写（2026-09-22，报告 §10）：C1（省份优雅报错+回归测试）、C2（fail-open 测试改为真 raise）、H2（退款同步 payment 状态）、H4（上传按上限读取）、H5（Python 依赖升级，`pip-audit` 清零）**已修复**；H1 仅做内存 store 上限（用户级隔离仍为待办）；前端 `pnpm audit`（1 critical dev + 34 high）未处理。`dev-verify` 现 **1278 passed / 3 skipped**、coverage gate 通过。
- **仍未修复**：H1 用户级数据隔离、C3 core 覆盖定义、C4 crowd_db high 门槛、C5 LLM 覆盖门禁、C6 checks_executed、前端 F-H1/H2/H3/H4、H6 real-backend smoke、H7 Lighthouse、B1–B11 上线阻断项。
- 仍不能宣称生产级完成；线上真实支付/域名/真实用户流量 acceptance 仍未执行。

真相源优先级:

1. `docs/CURRENT_STATE.md`（本文件，当前入口）
2. `docs/LEGACY_BACKEND_FRONTEND_REMOVAL_2026-07-08.md`（7/8 架构决策）
3. `reports/REVIEW_REPORT_2026-07-07_SYSTEMIC_REVIEW.md`（最近一轮本地门禁 Review）
4. `rules/_truth/README.md`（规则真相源与新鲜度窗口）

禁止提前声称:

- 禁止声称项目整体生产级完成。
- 禁止声称线上真实支付/域名/真实用户流量 acceptance 已完成。
- 禁止声称后端渲染公开页仍可用（已于 2026-07-08 删除）。

历史说明:

- 下方 6/13~7/7 内容保留为历史审计轨迹，不再代表当前 HEAD 的完成状态。
- 若下方历史段落与本文件顶部冲突，以顶部当前真相源为准。

---

## 0. 6/20 增量段（叠加在 6/19 真相源之上）

6/20 落地了 1 项 P1 整改 + 端到端本地 acceptance 步骤 + 1 项合规补录统一化

- 生产加固 + L-A 送审前修复 + crowd_db 质量契约 + 真相源分层。**本节是当前唯一增量**：

### 0.1 T12-D retention cleanup conn ownership 修复（P1）

- 现象: `retention_cleanup.run_cleanup(apply=True)` 一次命中 ≥ 2 笔终端态订单时，第二笔起全部 `sqlite3.ProgrammingError: Cannot operate on a closed database`
- 根因: `OrdersDAO.__exit__` 不区分连接所有权，对外部 service 传入的 `self._conn` 也 `close()`；`deletion_service.anonymize_order` 把 service 持有的连接包成 `OrdersDAO(self._conn)` 走 with-block，第一笔执行完就把连接关掉
- 修复: `OrdersDAO.__init__` 新增 `owns_conn: bool = False` 参数；`__exit__` 仅在 `owns_conn=True` 时 close；`connect()` classmethod 创建的连接自动设 `owns_conn=True`（保持原行为）；外部 service 包成 DAO 走 with-block 默认不 close
- 回归测试: `tests/test_retention_cleanup.py::test_retention_cleanup_apply_anonymizes_multiple_old_orders_in_sequence` 锁住多订单连续 anonymize 契约
- 端到端 smoke 实测: 4 笔订单（2 笔旧 terminal + 1 笔 fresh pending + 1 笔 paid-in-window）→ dry-run 报 2 candidates / 0 anonymized；apply 真把 2 笔匿名化，pending/paid-in-window 严格不动，deletion log 1 条被裁，share events 2 条被裁
- runbook §8 新增 T12-D 本地端到端 acceptance 步骤 + 部署前 checklist + 历史 bug 背景
- 验证: 6 个 retention 测试 + 205 个直接相关子集全过，ruff + mypy 通过

### 0.2 A-2 admin/外部渠道补录同意审计统一化（P1）

- 现象: `admin/routes/orders.py:543-590` `create_order` 路径不收任何 consent 字段
  （grep `consent` 0 命中），直接违反 `LEGAL_PRIVACY_BASELINE §6`。
  portal 路径早已自动落 `consent_channel=portal / consent_operator=guardian`
- 修复: `CreateOrderRequest.consent: ConsentInfo` 必填；`consent_method` 白名单
  `verbal_chat / phone_recording / screenshot / written_form / self_declared`
- 落地: `Order` 模型 + DAO + schema 增量加 `consent_method / consent_given_at`
  （冗余避免 join）；创建订单后同步写 `order_intakes` 记录（独立 `IntakeStore.for_db`）
  - `consent_channel` = source
  - `consent_operator` 严格按基线白名单 `self / guardian / admin_import`:
    - `web` 渠道: `guardian`（与 `intake_store.save` 默认值一致）
    - 其他渠道: `admin_import`（后台代录，同意来源是渠道商）
- 验证: 25 个 admin orders + alias 测试全过；ruff + mypy 通过；端到端 smoke 通过
- 测试: 4 个参数化 missing_consent_block + 3 个 audit 字段校验 + 1 个白名单校验
  - 1 个 detail 返回值 + 1 个 update test_create_order_returns_masked_payload

### 0.3 生产加固（6/20 v2.1.3）

- **`/health` 端点增强**: 主键契约 `status: "ok"` 不变；增 `checks` 子对象
  覆盖 `db_writable` / `disk_writable` / `settings_valid` 三项 readiness 指标
- **JWT secret fail-closed**: `_enforce_jwt_secret_policy` 在 `load_settings()`
  post-load 校验中调用；prod env 使用 dev 默认 JWT / 长度 < 32 → RuntimeError
- **admin password fail-closed**: `_enforce_default_admin_password_policy` 同样接入
  post-load 校验；prod env 使用 `admin123` 默认值 / 密码 < 10 字符 / 字符类 < 3 → RuntimeError
- 验证: 4 个 health/config 测试全过；dev-verify 全量通过

### 0.4 L-A 送审前修复（6/20 v2.1.3）

- **R1**: `docs/LEGAL_PRIVACY_BASELINE.md` §6 移除 `consent_channel` 列表里
  的孤儿 `admin` 渠道值（代码侧从未实际产生）；增注释说明移除原因
- **R4**: `docs/LEGAL_PRIVACY_BASELINE.md` §7 "已具备/尚缺" 重写，显式归到 6/20 增量
- **R7**: admin 后台 dashboard.html (592 行) + ui.py 内联 orders/new 模板加 footer
  隐私政策 + 数据删除说明 + 服务说明链接；与 portal 前台 `_render_footer_links()`
  同口径

### 0.5 crowd_db 数据质量契约（6/20 v2.1.3 Q-A 闭环）

> **⚠ 历史快照（2026-06-20~25）**：以下数字为 6/20~6/24 阶段的中间状态，**不再代表当前真相**。
> 当前真相以本文件顶部为准：`31 high / 0 usable / 0 skeleton`。

- 新增 `data/crowd_db/tests/test_crowd_db_data_quality.py` (CROWD_DB_DATA_QUALITY
  §7 承诺的锁死文件，仓库此前缺失)：
  - ~~27 省总数 (23 省 + 4 直辖市)~~ → 已升级为 **31 省** (23 省 + 4 直辖市 + 4 自治区)
  - ~~当前真实状态（2026-06-25 实测）：7 high / 20 usable / 0 skeleton~~ → **已升级为 31 high / 0 usable / 0 skeleton**
  - ~~high 白名单：湖南/广东/江苏/山东/河北/浙江/福建~~ → **当前 31 省全部 high（7 省 S 级 + 24 省 A 级）**
  - 所有 confidence ∈ [0, 1]
  - 所有 data_year = 2025 (待 2026 录取数据正式公布后显式更新)
- 防止"27 省 crowd_db 均为高置信强推荐数据"合规假象回归
- **历史轨迹**（仅供审计）：6/20 基线为 4 high + 3 usable + 20 skeleton；6/23 升级到 5 high；6/24 升级到 7 high / 20 usable / 0 skeleton；6/25 升级到 31 high / 0 usable / 0 skeleton
- 详细质量分布与升级轨迹见 `docs/CROWD_DB_NATIONALIZATION_SOURCE_OF_TRUTH.md`

### 0.6 crowd_db 可信来源元数据补齐（2026-06-21）

- 27 个省级 JSON 统一补齐 `trusted_sources` / `quality_note`
- `source_url` 从仓库自引用改为可信公开入口 `https://gaokao.chsi.com.cn/`
- `SCHEMA.md` / loader / provenance tests 已同步
- 这补齐的是**可信来源治理口径**，不代表 26 个非湖南省已升级为高置信推荐数据

### 0.7 真相源分层与历史快照降级（6/20 增量）

- 6/19 整改板/执行板顶部加"⚠ 历史快照"头注，指向 6/20
- 6/20 新建 `docs/ACTIVE_REMEDIATION_2026-06-20.md` + `docs/ACTIVE_EXECUTION_BOARD_2026-06-20.md`
- 本节作为 6/20 增量叠加在 6/19 真相源之上

### 0.8 用户端主链路真实 TestClient 覆盖收口（2026-06-23）

- 公开页与主流程已用真实 `TestClient` 证明：
  - `/` / `/pricing` / `/checkout/*`
  - `POST /api/public/orders`
  - `POST /review/action`（真实 form + 303 redirect）
  - `/review/start`
  - `/portal/{token}/info` / `/status` / `/report` / `/report.pdf`
  - `/portal/{token}/cwb` / `/full-plan` / `/payment-success`
  - `POST /pay/mock/{payment_id}/complete`
- `RouteClient` 已降级为辅助：
  - 临时 app / 特殊 env（缺 key、provider unavailable、prod 隐藏 mock）
  - `submit_order_info(...)` 这类直接函数级持久化断言
  - 少量流程搭台用途
- 现状口径：主链路正确性不再依赖 `RouteClient` 自证，真实页面 / 真实协议 / 真实重定向已可回归验证
- 证据：`reports/TEST_CLIENT_COVERAGE_2026-06-23.md`
- 验证：`./.venv/bin/python -m pytest -q admin/tests/test_order_status_page.py admin/tests/test_web_public.py admin/tests/test_web_public_content_pages.py admin/tests/test_web_public_review_flow.py admin/tests/test_web_public_portal_info.py data/orders/tests/test_schema.py` → `89 passed, 1 warning`

### 0.9 法务协议与 crowd_db 可信来源补齐（2026-06-21）

- `docs/PRIVACY_POLICY_DRAFT.md` 补齐：未成年人、委托处理、用户权利、存储与删除、投诉联系方式、版本生效等条款
- `docs/SERVICE_TERMS.md` 补齐：服务边界、支付退款、知识产权、免责、争议解决、版本更新等条款
- `docs/LEGAL_PRIVACY_BASELINE.md` 补齐正式法务审核条款清单与待审状态说明
- `data/crowd_db/*.json` 统一补齐可信来源元数据（`trusted_sources` / `quality_note`），并将 `source_url` 切到可信公开入口
- 这两项仍处于**待法务 / 待内容深化**阶段，但已经从“缺文档/缺元数据”提升为“可审核、可复核、可继续推进”

---

6/19 落地了 3 项 P0/P1 整改 + 1 项真相源分层。**本节是当前唯一增量**：

### 0.1 A1 — 删除/匿名化保留期门禁（P0）

- 错误码 `BIZ_ORDER_RETENTION_NOT_EXPIRED` (E02002) → HTTP 409
- 配置 `GAOKAO_RETENTION_DAYS`（默认 180）
- 路由层 `_assert_retention_expired` 守卫，状态子集 paid/serving/delivered/completed/refunded 触发，pending 直接放行
- 口径来源: `docs/DATA_RETENTION_AND_DELETION.md` §2
- 测试: 3 个新失败/放行用例 + `_expire_retention_window` helper
- 验证: dev-verify all checks passed（1175 passed）

### 0.2 B1 — 支付失败状态持久化（P1）

- `data.payments.service.handle_webhook`: 非 success 状态不再抛 PaymentError，改为持久化 `payment.status='failed'` + `failed_at` + `failure_reason` + 完整 `callback_payload`
- schema 增量升级：`_ensure_column` 幂等 `ALTER TABLE payments ADD COLUMN failed_at / failure_reason`
- 幂等保证：终态（paid / refunded / failed）后到达的失败 webhook 走 idempotent 路径
- 测试: `test_handle_webhook_persists_failed_status` 锁住新契约
- 验证: dev-verify all checks passed

### 0.3 A2 — 4 个产品/工程文档 Current/Target 校准（P1）

- `README.md` 顶部执行板指向 6/19 + 6/19 新增约束
- `product/PRD.md` 顶部"最后更新"升级为 6/19
- `product/ROADMAP.md` 顶部校准从 6/13 升级到 6/19
- `docs/TECH_ARCHITECTURE.md` 顶部 Current/Target 指向 6/19 执行板

### 0.4 B2 — 真相源分层与历史快照降级（P1）

- 6/13 整改板/执行板顶部加"⚠ 历史快照"头注
- 新建 `docs/ACTIVE_REMEDIATION_2026-06-19.md` + `docs/ACTIVE_EXECUTION_BOARD_2026-06-19.md`
- 本节作为 6/19 增量叠加在 6/13 真相源之上

### 0.5 T12-C — 前台删除工单 + 保留期外可申请（P1，本节落盘即收口）

- 落地:
  - `admin/routes/web_public.py` 加 `_resolve_retention_status` + `_next_step_for_retention`
  - `DeletionRequestCreate` Pydantic 锁 `scope` 到白名单 + `confirm_guardian` 强制 bool
  - `POST /portal/{token}/deletion-request` 根据订单保留期返回 3 种 next_step 文案
  - `GET /portal/{token}/deletion-request` 在表单上方加"保留期状态"提示卡
- 测试: 4 个新测试 + 2 个 helper 复用
- 验证: 1179 passed, dev-verify all checks passed

---

## 0. 单一执行口径（2026-06-17）

为消除设计 Phase 编号与执行 Phase 编号漂移，本节是当前唯一口径：

| 设计层 Phase（DESIGN_RULES_TRUSTED_CLI_2026-06-16.md） | 执行层 Phase（当前真相）                   | 状态                                           |
| ------------------------------------------------------ | ------------------------------------------ | ---------------------------------------------- |
| Phase 1 规则真相源化                                   | 执行 Phase 1                               | ✅ 已收口（`ae4835e` + `8a61b8f`，三仓同步）   |
| Phase 2 统一审计引擎最小可用                           | 执行 Phase 1.5（verify + 旧 checker 迁移） | ✅ 已收口（同上）                              |
| Phase 3 专业目录接入 MVP                               | 执行 Phase 2                               | ✅ 已收口（`36ad58a` + `6b1157f` + `edc5b11`） |
| Phase 4 统一 CLI 命令面                                | 执行 Phase 3                               | ❌ 未启动 → 下一阶段                           |
| Phase 5 智能体调度 + admin 整合                        | 执行 Phase 4                               | ❌ 未启动 → 等 Phase 3 收口                    |
| Phase 6 文档/真相源索引收口                            | 长期维护                                   | ⚠ 进行中（docs-only 收口本轮同步）             |

> 设计层 Phase ≠ 执行层 Phase。状态查询一律以本表 + 6/17 执行板为准。

---

## 1. 当前准确定位

项目当前准确定位为：

- 已完成: 人工服务运营增强系统（闲鱼 / 微信 / 学校渠道）
- 已完成: 管理后台、订单、分享、渠道同步、AI 审核基础校验、CI/CD、性能与安全加固
- 已完成/已验证:
  - `Phase2 major_validation` 已接入 `AuditEngine`
  - `gaokao-cli audit run --json` 当前只承认两类真实检查：省份规则 + 专业目录状态
  - 规则/专业目录/CLI 三层都已具备可回归验证入口
- 当前仍在推进:
  - 已完成且已本地验证: `mock` / `alipay_sim` / `alipay` 三层支付代码链与 notify/return 路由；退款状态闭环、portal token secret 分离、payment webhook fail-closed、删除/匿名化扩围、分享 allowlist、channel_sync DB 隔离与 DAO 真相收敛
  - 未完成且仍阻塞线上验收: 真实支付宝商户凭据、公网 notify_url、备案域名、真实支付 acceptance

一句话：

> 当前项目定位：人工服务运营增强系统；用户端 Web 自助闭环仅为本地 MVP/目标态，尚未达到可对外承诺的完整 SaaS 水位。当前版本已经完成 v2.1 的后台运营链路与 AI 审核增强闭环，但不是完整 Web 自助 SaaS。

---

## 2. 已完成模块

- T1 AI审核服务
- T2 反扎堆检测
- T3 数据溯源
- T4 订单管理
- T5 集成测试与发布
- T6 管理后台
- T7 分享功能
- T8 渠道集成
- T9 错误处理
- T10 CI/CD
- T11 性能与安全

覆盖率门槛证据：
覆盖率门槛证据：

- overall = 92.46%
- core = 100.00%
- 满足：整体≥80%、核心≥100%

- 本地与 CI 的硬门禁统一收敛到 `scripts/check_coverage_gate.py`
- `dev-verify.sh` 与 GitHub CI 都执行同一组硬阈值检查
- `codecov.yml` 当前保持同值展示口径，但不是执行单源，也不是阻断门禁

三仓同步状态：

- gitea/main 已同步
- origin/main 已同步
- tksea/main 已同步
- tag v2.1 已推送

---

## 3. 尚未完成 / 不应误报为已完成

### T12 用户端 Web 自助 MVP

当前仅能说：

- 已启动 / 实施中
- 还不能说“已完成”

未完成主链路包括：

- 真实支付接入与回调验签的线上 acceptance
- `info_submitted -> serving` 自动处理主链 +本地自动桥接 `info_submitted -> serving` 已落地；仍缺真实 worker/生成服务/线上调度收口
- 站内通知发送器、真实邮件通知发送器与调度已落地；仍缺生产告警链与独立通知审计页
- 前台删除工单流程与更完整的产品化交互

因此：

- Web 自助购买场景 = **本地 MVP 主链已大部分落地，但线上闭环未完成**
- 完整教育 SaaS 化 = 未完成

---

## 4. 已修正的历史评审问题

以下问题在 2026-06-13 之后已被修正，不应继续按“当前未解决”表述：

1. PRD P2 / P3 功能编号冲突
2. ROADMAP 中已落地功能仍保持未勾选
3. TECH_ARCHITECTURE 仍标“设计中”
4. FINAL_COMPLETION_REPORT 仍写“条件完成”
5. 依赖清单未显式声明 Jinja2 / WeasyPrint / cairocffi / ruff / mypy
6. GitHub origin 凭据导致发布链阻塞

这些应被视为：

- 已修正的历史问题
- 不应再作为当前阻塞项重复引用

---

## 5. 仍然有效的评审问题

以下问题仍成立，应继续作为后续版本约束：

### P0 / P1 真实缺口

- 用户端 Web 自助支付闭环缺失
- 生产通知链已有底层 validated/delivered 状态机、portal 通知审计页、后台独立通知审计页、运维告警审计页与 watchdog alert sink；已支持 SMTP/IM webhook sink 代码接入，但仍缺线上真实通道配置后的生产联调
- 前台入口已支持基础资料填写、最多 5 个附件上传与 5 步向导（基础信息 / 偏好与目标 / 已有方案与附件 / 协议确认 / 提交确认）；仍缺更完整文件类型策略与更细粒度错误提示
- 2026-06-16 前端专项审计结论：用户端首页 / 定价页 / 结账页存在明显 AI 模板痕迹、开发术语外露与商业转化不足；后台 `/dashboard` 仍偏开发者自检页。当前执行板见 `docs/FRONTEND_UI_EXECUTION_BOARD_2026-06-16.md`
- 2026-06-16 第二轮本地整改已完成：首页、定价页、结账页、portal 向导页 / 状态页、后台 `/dashboard` 已完成首轮产品化与去技术暴露重构；剩余前端工作聚焦 design token 基线与更强回归门禁
- 2026-06-16 第三轮本地整改已完成：`admin/static/portal-ui.css` 已建立为共享样式基线，关键用户页面已接入 shared CSS，并补齐页面级回归断言；前端整改范围已本地收口，剩余仅为 Git 交付或后续更深层视觉迭代
- 业务数据备份 / 恢复 / 密钥托管已有本地基线与验证，但异机备份和生产接入仍不足
- 隐私政策 / 服务协议 / 监护人同意 / 数据保留与删除流程仍缺前台/客服自助工单与正式法务版本

> 重要更新（2026-06-15）：
> 上述 5 项是 v2.1 当前阶段以外的真实缺口。
> 上一轮 2026-06-14 严格复审里的 P1 整改项已全部完成：
>
> - P1-1 支付回调双写裂缝已修复
> - P1-5 退款域模型闭环已修复
> - P1-2 删除/匿名化已覆盖 orders 主表 + payments.callback_payload + order_intakes.payload_json
> - P1-7 验证链口径统一（CI / dev-verify / codecov / gate script 同一阈值）

### P2 工程改进

- crowd_db 高置信数据应区分湖南与其他省份
- 架构图仍需进一步拆分 Current / Target 视觉表达
- legacy 邮件脚本应继续弱化为非主链能力

### 仍然有效的 P1 / P2 整改项

完整清单见 `docs/P0_P1_P2_REMEDIATION_PLAN_2026-06-14.md`：

- P1-3 真实支付回调校验
- P1-8 备份恢复演练 / 目标机告警接入
- 隐私政策 / 服务协议 / 删除工单正式入口

已完成并不再列为整改项：

- P2-1 公共下单孤儿订单
- P2-2 channel_sync 单一 DAO 真相
- P2-3 delivery 通知状态语义收口（`sent` 已移除）
- P2-4 portal token / JWT secret 分离（已通过 P2-4 单元测试 + prod fail-closed）
- P2-5 payment webhook secret fail-closed（已通过 P2-5 单元测试 + prod fail-closed）
- X-02 支付域设计
- X-03 Delivery 交付服务设计
- X-04 合规基线文档
- X-05 备份恢复与密钥托管方案
- X-06 本地一键验证脚本
- X-08 crowd_db 数据完整度等级化

---

## 6. 对外表述边界

允许对外说：

- 已具备人工服务运营后台能力
- 已具备 AI 审核基础校验、数据溯源、分享、渠道同步能力
- `audit run` 当前只承认省份规则 + 专业目录状态校验，不应对外表述为“已包含反扎堆/综合评分闭环”
- 已完成 v2.1 当前计划闭环

不应对外说：

- 已完成完整 Web 自助 SaaS
- 已完成系统内支付闭环
- 已完成用户端完整交付闭环
- 27 省 crowd_db 均为高置信强推荐数据

---

## 7. 推荐阅读顺序

1. docs/CURRENT_STATE.md
2. docs/archive/2026-06-historical-snapshots/FINAL_COMPLETION_REPORT_2026-06-13.md
3. product/PRD.md
4. product/ROADMAP.md
5. docs/IMPLEMENTATION_PLAN_v2.md
6. reports/PRODUCT_PLANNING_TECH_ALIGNMENT_REVIEW_2026-06-13.md（作为历史评审参考）
