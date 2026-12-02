# 国家级专业目录更新报告（2026-11-28）

## 1. 背景与结论

项目 `data/majors_catalog/national/latest.json` 长期停留在教育部 **2024 版 692 专业**，而教育部已按年度更新机制发布 2025 版（845 种）与 2026 版（883 种）。本次以教育部官方 PDF 为真相源，将目录升级到 **2026 版 883 专业 / 13 门类 / 92 专业类**，并保留 2024 版历史快照作为衍生数据覆盖测试基准。

## 2. 官方来源（已核验可达）

| 年度 | PDF URL | 专业数 |
|---|---|---|
| 2024 | https://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202403/W020240319305498791768.pdf | 816（官方）/ 692（本仓库旧快照） |
| 2025 | https://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202504/W020250422312780837078.pdf | 845 |
| 2026 | https://www.moe.gov.cn/srcsite/A08/moe_1034/s3882/202604/W020260427440749576927.pdf | 883 |

2025 年 29 种新增、2026 年净增 38 种，均与教育部/中国政府网公布数字一致。

## 3. 本次变更

### 3.1 数据文件

- `national/latest.json`、`national/2026.json`（新增）：2026 版 883 专业，由官方 PDF 重建。
- `national/2024.json`：**保持不动**（692 专业历史快照，rankings 覆盖测试基准）。
- `changes/2024-2026.md`：重写为真实变动记录（年度对照、2025/2026 新增清单、交叉学科迁入表、代码标注变更、数据质量修复）。

### 3.2 可复现脚本

`scripts/update_national_catalog.py`：

- 下载 2024/2025/2026 官方 PDF → `pdftotext -layout` → 解析专业代码/名称/门类/专业类/学位/增设年度；
- 以最新年度为真相源重建快照，从旧 `latest.json` 按 code / original_code / name 继承 `training/core_courses/employment`；
- 默认 dry-run，`--apply` 才写盘；支持 `--year` 指定目标年度。

### 3.3 数据质量修复

- 旧 latest 有 **25 条 `name` 为空**（带学位授予注释的行被错误解析），已按官方 PDF 修复，现空名称 0 条。
- `year_added` 不再统一填 1998：从 2024 版官方 PDF「增设年度」列提取 **309 条真实年份**（2012–2023），其余基础专业保留 1998。
- 代码标注变更（护理学 `101101`→`101101K`、资源勘查工程 `081403`→`081403K`、助产学 `101102T`→`101102TK`）不再误判为新专业。

### 3.4 2026 版结构性变化

- 新增 **「交叉学科」门类**（第 13 门类），共 15 种专业：
  - 11 种由原工学/医学门类迁入，代码由 `083xxx`/`1010xx` 改为 `1400xx`，`notes` 保留「原专业代码 xxx」注记；
  - 4 种为 2026 全新专业：具身智能、脑机科学与技术、工程互联网、深地科学与工程。
- 2026 净增 38 种包含：低空经济与管理、数字金融、数字贸易、森林消防、太极拳、法律英语、计算语言学、半导体工艺与装备、农业机器人、生物制造、商业人工智能、乐器智造、艺术治疗等。

### 3.5 契约与文档

- `SCHEMA.md`：更新目录结构、字段示例、年度对照表、交叉学科说明。
- `METADATA.md`、`docs/CURRENT_STATE.md`、`docs/MAJOR_DATA_SOURCE_OF_TRUTH.md`、`CHANGELOG.md` v2.1.18：同步到 2026 版口径。
- 数据模型与 API 无需改动：loader 只读 `latest.json`，`build_status()` 自动反映 `year=2026 / major_count=883`。

## 4. 验证

- `data/majors_catalog/tests/test_national_catalog.py`（新增 10 项门禁）：版本/快照一致性、代码唯一、字段非空、门类合法、交叉学科原代码注记、2025/2026 新增年份标注、防编造增强字段、历史快照不可变 → **10 passed**。
- 全套 `.venv/bin/python -m pytest admin/tests tests data -q`：**1481 passed / 9 failed**（3m8s）。
- 9 项失败全部在 `tests/test_backup_workflow.py` 与 `tests/test_backup_restore_service_level.py`，报错 `scripts/backup_snapshot.sh: 行 167: /dev/fd/63: 没有那个文件或目录`——根因是 backup 脚本 `mapfile < <(find ...)` 的 bash 进程替换在当前沙箱 `/dev/fd` 环境不可用；这两个测试文件无任何 `majors_catalog` 引用，单独复跑稳定复现，与本次目录更新无关（既有环境限制）。
- `scripts/check_docs_consistency.py` 通过；`ruff check scripts/update_national_catalog.py data/majors_catalog/tests/test_national_catalog.py` All checks passed。
- loader 实测：`build_status()` 返回 `year=2026 / version=2026.1 / major_count=883`；`lookup('具身智能')` → `140012TK (2026)`，`lookup('护理学')` → `101101K (1998)`。

## 5. 遗留风险与下一步

1. **衍生数据缺口（诚实）**：2026 新增 38 专业暂无 scores/rankings/employment 数据，已留空并禁止编造。排名覆盖测试仍以 2024 快照 692 为基准，需按 provenance 规范逐步补齐新专业衍生数据。
2. **增强字段来源**：`training/core_courses/employment` 无官方生成脚本、无 provenance，系历史分批写入；本次仅按 code/name 继承，未新增编造内容。增强字段在 loader 层被丢弃、API 层通过 `getattr` 兜底取空值，属既有断链点，未在本次范围内。
3. **历史报告**：`reports/REVIEW_REPORT_2026-09-21_COMPREHENSIVE_E2E_AND_PRODUCTION_READINESS.md` 中「目录仅 13 个专业」为当时快照，存档保留，引用时需注明时点。
