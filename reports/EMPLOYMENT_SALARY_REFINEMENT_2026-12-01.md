# 就业评价维度与薪资分位完善报告（2026-12-01）

## 一、目标与结论

用户要求「继续完善就业信息、薪酬等」。本轮先复核薪酬是否真的不可结构化，再把能核验的新维度接入，并把已有薪资数据在 UI 中完整呈现。

| 诉求 | 结论 |
|---|---|
| 专业级薪资绝对值 | **仍不可得**：官方不发布，学职平台只有指数 PNG；不伪造 |
| 薪酬指数数值 | **仍不可结构化**：复核确认只有 `imgId`，无数值字段；维持不 OCR 结论 |
| 更多官方就业维度 | ✅ 接入 `basicVo` 学生评价（含样本量），770 份文件覆盖 |
| 薪资分位展示 | ✅ 展示既有 194 份估算数据的 P25/P50/P75/P90，与估算警示同时出现 |

## 二、薪酬复核：维持"不采集"结论

重新抓取 080901（计算机科学与技术）详情页，穷举全部内嵌 JSON 键：
`resultJson`、`basicVo`、`byfzVo`、`specDistributions`、`zttjList`、`zyjdInfo`、
`employment`、`occList`、`expOccList`、`advances` 等。

- `byfzVo.salaryImgVo` 实测只有 `imgId`、`showColorDesc`、`statsByXk`，**没有任何数值字段**；
  薪酬图是 860×260 PNG、34 省柱状图、柱顶无数据标签。
- `basicVo` 只有学生评价分（就业 / 综合 / 教学质量 / 办学条件）与评价人数，语义是**学生评价**，
  不是薪资，也不是就业率。
- 既有评估 `docs/majors/EMPLOYMENT_CHART_OCR_ASSESSMENT.md` 的三条否决理由（精度不达标、
  语义错位、商业使用未授权）依然成立，已在文末追加 2026-12-01 复核留痕。

因此**未写入任何薪酬数值**，只记录 `salary_index_scope` 口径标记：
本专业 203 份 / 专业类 310 份（`statsByXk=true` 表示平台因样本不足回退到专业类）。

## 三、新增官方评价维度

新脚本 `scripts/enrich_employment_ratings.py`：

- 输入：770 份既有 `employment_official/2024/*.json`，从 `provenance.source_url` 解析
  `specId`，重抓详情页，提取 `basicVo`；
- 输出：`official.rating`，含
  `employment` / `overall` / `teaching_quality` / `school_condition`
  四类 `{score, sample_count}`，以及 `survey_year`、`salary_index_scope`；
- 质量规则：`total <= 0` 或评分非法的项**不写入**，避免"有分数无样本"的误读；
  单专业失败不中断；成功才原子替换文件；默认 dry-run，`--apply` 写盘。

结果：770/770 抓取成功、0 错误。770 份文件带 `rating` 字段，其中 **515 份有有效就业评价样本**
（其余 255 份平台评价人数为 0，不写空评分）。示例（080901）：
就业评价 4.0 / 5（137,056 条）、综合 4.1 / 5（145,246 条）、调查年份 2025。

API `OfficialEmploymentMetrics` 与前端 zod schema 均新增 `rating`；详情页官方区展示
「就业情况评价：{score} / 5 · {count} 条评价（学生评价，非就业率）」。

## 四、薪资分位展示（估算区）

既有 `employment/2024/` 194 份 `seed_estimated` 含 `salary_p25/p50/p75/p90`，
此前 UI 只展示平均起薪。本轮新增分位展示：

```
薪资分位（估算）：P25 ¥8500 · 中位数 ¥11500 · P75 ¥17000 · P90 ¥25000
```

该块位于估算区，与 `seed_estimated` 强警示「待官方来源核验」同时可见，
不与官方评价维度混排，也不改变任何 `evidence_level`。

## 五、历史错挂修正

契约测试 `test_official_files_are_identity_consistent` 发现：
`employment/2024/080807T.json` 的 `major_name` 是「智慧海洋技术」，
而国家目录（2024/2026 版）中 `080807T` 是「工业智能」，
「智慧海洋技术」的正确代码是 `081905T`。这是既有估算文件错挂，
昨日补入的官方数据反而是正确的。

处理：将错挂估算文件更名为 `data/majors_catalog/employment/2024/081905T.json`，
代码与名称、国家目录三方一致；`080807T` 保留昨日补入的工业智能官方数据。
估算文件总数仍为 194 份。

## 六、验证结果

| 项目 | 结果 |
|---|---|
| `data/majors_catalog/tests` | **45 passed**（新增学生评价门禁 1 项） |
| `admin/tests/test_majors_provenance_contract.py` | **13 passed**（错挂修正后恢复） |
| `MajorsPage.test.tsx` | **6 passed**（新增薪资分位、评价维度断言） |
| 前端全量 `vitest run` | **88 files / 357 passed**（原 356 + 新增 1） |
| `tsc --noEmit` | 0 error |
| ruff | All checks passed |
| `check_majors_evidence.py` | PASS（official_derived 2,450 / official_release 2,846 / seed_estimated 276） |
| 文档一致性门禁 | ok |

## 七、遗留

1. 专业级薪资绝对值、薪酬指数数值仍无官方结构化来源；如需补齐，只能走
   麦可思商业授权或向平台申请书面授权，不能通过 OCR 或改证据等级凑数。
2. 770 份中 255 份平台评价人数为 0，没有学生评价分，属正常缺口，已留空。
3. 194 份 `seed_estimated` 薪资分位仍无 source_url，展示时已带强警示，
   不作为录取或就业决策依据。
4. 本轮所有改动仍在工作区，未提交 git。
