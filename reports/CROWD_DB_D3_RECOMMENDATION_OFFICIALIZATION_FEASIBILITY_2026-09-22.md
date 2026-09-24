# crowd_db D3「推荐项官方化」可行性评估（2026-09-22）

> 结论：**推荐项无法官方化**。官方考试院不发布"推荐院校/扎堆热度"数据，
> 现有 `score_ranges/recommendations` 只能保持 `manual_summary`。
> 已实现守卫：`official` 必须覆盖推荐项，因此当前 31 省**不可能**达 `official`，
> 只能停在 `cross_checked`（部分官方核验）。这不是缺陷，而是诚实边界。

---

## 1. 推荐项到底是什么

`data/crowd_db/<省>.json` → `score_ranges[].recommendations[]`：

```json
{
  "name": "长沙民政职业技术学院",
  "major": "社会工作",
  "frequency": 3,
  "platforms": ["千问", "元宝", "百度"],
  "predicted_increase": 10,
  "alternatives": [{"name": "...", "major": "...", "score": 88}],
  "subject_requirements": {...},
  "program_type": "..."
}
```

- 顶层 `source` 明确写着来源：**「千问/元宝/百度/豆包 公开推荐汇总（手动整理）」**。
- `frequency` = 被这些 LLM 平台提及的次数；`platforms` = 提及平台。
- 它是**对"哪些院校/专业可能扎堆"的估计**，不是官方发布。

## 2. 为什么无法官方化

- 省级考试院/阳光高考发布的是**录取控制分数线、一分一段、投档线/录取结果**，
  **不发布**"推荐院校""扎堆热度""平台提及次数"。
- 因此不存在能把 `frequency/platforms/predicted_increase` 映射到官方文档的来源。
- 强行把某个官方投档线文档挂到推荐项上，属于**伪造核验**，违反项目"不做假"原则。

## 3. 本轮已落地的诚实处理

1. `verification_level` 语义：`official` = 顶层官方发布 **且** 证据覆盖推荐项；
   否则最高只能 `cross_checked`。
2. 新增 `evidence_covers_recommendations()`（`data/crowd_db/risk_report.py`）：
   只有 `fields_verified` 含 `score_ranges`/`recommendations` 才可能 `official`。
3. 门禁 `scripts/check_crowd_db_official_evidence.py` 新增规则：
   **声明 `official_release` 但证据未覆盖推荐项 → FAIL**。
4. 结果：31 省证据覆盖的是 `score_distribution`（分数线/600+），
   推荐项明确仍为人工 → 全部 `cross_checked`。
5. `official_evidence.note` 已逐省标注口径（含 3+3 省）。

## 4. 如果未来想提升推荐项可信度的可选路径

| 选项 | 做法 | 可行性 |
|---|---|---|
| **P1 官方数据反推** | 用官方**投档线/录取位次**统计，重新计算"竞争度"指标，替代 LLM 平台频率 | 中：需接入官方投档/录取数据（当前未接入），且"热度"不等于"投档线" |
| **P2 多源交叉** | 用多个独立公开来源交叉，标注 `cross_checked` | 中：仍非官方，只能算部分核验 |
| **P3 明示估计** | 保持 `manual_summary`，在产品侧明确文案"基于公开讨论的估计，非官方" | 高：立即可行，纯文案/字段标注 |
| **P4 下线推荐项** | 不对外展示未核验推荐 | 高：最保守 |

- 推荐组合：**P3（立即）+ P1（中期）**。P1 需要新增"官方投档/录取数据集"，属独立项目。
- 在 P1 落地前，推荐项的 `verification_level` 应始终视为 `manual`，
  省份整体最高 `cross_checked`。

## 5. 对文档与产品的影响

- `data/crowd_db/SCHEMA.md` §6.6：`official` 判定追加"证据须覆盖推荐项"。
- 对外表述：31 省为「A级（数据充分），部分官方核验（分数线官方；推荐为公开讨论估计）」。
- 产品侧建议补一句免责："推荐/扎堆提示基于公开讨论自动汇总，非官方发布，仅供参考"。

## 6. 待确认

1. 是否采纳 **P3 文案**（在产品/报告中对推荐项加"非官方估计"免责）？
2. **P1（官方投档/录取数据接入）** 是否立项？这是让推荐项具备可核验性的唯一根本路径。

---

## 7. P3 免责文案已落地（2026-09-22）

- 新增常量 `data/crowd_db/risk_report.py::RECOMMENDATION_DISCLAIMER`：
  「推荐/扎堆提示基于公开讨论（大厂 AI 平台）自动汇总的估计，非官方发布，仅供参考；
  最终填报请以各省教育考试院官方信息为准。」
- 输出点接入：
  - `render_risk_table()`（CLI/纯文本）追加免责声明
  - `AuditService.build_report_payload()` 增加 `crowd_risk_disclaimer` 字段
  - `skills/gaokao-audit/templates/audit_report.html` 扎堆风险区块新增免责段落；
    「审核方法说明」标注扎堆风险为"非官方发布，仅为估计"
- 测试：`test_risk_report.py` 与 `test_report_generator.py` 新增断言。
- 验证：`dev-verify` exit 0（1289 passed）。

P1（官方投档/录取数据反推竞争度）仍待立项。
