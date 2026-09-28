# crowd_db subject 键模型重构方案

> 状态：设计 + 实施（2026-09-22）
> 背景：review 发现 `score_distribution.subjects` 对 3+3 / 文理省份仍用
> `物理/历史` 键，语义不适用（北京/上海/天津/浙江/山东/海南；新疆/西藏）。

---

## 1. 问题

- 现有 `score_distribution.subjects` 一律用 `物理` / `历史` 两个键。
- 但：
  - **3+3 综合改革**（京/沪/津/浙/鲁/琼）：不分文理，官方按"综合/一段线/本科批"划线；
    物理/历史键语义错误（常被填成同值或 0）。
  - **文理分科**（新疆/西藏）：官方按文科/理科（或文史/理工）划线。
  - **3+1+2**（其余 23 省）：物理/历史键正确。

## 2. 目标模型

新增 `score_distribution.mode`：

| mode | 省份 | subjects 键 |
|---|---|---|
| `phys_history` | 3+1+2 省份（另 23 省） | `物理` / `历史` |
| `comprehensive` | 北京/上海/天津/浙江/山东/海南 | `综合` |
| `arts_science` | 新疆/西藏 | `文科` / `理科`（西藏用`文史`/`理工`） |

每科仍含 `bachelor_score_line` / `score_line_at_600` / `benchmarks` 等字段。

## 3. 迁移映射（本次实施）

- 3+3 省：合并为单键 `综合`：
  - 北京 429 / 600+ 12682；上海 403 / 626；天津 458 / 10077；
  - 浙江 494（一段线，非本科）；山东 442 / 30192；海南 479（标准分）。
- 文理省：
  - 新疆 `文科`=451、`理科`=468；
  - 西藏 `文史`=330、`理工`=300（本科一批 A 类）。
- 其余 23 省：`mode: phys_history`，键不变。

## 4. 兼容与代码影响

- 代码层经核查**无任何模块读取 `score_distribution.subjects`**
  （仅数据与文档/测试引用），故重命名风险低。
- 新增读侧归一化辅助（供未来消费方使用）：
  `data/crowd_db/risk_report.py::normalize_subjects(score_distribution)`
  统一返回 `{mode, labels}`，兼容旧 `物理/历史` 键。
- 更新测试与文档口径。

## 5. 验收

- `python -m data.crowd_db.quality_summary --human` 不报错。
- 3+3/文理省 JSON 使用新键 + `mode`；3+1+2 省有 `mode: phys_history`。
- 归一化辅助对两种键都返回一致结构。
- `dev-verify` 通过。

## 6. 边界

- 本次不改变 `quality_level` / `verification_level` 判定。
- 若未来引入消费 `subjects` 的功能，应统一走 `normalize_subjects`。
