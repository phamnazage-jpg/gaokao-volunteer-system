# 专业排名数据 Review 与补齐报告

日期：2026-11-27  
范围：`/home/long/project/gaokao-volunteer-system`（专业排名数据、读写链路、契约、文档与门禁）

---

## 1. Review 结论（补齐前）

项目的数据工程化程度较高：排名数据全部为 JSON 文件、按年由 `rankings/<year>/` 归档，  
每份带 `provenance` 证据分级，`check_majors_evidence.py` 与 provenance 契约测试均已落地。  
但存在 4 类实质缺口：

| #  | 问题          | 证据                                                                                         |
| -- | ----------- | ------------------------------------------------------------------------------------------ |
| P1 | 数据年份单一且过期   | `rankings/` 仅 2024；软科 BCSR 2025（2025-10）与 2026（2026-10-15）均已发布且页面可解析                       |
| P2 | 5 个专业覆盖缺口   | 030601K/030602K/030603K 无排名文件；083101K/083102K 为 `seed_estimated` 占位，`score` 是人工估算值         |
| P3 | API/前端静默丢字段 | 官方文件的 `ranking_system`/`discipline_code`/`prev_rank` 未透出；`source` 对 687 份官方数据恒为空串          |
| P4 | 文档与数据严重脱节   | `SCHEMA.md` 仍写"专业院校排行 0 🔴 待补充"；`METADATA.md` 仍称 MVP 子集；`CURRENT_STATE.md` 证据数量 82/84 自相矛盾 |

附带发现：`schemas/major_rankings.json` 仍是规划稿（2026/软科+校友会+QS/THE 混列），  
与实际落地 schema 不一致。

---

## 2. 已完成的补齐

### 2.1 新增 2025、2026 软科 BCSR 官方榜单

- `scripts/fetch_bcsr_rankings.py` 增加 `--year`，写独立年度目录，不覆盖历史。
- 每年 81 个学科、687 份专业文件，抓取失败 **0**；`source_url` 指向对应年度学科页，  
  `fetched_at=2026-11-27`，`evidence_level=official_release`。
- 抽样核对 0812：2024 清华 1615.0 / 2026 清华 1505.0，数据确为年度更新而非复制。

### 2.2 补齐公安学/公安技术 5 专业

软科 94 个一级学科无公安学/公安技术榜单（映射表 `confidence=none`），  
改用艾瑞深校友会网公开发布的中国大学专业排名（研究型/应用型分榜）：

- 覆盖 030601K 治安学、030602K 侦查学、030603K 边防管理、083101K 刑事科学技术、083102K 消防工程；
- 2024/2025/2026 共 **15 份**；`track` 标记研究型/应用型，并列名次保留发布页口径；
- 发布方不公布分数，`score` 一律 `null`——**用真实档次/星级替换了原先编造的分数**。
- 来源逐专业逐年份写入 `provenance.source_url`（cuaa.net / 镜像页）。

### 2.3 契约修复

- 后端 `MajorRankingResponse` 新增 `ranking_system`/`discipline_code`，  
  `MajorRankingItem` 新增 `prev_rank`/`track`/`star`；`source` 缺省回退到 `ranking_system`。
- 前端 Zod schema 同步；`MajorsPage` 排名列表展示分榜类型。

### 2.4 门禁与文档

- 新增 `data/majors_catalog/tests/test_rankings_coverage.py`（12 用例）：年度覆盖 692/692、  
  年份一致性、来源 URL 年份、**防复制旧年份**、**防编造分数/丢 track**。
- 更新 `SCHEMA.md`、`METADATA.md`、`schemas/major_rankings.json`（v2.0）、  
  `docs/MAJOR_DATA_SOURCE_OF_TRUTH.md`、`docs/CURRENT_STATE.md`、`CHANGELOG.md`（v2.1.17）。

---

## 3. 验证结果

| 检查        | 结果                                                                                                      |
| --------- | ------------------------------------------------------------------------------------------------------- |
| 覆盖度       | 2024：774 文件（687 软科 + 82 第五轮 + 5 校友会）；2025/2026：各 692；三年主文件均 **692/692**，缺失 0                            |
| 证据门禁      | `check_majors_evidence.py` **PASS**（official_release 2076 / official_derived 2450 / seed_estimated 276） |
| 文档门禁      | `check_docs_consistency.py` **ok**                                                                      |
| Python 测试 | 专业数据相关 **41 passed**（含新增 12 用例）                                                                         |
| 静态检查      | ruff **All checks passed**                                                                              |
| 前端        | `tsc --noEmit` 0 error；vitest **355 passed / 88 files**                                                 |

---

## 4. 遗留风险与建议

1. **第五轮学科评估存档仍为 seed_estimated**：82 份 `_moe.json` 是网络整理版，发布方未公开。  
   已保留强免责，建议后续仅在用户明确选择"第五轮参考"时展示，不与 BCSR 混排。
2. **校友会来源站可达性**：`cuaa.net` 直连在本环境不通，数据取自搜索引擎收录的发布页正文；  
   已逐份写入发布页 URL，`fetched_at` 如实记录。建议上线前由人工抽样复核 1–2 份。
3. **软科映射口径为多对一**：本科专业按专业类映射到研究生一级学科，榜单学校是该学科学位点排名，  
   不等于该本科专业排名。已在 provenance.note 中说明，前端展示时建议保留口径提示。
4. 目录中新增了银行到帐流水记录
