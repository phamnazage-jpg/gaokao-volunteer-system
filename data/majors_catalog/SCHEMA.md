# 院校专业数据模型（majors_catalog）

## 目录结构

```
data/majors_catalog/
├── national/          # 全国专业目录（教育部标准）
│   ├── latest.json    # 当前版本（883 专业，2026 版，教育部官方 PDF）
│   ├── 2026.json      # 2026 版快照（与 latest 同内容）
│   └── 2024.json      # 2024 版历史快照（692 专业，衍生数据覆盖测试基准）
├── schools/           # 院校→专业映射
│   └── 2026/          # 按年份组织
│       └── *.json     # 每校一文件（MD5 前缀命名）
├── rankings/          # 专业维度院校排行（软科 BCSR 学科口径为主）
│   └── {year}/
│       └── {major_code}.json
├── rankings_nseac/    # 金平果本科专业排名旁路（口径不同，不混排）
│   └── {year}/
│       └── {major_code}.json
├── employment/        # 专业就业价值估算（seed_estimated，带强警示）
│   └── {year}/
│       └── {major_code}.json
├── employment_official/  # 学职平台官方就业维度（official_release）
│   └── {year}/
│       └── {major_code}.json
└── SCHEMA.md          # 本文件
```

## national/latest.json（全国专业目录）

```json
{
  "year": 2026,
  "version": "2026.1",
  "coverage_mode": "official_full",
  "source": "教育部普通高等学校本科专业目录（2026年）",
  "source_url": "https://www.moe.gov.cn/...",
  "last_verified_at": "2026-11-28",
  "majors": [
    {
      "code": "080901",           // 专业代码（6-7位，K=国控，T=特设）
      "name": "计算机科学与技术",
      "discipline": "工学",        // 学科门类（13类，含 2026 新增交叉学科）
      "category": "计算机类",      // 专业类（92类）
      "degree": "工学学士",        // 学位授予门类
      "is_directional": false,    // K 国家控制布点
      "status": "active",         // active / removed
      "year_added": 1998,         // 首次进入目录年份；2025/2026 新增专业为对应年份
      "year_removed": null,
      "notes": null,              // 特设/国控/原专业代码/新增年份标注
      "source_url": "...",
      "training": "",             // 培养方向（新专业暂无增强信息，留空）
      "core_courses": [],         // 核心课程
      "employment": []            // 就业方向
    }
  ]
}
```

### national 目录年度对照（教育部官方 PDF）

| 年度 | 专业数 | 门类/专业类 | 说明 |
|---|---|---|---|
| 2024（历史快照） | 692 | 12 / 92 | 本仓库旧版快照，作为衍生数据覆盖测试基准 |
| 2025 | 845 | 12 / 93 | 官方目录，增列 29 种新专业 |
| 2026（当前） | 883 | 13 / 93 | 官方目录，净增 38 种，新增「交叉学科」门类 |

- 2026 版交叉学科门类纳入 15 种专业，其中 11 种由原工学/医学门类迁入（代码由 `083xxx`/`1010xx` 改为 `1400xx`），`notes` 保留 `原专业代码` 注记。
- `scripts/update_national_catalog.py` 从教育部官方 PDF 重建快照；`--apply` 才写盘。
- 2026 版新增 38 专业（如具身智能、脑机科学与技术、低空经济与管理等）尚无 scores/rankings/employment 衍生数据，属正常缺口，不得编造。

## schools/2026/*.json（院校专业映射）

```json
{
  "name": "河海大学",
  "provinces": ["江苏", "北京", "广东", ...],
  "major_count": 85,
  "majors": [
    {
      "name": "水利水电工程",
      "codes": ["081101"],         // 专业代码（可多个）
      "min_score": 620,            // 各省最低投档分（max）
      "min_rank": 8500             // 各省最低位次（min）
    }
  ],
  "source": "data/enrollment/ (official投档数据反推)",
  "last_verified_at": "2026-09-29"
}
```

## rankings/{year}/{major_code}.json（已落地）

软科 BCSR 官方榜（687 份/年，2024/2025/2026）：

```json
{
  "major_code": "080901",
  "major_name": "计算机科学与技术",
  "year": 2026,
  "ranking_system": "软科中国最好学科排名（BCSR）",
  "discipline_code": "0812",
  "rankings": [
    {"rank": 1, "prev_rank": 1, "tier": "前3%", "school": "清华大学", "score": 1505.0}
  ],
  "provenance": {
    "evidence_level": "official_release",
    "publisher": "上海软科教育信息咨询有限公司（软科中国最好学科排名）",
    "source_url": "https://www.shanghairanking.cn/rankings/bcsr/2026/0812",
    "fetched_at": "2026-11-27",
    "verified_by": "agent:fetch_bcsr_rankings.py",
    "note": "官方榜单数据；本科专业按 mappings/undergrad_to_bcsr.json 映射至软科一级学科口径（多对一）"
  }
}
```

公安学/公安技术类 5 专业（软科无对应学科，改用校友会公开专业排名，2024/2025/2026）：

```json
{
  "major_code": "030601K",
  "major_name": "治安学",
  "year": 2026,
  "ranking_system": "校友会中国大学专业排名（研究型 / 应用型）",
  "discipline_code": null,
  "rankings": [
    {"rank": 1, "prev_rank": null, "tier": "A++", "school": "中国人民公安大学",
     "score": null, "star": "6★", "track": "研究型"}
  ],
  "provenance": {
    "evidence_level": "official_release",
    "publisher": "艾瑞深校友会网（Cuaa.net）",
    "source_url": "http://school.cuaa.net/2022index/news/information.jsp?information_id=22256",
    "fetched_at": "2026-11-27",
    "verified_by": "agent:fill_unmapped_rankings.py",
    "note": "只公布档次/星级，不公布分数，故 score=null；track 区分研究型/应用型分榜"
  }
}
```

另：`rankings/2024/<code>_moe.json`（82 份）是教育部第五轮学科评估网络整理版，
`evidence_level=seed_estimated`，note 含强免责，**不得作为录取依据**。

## 代码变更映射 mappings/legacy_major_codes.json（2026-12-14）

教育部 2026 版目录调整了 14 个专业的代码，衍生数据按年归档时必须能双向查到：

```json
{
  "mappings": [
    {"old_code": "101101", "new_code": "101101K", "major_name": "护理学",
     "change_type": "code_annotation", "bcsr_discipline_code": "1011"},
    {"old_code": "101011T", "new_code": "140007T", "major_name": "智能医学工程",
     "change_type": "cross_discipline_migration", "bcsr_discipline_code": "1002"}
  ]
}
```

- `change_type`：`code_annotation`（仅 K/T 标注变更，6 项）/ `cross_discipline_migration`（迁入交叉学科门类，8 项）。
- **年份口径**：`rankings/`/`employment*/` 文件名用**当年**目录代码 —— 2024/2025 沿用旧码，
  2026 起用新码。因此同一专业在两个年份可能有两个不同文件名，这是正确状态。
- 2026 年起迁移过的文件带 `legacy_major_code` 字段，记录其历史代码。
- loader 的 `lookup()` 与 API 的 `_resolve_catalog_file()` 通过本表做双向回退，
  支持「旧码查 2026」「新码查 2024」。

## employment/{year}/{major_code}.json（规划）

```json
{
  "major_code": "080901",
  "major_name": "计算机科学与技术",
  "year": 2026,
  "source": "麦可思/教育部就业报告",
  "metrics": {
    "employment_rate": 0.94,       // 就业率
    "avg_salary": 12000,           // 平均月薪（元）
    "salary_p25": 8000,
    "salary_p50": 11000,
    "salary_p75": 16000,
    "job_match_rate": 0.72,        // 专业对口率
    "top_industries": [            // 主要去向行业
      {"industry": "互联网/IT", "ratio": 0.45},
      {"industry": "金融", "ratio": 0.12}
    ],
    "top_employers": [             // 典型雇主
      "华为", "腾讯", "阿里"
    ],
    "satisfaction": 4.1            // 满意度（5分制）
  }
}
```

## 数据覆盖现状（2026-11-29）

| 数据源 | 覆盖量 | 状态 |
|---|---|---|
| 全国专业目录 | 883（教育部本科专业目录 2026） | ✅ 完成 |
| 院校专业映射 | 3,439 所 / 45,861 条 | ✅ 完成 |
| 专业院校排行（软科 BCSR） | 2024：774 份（687 软科 + 82 第五轮 + 5 校友会）；2025：692 份（687 软科 + 5 校友会）；**2026：783 份（687 软科 + 91 同学科补齐 + 5 校友会）** | ✅ 完成（覆盖口径见下） |
| 　└ 2026 缺口说明 | 软科缺 100 / 883：67 个 2025/2026 新增（官方未发榜）+ 22 公安学 + 11 公安技术 + 12 交叉学科 | ⚠️ 正常缺口，禁止编造 |
| 专业院校排行（金平果旁路） | `rankings_nseac/2026/`：**423 份**本科专业口径榜单（2026 全量已核实无漏采） | ✅ 完成（口径与 BCSR 不同，独立存放） |
| 　└ 双源合并覆盖 | 软科 783 ∪ 金平果 423（重叠 418）= **并集 788 / 883**；双缺 95 = 67 新增 + 25 公安类小众（金平果仅更新到 2024，2025/2026 停更）+ 3 交叉学科 | ⚠️ 两源真实上限，非采集遗漏 |
| 专业就业价值估算 | `employment/2024/`：194 份 `seed_estimated` | ⚠️ 仅精选专业，带强警示 |
| 专业就业官方维度 | `employment_official/2024/`：**770 份 `official_release`**（学职平台，覆盖 2026 目录 767/883） | ✅ 完成 |

另：`rankings_nseac/<year>/<code>.json` 只发布等级不发布分数，故 `score=null`；
名次并列跳号按金平果发布页原样保留。API 在 `MajorRankingResponse.alternate_rankings`
透出，`alternate_source` 标注来源，不与主榜混排。

`employment_official/<year>/<code>.json` 的 `official.rating` 来自学职平台详情页内嵌
`basicVo`：就业情况 / 综合 / 教学质量 / 办学条件四类学生评价，各含 `score`（1-5）与
`sample_count`。770 份文件均带 `rating` 字段，其中 515 份有有效评价样本（其余平台评价
人数为 0，不写入空评分）。`salary_index_scope` 仅标记薪酬指数口径（本专业 / 专业类），
**不含薪酬数值**：平台薪酬指数仅为无数据标签的 PNG，按
`docs/majors/EMPLOYMENT_CHART_OCR_ASSESSMENT.md` 不采集，禁止以估算或 OCR 冒充。
