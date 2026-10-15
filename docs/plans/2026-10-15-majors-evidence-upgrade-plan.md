# rankings/employment 证据化升级 + API provenance 透出执行计划（C 方案）

> 编制时间：2026-10-15 · HEAD `01f6b2b`（父 `afd71af`）· 门禁状态：dev-verify exit 0
> 编制依据：本轮只读核验 + 官方来源可达性实测（软科 BCSR / 麦可思 / 教育部学位中心）+ 数据现状统计
> 上游文档：`docs/plans/2026-10-13-review-closure-plan.md`（A/B 已闭环）、`docs/CURRENT_STATE.md`（证据化分层现状）

---

## 0. 结论先行

C 不能一次性全量升级为 `official_release`，因为其中**两类来源的官方可得性根本不同**。按证据分级推进：

| 数据集 | 数量 | 当前标签 | 官方来源可达性（实测） | 可达证据等级 | 升级路径 |
|---|---|---|---|---|---|
| rankings（软科） | 178 | seed_estimated | ✅ `shanghairanking.cn/rankings/bcsr/2024/<code>` HTTP 200，94 个学科榜单全部可解析表格 | **official_release** | P1：映射 + 抓取 + 逐份核验 |
| rankings（第五轮学科评估） | 82 | seed_estimated | ❌ 教育部第五轮评估结果不对外公开（财新 2023-03、多源确认，结果以保密件发至高校） | **只能保持 seed_estimated** | P3：强化 note + 前台明示，不得凑标签 |
| employment（麦可思） | 247 | seed_estimated | ⚠️ `mycos.com.cn` 可达但仅公司介绍页，数据在付费出版物（就业蓝皮书），无公开结构化接口 | **短期 official_release 不可达** | P2：需商务采购授权或改可引用来源；未决前保持 seed_estimated |

同时发现两个**与数据无关但属于门禁缺口**的问题（可立即修，零外部依赖）：

- **GAP-1**：`scripts/check_majors_evidence.py` 已入库（afd71af）但**未接入 dev-verify、未入 CI** → 证据门禁实际不生效。
- **GAP-2**：rankings/employment 文件名代码与 `national/2024.json` 692 专业目录存在漂移：260 份中 129 个代码不在目录（105 个为 K/T 后缀可归一命中，24 个完全不匹配）；employment 247 份中 126 个不在目录。

API 侧已具备的（核验通过，非待办）：`DataProvenance` 模型 + 三个端点（scores/rankings/employment）均已透出 `provenance`，实测返回 `seed_estimated` 真实标签（见 §4 验证证据）。缺的是**测试门禁**与**前端消费**。

---

## 1. 铁律（不可违反）

1. 逐份真实核验官方来源后才升级标签，**禁止批量改日期/改标签凑绿**（CURRENT_STATE.md 明文）。
2. 现有样例数据与官方榜单**已证实严重不符**（080203 材料成型：样例 top1=华中科技大学 A+ 95.8 分；软科官方 2024 材料科学与工程 top1=西北工业大学 前3% 1380 分）。升级标签必须**同步替换数据本体**，只改标签不改数据 = 虚假完成。
3. 第五轮学科评估无公开来源 → 永久保持 `seed_estimated`，note 必须写明"官方未公开，来源为网络整理，仅供参考"。
4. 门禁不得为凑绿放宽成 no-op；任何放宽需配防退化测试。

---

## 2. 任务分解

### P0 · 门禁缺口与契约测试（零外部依赖，优先执行）

| ID | 任务 | 交付物 | 验收命令 / 期望 |
|---|---|---|---|
| C0-1 | `check_majors_evidence.py` 接入 dev-verify（在 docs gate 后） | `scripts/dev-verify.sh` 增一行 | `GAOKAO_SKIP_INSTALL=1 bash scripts/dev-verify.sh` 输出含 `majors evidence gate: PASS` 与分布统计 |
| C0-2 | 同一 gate 接入 CI `ci.yml` | `.github/workflows/ci.yml` | 本地 `python scripts/check_majors_evidence.py` exit 0；CI 步骤名含 majors evidence |
| C0-3 | API provenance 契约测试（3 端点 × 分级语义） | `admin/tests/test_majors_provenance_contract.py` | 断言：① seed_estimated 必带非空 note 且 publisher/source_url 为 null；② official_release 必带 publisher+source_url+verified_by（构造样本验证）；③ 数据文件缺失时返回 404 而非空 provenance 蒙混；④ evidence_level ∈ 三级白名单 |
| C0-4 | 防退化测试：证明 gate 真能抓问题 | 同 C0-3 文件内 | 构造"缺 provenance / bad level / official_release 缺字段"的临时样本 → 门禁 exit 1（用 tmp_path，不污染真实数据） |

### P1 · rankings 软科部分证据化（178 份 → official_release）

| ID | 任务 | 说明 |
|---|---|---|
| C1-1 | 建映射表 `data/majors_catalog/mappings/undergrad_to_bcsr.json` | 92 个本科专业类 → 软科 94 个一级学科代码；多对一允许（如材料类→0805）；人工审核后冻结，映射决策逐条记录依据 |
| C1-2 | 写抓取脚本 `scripts/fetch_bcsr_rankings.py` | 逐学科 GET 软科榜单页 → 解析表格（已验证可解析：2024排名/层次/学校/总分）→ 输出到 `data/majors_catalog/rankings/2024/<major_code>.json` 的 `rankings` 数组（保留 school/rank/tier/score；score 用官方总分） |
| C1-3 | 代码漂移清洗 | 260 份文件名：K/T 后缀归一（105 份）后与 national 匹配；24 份不匹配的逐个人工判定（保留并记录 reason 或删除并记录） |
| C1-4 | 逐份写 provenance | publisher="上海软科教育信息咨询有限公司（软科）"、source_url=该学科榜单 URL、fetched_at=实际抓取日、verified_by="agent:<执行者>"、note 注明"本科专业按专业类映射至一级学科口径" |
| C1-5 | 82 份第五轮评估数据保留但降权 | evidence_level 保持 seed_estimated，note 改为"教育部第五轮学科评估结果未对外公开，本数据为网络整理，仅供参考，不作为录取依据"；考虑在前端对该来源加警示样式 |

### P2 · employment 证据化（247 份，需商务决策）

三条路径，需用户拍板（见 §5 决策点）：

- **路径 A（推荐）**：采购麦可思《就业蓝皮书》数据授权 → 逐份引用 ISBN/页码 → 升 official_release。成本最高但口径最专业。
- **路径 B**：改用教育部直属来源（就业质量年度报告为高校自发布，口径是校级非专业级，可用性有限）→ 覆盖度会下降，可能只能覆盖部分专业。
- **路径 C**：保持 seed_estimated，但前台**强标识**"估算数据"，并在 note 写明"基于公开报道整理，非官方发布"。

### P3 · API/前端透出与测试门禁

| ID | 任务 | 说明 |
|---|---|---|
| C3-1 | provenance schema 入前端类型 | `apps/web/src/lib/api-schemas.ts` 加 `DataProvenance` 定义（现无任何 schema 消费） |
| C3-2 | 专业详情页展示来源徽标 | 消费 `provenance` 渲染：official_release=官方来源（绿色，可点 source_url）；official_derived=官方派生（蓝色）；seed_estimated=估算数据（灰色/警示文案）。用户无感观感验收标准：三个专业各截一图 |
| C3-3 | E2E 断言 | Playwright/前端测试断言徽标渲染与 evidence_level 一致 |

---

## 3. 执行顺序与依赖

```
P0（C0-1..C0-4）→ 门禁先生效，后续数据改动才有护栏
      ↓
P1（C1-1..C1-5）→ 178 份软科数据证据化（最大工作量：映射审核 + 抓取 + 逐份 provenance）
      ↓
P3-1/C3-1/C3-2 → API+前端透出（P1 完成后徽标才有真实分级可显示）
      ↓
P2 → 依赖商务决策，可与 P1 并行筹备
```

每个子项完成后单独提交 + 单独汇报，跑一次 dev-verify。

---

## 4. 已验证事实（本轮实测证据）

| 断言 | 证据 |
|---|---|
| 软科 BCSR 2024 榜单可达 | `curl https://www.shanghairanking.cn/rankings/bcsr/2024/0805` → HTTP 200 / 373,566 B / 0.42s |
| 榜单表格可结构化解析 | 解析出 2024排名/2023排名/层次/学校名称/总分 五列，top1=西北工业大学 1380 |
| 94 个学科代码全部可取 | 索引页 `/rankings/bcsr/2024` 解析出 94 个代码（0101…1403） |
| 教育部第五轮评估未公开 | web_search：财新《高校第五轮学科评估结果缘何不公开》(2023-03-17) + 多源一致；`cdgdc.edu.cn` 返回 412 |
| 麦可思官网可达但无公开数据接口 | `mycos.com.cn` HTTP 200 仅企业介绍；数据在付费蓝皮书 |
| 现有样例与官方榜单不符 | 080203 样例 top1 华中科技大学 A+ 95.8 vs 软科官方 top1 西北工业大学 前3% 1380 |
| API provenance 已透出 | TestClient 实测 `/api/data-query/majors/080203/rankings` 返回 `{"evidence_level":"seed_estimated", "note":"整理/样例数据…"}` |
| 前端未消费 provenance | `grep -rn provenance apps/web/src/` 无结果；api-schemas.ts 无对应定义 |
| majors gate 未入门禁 | `grep check_majors_evidence scripts/dev-verify.sh` 与 `.github/workflows/ci.yml` 均无命中 |
| 代码漂移 | rankings 260 份中 129 个代码不在 national/2024.json（105 个去 K/T 后可命中，24 个不匹配）；employment 247 份中 126 个不在目录 |
| 软科口径差异 | 软科按研究生一级学科排名（如 0805 材料科学与工程），本科专业代码（080203 材料成型）需经专业类映射，非一一对应 |

---

## 5. 需用户决策点

1. **P2 employment 路径**：A 采购授权 / B 换教育部来源（覆盖降级）/ C 保持估算+强标识。
2. **P1-1 映射表审核深度**：92 个专业类映射是否需要逐个附人工依据（更稳、更慢），还是按学科门类批量映射+抽样核验（更快、需接受映射粒度误差）。
3. **第五轮 82 份数据去留**：保留为"网络整理参考"并强警示，还是直接下架（产品上少一类数据但消除误导风险）。

---

## 6. 完成判定（防虚假完成）

C 系列任何一项声称完成，必须同时满足：

- [x] 数据文件已改且 provenance 四要素（publisher/source_url/fetched_at/verified_by）真实可点开核验
- [x] `python scripts/check_majors_evidence.py` 输出目标分布（official_release 687 / official_derived 2450 / seed_estimated 278）且 exit 0
- [x] dev-verify 全绿（pytest 1453 passed + coverage 82.98% + ruff + mypy + 全部 gate）
- [x] API 实测返回新 provenance（`/api/data-query/majors/080901/rankings` → official_release；`/employment` → seed_estimated；真实 8000 curl）
- [x] 前端徽标在真实浏览器渲染且文案分级正确（dev-only 隔离预览 `/__preview/provenance`，chrome 实测三级徽标 82×22px 可见 + 颜色 hue 分级：emerald/blue/amber；生产构建 DCE 不泄漏）
- [x] CHANGELOG + CURRENT_STATE 同步更新

### 6.1 落地记录（2026-10-15 完成）

| 项 | 状态 | 证据 |
| --- | --- | --- |
| P1 数据层 | ✅ 完成 | commit `1603123`/`65d7b31`/`da2f200`；软科 94 学科 687 份升 official_release |
| P2-1 employment 强警示（路径 C） | ✅ 完成 | commit `c65e2ab`；194 份 note 统一估算警示 |
| P2-2 多源交叉验证 | ✅ 完成 | commit `f239125`；计算机类 +11.6pp 偏差量化 |
| P3 前端来源徽标 | ✅ 完成 | commit `79cf3c1`；ProvenanceBadge 三级 + MajorsPage 接线 |
| 真实浏览器视觉验收 | ✅ 完成 | dev-only `/__preview/provenance` 隔离预览页；chrome 实测（截图 IPC 超时，改用 DOM/bounds 证据：三级徽标各 82×22px、data-evidence-level 正确、live 区显示真实后端官方数据） |

**保留未决（非阻塞，属未来范围）**：
- employment 升 official_release 仍需商务采购麦可思蓝皮书授权（P2 §58，路径 C 已落地不影响当前完成）。
- 第五轮 82 份 `_moe` 保持强警示（用户决策，测试锁定）。
