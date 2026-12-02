# 就业信息完善报告（2026-11-30）

## 一、本轮目标

延续 2026-11-29 的就业扩展（`employment_official/2024/` 769 份），针对报告中列出的三项遗留问题做收口：

1. 2026 目录中仍有 117 个专业无官方就业数据——是否有可补的真实数据？
2. 208 份满意度样本量偏小——前端是否给出置信度提示？
3. 学职平台目录缓存被 `.gitignore` 忽略——批量扩展是否可复现？

## 二、缺口复核：只补真实数据，不编造

### 2.1 方法

以 `national/2026.json`（883 专业）与 `employment_official/2024/` 的代码集合做差集，得到 117 个缺口；
再用 `data/cache/xz_catalog.json`（1,778 条）按**专业名称**匹配（学职平台存在年际代码漂移），
得到 28 个"平台有目录条目但无落盘数据"的候选。

对这 28 个候选重跑 `scripts/fetch_xz_speciality.py --names-from ...`，输出到临时目录逐个检查实质维度。

### 2.2 结果

| 类别 | 数量 | 处理 |
|---|---|---|
| 重试后有实质数据 | 1（`080807T` 工业智能） | 补入 `employment_official/2024/` |
| 平台目录有条目但无实质数据 | 27 | 不写盘，保持留空 |
| 平台目录无对应条目 | 89 | 无法获取，保持留空 |

`080807T` 工业智能的实际数据：

- 就业满意度 5.0 / 5，**样本量仅 6**（4 所院校有数据）——属于低样本，必须提示；
- 从业方向 14 条（软件工程师 10.2%、硬件工程师 5.8% 等）；
- 考研方向 4 条（光学工程、控制科学与工程、系统工程、计算机科学与技术）；
- `direction_scope = 自动化类`：从业方向因样本不足回退到专业类口径，非真正专业级数据，
  前端已有回退说明，本轮新增的低样本提示会同时出现。

**最终覆盖**：770 份 `official_release`，占 2026 目录 **767/883（86.9%）**。
官方数据仍不含专业级直接就业率与薪资绝对值（官方不发布），未以估算冒充。

## 三、低样本置信度提示

- 变更前：满意度展示为 `{score} / 5 · 样本 {count}`，小样本与大样本视觉权重相同，易误读。
- 变更后：`MajorsPage.tsx` 对 `0 < sample_count < 30` 追加醒目提示
  （`text-amber-600` / 深色模式 `text-amber-300`，`data-testid="major-detail-employment-low-sample"`）：
  - 中文：「样本量仅 {count} 份，评分波动较大，请谨慎参考。」
  - 英文：「Only {count} samples — treat this score as low confidence.」
- 大样本不展示该提示，避免噪声；既有 `direction_scope` 回退说明保留，两者可并存。
- 数据层新增门禁：每条满意度记录必须携带正整数 `sample_count` 与非空 `weighted_avg`，
  确保前端判断有可靠依据，不会因样本量缺失而漏提示。

## 四、可复现性

`data/cache/xz_catalog.json` 被 `.gitignore` 的 `/data/cache/` 规则忽略，重抓必须联网且
无法回溯当时的目录版本。本轮将 2026-10-15 抓取的目录快照版本化为：

```
data/majors_catalog/cache/xz_catalog_2026-10-15.json   # 1,778 条专业代码 → specId
```

格式与 `fetch_xz_speciality.py --catalog-cache` 的既有输入完全兼容，可直接离线重放；
门禁测试校验快照存在、条目数 ≥ 1,700 且每条都有 `specId` / `zymc`。

## 五、验证结果

| 项目 | 结果 |
|---|---|
| `data/majors_catalog/tests` | **44 passed** |
| `check_majors_evidence.py` | PASS（official_release 2,846 / official_derived 2,450 / seed_estimated 276） |
| `MajorsPage.test.tsx` | **5 passed**（含新增低样本提示、大样本无提示） |
| 前端全量 `vitest run` | **88 files / 356 passed**（原 355 + 新增 1） |
| `tsc --noEmit` | 0 error |
| 文档一致性门禁 | ok |
| 文档同步 | METADATA / SCHEMA / CURRENT_STATE / MAJOR_DATA_SOURCE_OF_TRUTH / CHANGELOG v2.1.20 |

## 六、遗留

1. 116 个专业仍无官方就业数据，绝大部分为 2026 新增专业、小语种、公安/军事类，
   官方平台确实无毕业生跟踪数据；保持留空，待后续年度平台收录后再增量重跑。
2. 薪酬指数、升学指数、就业省份分布在学职平台仅为 PNG 图表，无结构化数值，未采集。
3. `employment/2024/` 的 194 份 `seed_estimated` 仍无 source_url；
   不应通过修改 `evidence_level` 凑绿，待采购麦可思等官方数据后升级。
4. 本轮所有改动仍在工作区，未提交 git。
