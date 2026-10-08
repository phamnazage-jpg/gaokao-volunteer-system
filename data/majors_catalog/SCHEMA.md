# 院校专业数据模型（majors_catalog）

## 目录结构

```
data/majors_catalog/
├── national/          # 全国专业目录（教育部标准）
│   ├── latest.json    # 当前版本（692 专业，2024 版）
│   └── 2024.json      # 年度快照
├── schools/           # 院校→专业映射
│   └── 2026/          # 按年份组织
│       └── *.json     # 每校一文件（MD5 前缀命名）
├── rankings/          # [规划] 专业维度院校排行
│   └── {year}/
│       └── {major_code}.json
├── employment/        # [规划] 专业就业价值数据
│   └── {year}/
│       └── {major_code}.json
└── SCHEMA.md          # 本文件
```

## national/latest.json（全国专业目录）

```json
{
  "year": 2024,
  "version": "2024.2",
  "coverage_mode": "official_full",
  "source": "教育部普通高等学校本科专业目录",
  "source_url": "https://www.moe.gov.cn/...",
  "last_verified_at": "2026-09-29",
  "majors": [
    {
      "code": "080901",           // 专业代码（6位，K=国控，T=特设）
      "name": "计算机科学与技术",
      "discipline": "工学",        // 学科门类（13类）
      "category": "计算机类",      // 专业类（92类）
      "degree": "工学学士",        // 学位授予门类
      "is_directional": false,    // K 国家控制布点
      "status": "active",         // active / removed
      "year_added": 1998,
      "year_removed": null,
      "notes": null,              // 特设专业/国控标注
      "source_url": "..."
    }
  ]
}
```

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

## rankings/{year}/{major_code}.json（规划）

```json
{
  "major_code": "080901",
  "major_name": "计算机科学与技术",
  "year": 2026,
  "source": "软科/校友会/学科评估",
  "source_url": "...",
  "rankings": [
    {
      "school": "清华大学",
      "rank": 1,
      "tier": "A+",
      "score": 95.2,
      "indicators": {              // 可选：分项指标
        "faculty": 98,
        "research": 96,
        "employment": 92
      }
    }
  ]
}
```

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

## 数据覆盖现状（2026-09-29）

| 数据源 | 覆盖量 | 状态 |
|---|---|---|
| 全国专业目录 | 692/845（2023 版） | ✅ 完成 |
| 院校专业映射 | 3,439 所 / 45,861 条 | ✅ 完成 |
| 专业院校排行 | 0 | 🔴 待补充 |
| 专业就业价值 | 0 | 🔴 待补充 |
