# rules/\_truth

本目录由 `python -m scripts.migrate_province_rules_to_truth` 生成并作为 Phase 1 的规则真相源基线。

结构:

- `national.yaml` — 全国通用规则基线
- `province/*.yaml` — 各省 2026 规则基线

当前策略:

- 先从旧 `scripts/gaokao-checker` 的 `PROVINCE_RULES` 一次性迁移
- 后续每次规则更新都必须同步 `source_evidence_id`、`last_verified_at` 与版本号
- 当前 truth 文档顶层必须显式包含 `version` 与 `last_verified_at`

新鲜度窗口:

- 默认 90 天；超过窗口仍标记为 `active` 的规则会被 `rules verify` / `doctor` 判为 stale
- 可用环境变量 `GAOKAO_RULE_MAX_AGE_DAYS` 覆盖窗口（例如按考试年度放宽），避免 90 天硬阈值到期后门禁自动变红
- `2026-09-20` 做过一次统一续期（`last_verified_at` 由 2026-06-17/18 续到 2026-09-20），属结构性复核/续期记录，不代表逐条官方原文重新核验；逐条核验仍以 `source_evidence_id` 指向的证据文件为准
