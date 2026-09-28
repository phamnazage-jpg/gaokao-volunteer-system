# data/enrollment — 官方投档/录取数据（D3-P1 骨架）

> 状态：**骨架（无真实数据）**。用于接入各省官方「院校投档线 / 录取最低分」，
> 反推竞争度，替代/佐证 crowd_db 的 LLM 推荐汇总。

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
      "batch": "本科批",
      "subject": "物理",
      "major_group": "101",
      "min_score": 520,
      "min_rank": 31234,
      "plan_count": 120
    }
  ]
}
```

字段说明见 `models.EnrollmentRecord`。

## 代码骨架

- `models.py`：`EnrollmentRecord`（校验 + dict 往返）
- `loader.py`：`EnrollmentLoader`（list_provinces / load_province / iter_records）
- `competition.py`：`rank_percentile` / `score_lift` / `competition_index` / `aggregate_by_school`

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
