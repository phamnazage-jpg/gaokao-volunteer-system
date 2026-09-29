# data/enrollment — 官方投档/录取数据（D3-P1）

> 状态：**贵州/浙江/山东/广东/黑龙江/广西/江苏 已接入**；其余省份待接入（见 P1-0 数据源调研）。
> - 江苏：2026 普通类本科批次平行志愿，5,094 条（物理/历史，仅投档分）
> - 北京：2026 本科普通批录取投档线，1,531 条（综合，无位次）
> - 湖南：2026 本科批(普通类)第一次投档，6,253 条（物理/历史，无位次）
> - 河北：2026 本科批平行志愿投档情况，27,283 条（物理/历史，无位次）
> - 山西：2026 普通本科批院校专业组投档最低分，6,239 条（物理/历史，无位次）
> - 海南：2026 本科普通批(含少数民族班)投档，2,958 条（900 分制标准分，无位次）
> - 湖北：2026 本科普通批平行志愿投档，5,327 条（物理/历史，无位次）
> - 重庆：2026 本科批专业平行志愿投档，13,902 条（物理/历史，无位次）
> - 上海：2026 本科普通批投档分数线，1,590 条（综合，580+ 隐藏，OCR 解析）
> - 安徽：2026 本科批平行志愿投档，5,407 条（物理/历史，含位次，OCR 解析）
> - 福建：2026 本科批常规志愿投档，3,279 条（物理/历史，OCR 解析）
> - 新疆：2026 本科一批次平行志愿投档，621 条（物理/历史，含计划数/投档人数）
> - 贵州：2026 普通类本科批，22,815 条（物理/历史，含投档最低位次）
> - 浙江：2026 普通类第一段平行投档，18,543 条（综合，含位次）
> - 山东：2026 普通类常规批第1次志愿投档，23,852 条（综合，仅最低位次，无分数）
> - 广东：2026 本科普通类投档，6,043 条（物理/历史，含最低分与最低排位）
> - 广西：2026 本科普通批投档，5,858 条（物理/历史，仅最低分；来源为教育在线转载，待换官方原文链）
> - 黑龙江：2026 普通本科批平行志愿投档，4,702 条（物理/历史，投档分，无位次）

## 文件结构

每省一个文件 `data/enrollment/<slug>.json`：

```json
{
  "province": "贵州",
  "year": 2026,
  "provenance": {
    "publisher": "贵州省招生考试院",
    "url": "http://zsksy.guizhou.gov.cn/ygpt/tdqk/...",
    "fetched_at": "2026-09-22",
    "verified_by": "agent:opencode"
  },
  "records": [
    {
      "school": "贵州大学",
      "school_code": "0100",
      "batch": "本科批",
      "subject": "物理",
      "major_code": "501",
      "major": "数学与应用数学",
      "exam_type": "一般统考生",
      "admitted_count": 120,
      "min_score": 520,
      "min_rank": 31234
    }
  ]
}
```

字段说明见 `models.EnrollmentRecord`（`school_code/major_code/major/exam_type/admitted_count/min_score/min_rank/plan_count/major_group` 均为可选）。

## 代码骨架

- `models.py`：`EnrollmentRecord`（校验 + dict 往返）
- `loader.py`：`EnrollmentLoader`（list_provinces / load_province / iter_records）
- `competition.py`：`rank_percentile` / `score_lift` / `competition_index` / `aggregate_by_school`
- `rank.py`：`score_to_rank`（由一分一段 benchmarks 插值出 `estimated_rank`）
- `bridge.py`：`build_school_lookup` / `lookup_for_province` / `enrich_recommendations`（把官方竞争度附加到 crowd_db 推荐项）

## 使用

```python
from data.enrollment import EnrollmentLoader, aggregate_by_school

loader = EnrollmentLoader.from_root("data/enrollment")
records = list(loader.iter_records(province="贵州", year=2026))
for m in aggregate_by_school(records, total_candidates=200000):
    print(m.school, m.rank_percentile)
```

## 边界与约定

- 位次字段并非所有省都公开（见 `reports/CROWD_DB_D3_P1_0_DATA_SOURCE_SURVEY_2026-09-22.md`）；
  缺失位次时用一分一段表换算后再写入 `min_rank`。
- 数据来源必须为官方（省考试院/政府门户）；`provenance.url` 必须可核验。
- 接入真实数据前，本目录不包含任何 `<省>.json`，`list_provinces()` 返回空。
- 与 crowd_db 的关系：`score_distribution`（官方分数线）+ 本目录（官方投档线）→ 竞争度，
  推荐项的 `frequency` 未来可由本目录派生，届时 `verification_level` 才可能达到 `official`。
