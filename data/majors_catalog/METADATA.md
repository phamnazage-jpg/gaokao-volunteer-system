# data/majors_catalog

当前状态: `full_catalog`（国家级目录 + 专业衍生数据）
最后更新: 2026-12-01

## 说明

- 本目录存放“国家级专业目录 / 校级招生专业目录 / 专业衍生数据”的结构化真相源。
- 国家级目录已更新到教育部 2026 本科专业目录全集（883 专业，13 门类 / 93 专业类）。
- `latest.json` 与 `2024.json` 不再同内容：前者为 2026 版当前真相源，后者保留 2024 版历史快照（衍生数据覆盖测试基准）。
- 专业衍生数据全部带 `provenance` 证据分级，详见 `SCHEMA.md`。

## 当前已落地

- `national/2024.json`（2024 版 692 专业历史快照）
- `national/2026.json` + `national/latest.json`（2026 版 883 专业，当前真相源）
- `scripts/update_national_catalog.py`（从教育部官方 PDF 可复现更新目录）
- `schools/`（3,440 所院校 / 45,861 条专业映射）
- `scores/2026/`（2,450 份，`official_derived`）
- `rankings/2024|2025|2026/`（各 692 专业主文件全覆盖；2024 另有 82 份 `_moe` 存档）
- `rankings_nseac/2026/`（金平果/中评榜本科专业排名旁路数据，2026 版 423 专业；
  本科专业口径，与软科 BCSR 学科口径不同，独立存放不混排）
- `employment/2024/`（194 份 `seed_estimated`）+ `employment_official/2024/`
  （**770 份 `official_release`**，学职平台官方就业维度，覆盖 2026 目录 767/883）
- `scripts/enrich_employment_ratings.py`（从详情页 `basicVo` 补学生评价维度：
  `official.rating` 770 份带字段 / 515 份有有效样本；`salary_index_scope` 仅口径标记，无薪酬数值）
- `cache/xz_catalog_2026-10-15.json`（学职平台专业目录快照，1,778 条代码→specId；
  原始 `data/cache/xz_catalog.json` 被 .gitignore 忽略，此快照保证扩展可复现）
- `changes/2024-2026.md`（版本化更新策略与变更记录入口）
- `mappings/legacy_major_codes.json`（2026-12-14 新增：14 项专业代码变更的旧码→当前码映射。
  衍生数据按年归档，旧年份沿用旧码、新年份用新码，查询时经此表双向回退）

## coverage_mode

- `full_catalog`: 国家级目录全集（883 专业）；2026 版新增 38 专业暂无衍生数据，属正常缺口，禁止编造
- **排名覆盖（2026-12-14 实测，双源合并口径）**：
  - 软科 BCSR `rankings/2026/` **783 份**（687 官方抓取 + 91 同学科补齐 + 5 校友会）
  - 金平果 `rankings_nseac/2026/` **423 份**（本科专业口径，2026 全量可抓取数已核实无漏采）
  - 两源重叠 418，**并集 788 / 883**
  - 双缺 **95 个**，全部有据、非采集遗漏：
    · 67 个 = 2025/2026 新增专业 —— 软科与金平果 2026 年均未发榜
    · 18 + 7 = 25 个 = 公安学类/公安技术类小众专业 —— 软科无对应一级学科，
      金平果对这批专业**最新只更新到 2024 年（2025/2026 停更）**，不能当 2026 数据用
    · 3 个 = 交叉学科类（未来机器人 / 交叉工程 / 医工学）—— 两源均无榜
  - **不得表述为「883 全覆盖」**：软科 BCSR 是研究生一级学科口径，80 个学科有榜；
    同一学科下多个本科专业必然共享同一份榜单（如 0202 应用经济学 → 13 个专业）。
    783 份 ≠ 783 个独立专业排名。金平果虽为专业口径，但只覆盖 423 个专业。
- 校级目录仍为批量抓取数据，非人工逐条校订，勿据此宣称“招生章程已逐条核验”

## 下一步

1. 教育部每年 4 月发布新版目录后，运行 `scripts/update_national_catalog.py --year <year> --apply`
2. 软科 BCSR 每年 10 月发布后增量刷新 `rankings/<year>/`
3. 校友会补齐专业（公安类）每年 4 月发布后刷新
4. 为新进入目录的专业补齐 scores/rankings/employment（必须带 provenance，禁止估算冒充官方）
5. 校级目录按招生章程逐条核验，提升 `mapping_status` 可信度

## 周度自动巡检（2026-12-14 起）

**所有源的发布节奏都是年度**（教育部 4 月 / 软科 10 月 / 校友会 4 月 / 金平果年度 /
学职平台每校每年 5 月前），因此「每周全量重抓」是无意义的重复劳动，还会因源站
改版把好数据写坏。周度真正有价值的是**探测新版本 + 跑门禁 + 报覆盖漂移**。

```bash
python scripts/weekly_data_refresh.py            # 探测 + 覆盖统计 + 门禁（默认不写盘）
python scripts/weekly_data_refresh.py --no-gates # 只探测与统计（快）
python scripts/weekly_data_refresh.py --apply    # 探测到确有新版才抓取写盘
python scripts/weekly_data_refresh.py --json     # 机器可读，供 cron 消费
```

退出码：`0`=正常 / `1`=有异常（门禁失败或数据漂移）/ `2`=无法完成巡检（源站全不可达）。

**定时**：Hermes cronjob `gaokao-weekly-data-refresh`，每周一 09:00 执行，
结果推送到本会话。脚本是唯一真相源，cron 只负责按节奏调用并生成简报。

## 版本化更新策略

- 国家目录按 `national/<year>.json` 归档，`national/latest.json` 指向当前默认快照。
- 校级招生目录按 `schools/<year>/<school_code>.json` 归档，每个文件必须显式带 `version`。
- 跨年变化汇总记录在 `changes/2024-2026.md`，用于解释风险标签与更新批次。
- loader / verify 必须能读取 `version`、`last_verified_at`、`version_strategy`，不能只依赖目录命名推断。
