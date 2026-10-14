# 2026-10-13 Review 问题收口执行计划（系统化 · 可验证）

> 依据报告：`reports/REVIEW_REPORT_2026-09-21_COMPREHENSIVE_E2E_AND_PRODUCTION_READINESS.md`（§3 问题清单、§8 第二轮、§10–§16 修复回写）
> 报告基线 `89314d3`；编制本计划时 HEAD `cf9bbe7`
> 编制依据：2026-10-13 只读核验 + 门禁实跑（dev-verify / 前端三件套 / 工具链预验证），结论见 §1

---

## 0. 目标与范围

把核验后仍**未闭环**的项做成可执行、可验收、可回归的任务；每项绑定"可执行验收命令 + 期望输出 + 回归测试"。
本计划不重复已闭环项；§4 给出"为什么这些修复可彻底闭环"的可行性预验证与不可本地闭环边界。

---

## 1. 计划输入：本轮核验结论

### 1.1 已闭环（不再排期，仅回归保护）

C1 省份缺失优雅报错 · C2 share 测试真断言 · C3 critical 覆盖率 ratchet · C4 crowd_db 双轴 + official_evidence（31/31） · C5 LLM 门禁真实条目数 + 豁免 · C6 `checks_executed` 动态 ·
H2 退款本地一致性 · H3 intake PII 加密 · H4 上传上限 413 · H5 Python 依赖（PyJWT 2.14.0 / cryptography 50 / weasyprint 70） · H6 real-backend smoke 断言重写 · H7 Lighthouse 配置 ·
M2 备份 GPG 加密 · M5 手机号 HMAC + v5 迁移 · M6 匿名化/硬删除 · M7 容器非 root · M8 JWT httpOnly cookie + `/logout` + 前端 token 不落 localStorage · M9 迁移 flock · M10 `BEGIN IMMEDIATE` · M11 安全响应头 + 生产禁 docs · M12 SPA 托管 · M13 全局异常告警 ·
追加轮 H-2 review/poster 会话隔离 · M-13 路径穿越 · M-8 prod 剥离 detail · M-9 cookie Secure · M-5 退款 TOCTOU ·
F-H1 401/过期登出 · F-H2 登出清 QueryCache · F-H3 图表懒加载 · F-H4 错误文案双语 ·
门禁：前端覆盖率阈值、web-ci 触发含 `admin/**`、`check_repo_artifacts` 入 CI、Chromatic workflow 侧 false。

### 1.2 未闭环（本计划范围）

| ID | 问题 | 证据（HEAD cf9bbe7） | 影响 |
|---|---|---|---|
| H-1 | 幂等回放 IDOR：匿名同 key 回放他人订单并重签 portal token | `admin/routes/web_public.py:294-301`（无身份校验）、`:311`（无条件签发）、`data/orders/public_flow.py:95`（external_id 只含 key）、`data/orders/schema.py:70` | 泄露受害者 order_id/checkout_url/portal token（30 天全权凭证） |
| H1 | 业务 `/api/*` 无鉴权（20 端点仅 cookie 会话隔离，14 端点完全匿名） | `admin/routes/sprint3_api.py:89` 无 router 依赖 | 匿名可写自己的会话命名空间；容量/DoS 已缓解，鉴权未收口 |
| L-1 | `mask_phone` 短号假修（7/8 位仍泄露全部数字） | `data/orders/masking.py:54-60`，实测 `1234567 → 123***4567` | PII 保护不达标 |
| M-2 | 公开下单限流器无锁（登录限流已加锁） | `admin/routes/web_public.py:71-104` vs `admin/routes/auth.py:30` | 并发下计数失真/竞态 |
| L-2 | LLM prompt 未做注入清洗（aec1935 声称已做） | `data/llm/prompts.py` 直接拼接 `existing_plan` 等自由文本 | 提示注入面 |
| ENV-1 | Node 24 下前端测试红（本机默认） | HEAD：Node24 = 4 failed（`PosterPreviewPage`，MSW/undici 跨 realm AbortSignal）；Node22 = 335 passed | 本机"门禁绿"不可复现；CI 固定 node 20 |
| M3/B7 | 供应链扫描缺失（pip-audit/pnpm audit/trivy/dependabot 全无）+ 主 Dockerfile 不入 CI | `.github/workflows/{ci,web-ci}.yml`；`ci.yml:85` 仅 poster 镜像 | 依赖带病上线无门禁 |
| CHR | Chromatic 仍可能永不失败 | `apps/web/chromatic.config.json:6` `exitZeroOnChanges:true` + `apps/web/package.json:18` flag | 视觉回归门禁无效 |
| M1 | prod compose 未强制 `GAOKAO_ENV=prod`，且单文件不可用 | `docker-compose.prod.yml:1-11`；基座 `docker-compose.yml:12` `GAOKAO_ENV: ${GAOKAO_ENV:-dev}`；实测合并渲染 `GAOKAO_ENV: dev` | 漏设即回落 dev 弱密钥，prod fail-closed 全部跳过 |
| M2b | 备份仍打包 `.env`/secrets、无异地 | `scripts/backup_snapshot.sh:187-189`（复制）、`:195-201`（GPG 可选） | 快照泄露密钥；同机备份无主机级容灾 |
| M7b | 容器无资源限制 | `docker-compose*.yml` 无 `mem_limit/cpus/deploy.resources` | 资源耗尽风险 |
| TST-1 | crowd_db 档位阈值测试永久 skip | `data/crowd_db/tests/test_high_trust_thresholds.py:106/129/145` | 门槛断言从不执行 |
| TST-2 | 3 处硬编码 `.venv/bin/python` | `tests/test_audit_engine_contract.py:64`、`tests/test_backup_restore_service_level.py:167/191` | 脱离 dev-verify 即失败 |
| TST-3 | `dev-verify` help 文案 "8 tests" 与实际 1 项不符 | `scripts/dev-verify.sh:186-189` vs `:32-34` | 文档失真 |
| GOV-1 | `check_repo_artifacts` 无 `--ignored` | `scripts/check_repo_artifacts.py:14`；当前 ignored 378 项（296 属 poster/test-results/.tmp） | 残留物无法被门禁发现 |
| GOV-2 | `rules/_evidence` 复核日期不被 verify 校验 | `data/rules/loader.py:222-263`、`_evidence_file_is_complete:492-503`；证据内 "下次复核时间" 多为 2026-07-15/20 | 过期证据被静默接受 |
| DOC-1 | 文档自相矛盾 5 处 | 部署清单 `:288` 视觉验收 PASS vs `REVIEW_REPORT_2026-07-07_SYSTEMIC_REVIEW.md:905` BLOCKED；`LEGAL_PRIVACY_BASELINE.md:158-160`/`PRIVACY_POLICY_DRAFT.md:1-8` 称已生效已挂载 vs `/privacy` 404；`README.md:266-267` crowd_db 27 省 vs 实际 31；`docs/CURRENT_STATE.md:3-4,22` 过时（仍列 H7 未修）；`CHANGELOG.md:7` 停在 2026-09-20 | 治理漂移 |
| FE-M | 前端遗留 6 项 | 焦点陷阱缺失、`PlanDetailPage.tsx:35-51` 不渲染志愿项、`PortalPage.tsx:122` `/portal/full` 死链、`useChatMutations.ts:74` 绕过 apiClient、`DataQueryForm.tsx` 无校验、`PlansPage.tsx:32` 原生 `<a>` | 功能/可用性缺陷 |
| M14 | `web_public.py` 仍 1620 行未拆分 | 行数实测 | 可维护性 |
| SEC-1 | `.git/config` 内嵌明文凭据（2 个 remote） | `.git/config:9,13` | 本地凭据暴露 |
| OBS | 无 metrics/tracing；`/health` 混合 liveness/readiness | `admin/routes/health.py:77-103` | 可观测性缺口 |
| EXT | B1–B11 线上验收（真实支付/域名/流量/告警收件/异地备份/密钥轮换/视觉验收/法务正式版）+ 真实渠道退款 API | 见报告 §4；`docs/PRODUCTION_DEPLOYMENT_CHECKLIST_2026-06-15.md` 未勾选项 | 不可本地闭环 |

---

## 2. 完成定义（DoD）与验证协议

- **DoD-1** 每项修复必须给出"可执行验收命令 + 期望输出"（§6 速查表）。
- **DoD-2** 行为类修复必须 **RED→GREEN**：先加失败测试/门禁并留存失败输出，再修复转绿。
- **DoD-3** 门禁类修复必须接入 CI（`.github/workflows/*`），仅本地脚本不算完成。
- **DoD-4** 不可本地闭环项转"证据清单 + 采集步骤"，标 `EXTERNAL`，不得计入本地完成。
- **DoD-5** 每个 wave 退出条件：`GAOKAO_SKIP_INSTALL=1 bash scripts/dev-verify.sh` exit 0（含新增门禁）+ 前端 `typecheck/lint/test:coverage/build`（Node 22）+ 该 wave 新增测试全绿。

---

## 3. 任务清单

### Wave 0 — P0（安全与真实缺陷，先修）

**T0-1 幂等回放 IDOR（推荐方案 b，必要时叠加 a）**
- 修复（b）：`admin/routes/web_public.py:297-301` 取回 `existing` 后，规范化比对请求 `customer_phone`/`customer_wechat`（可选 `candidate_name`）与既有订单；不一致 → `409`，**保证不进入 `:311`**（不签发 token、不回传 checkout_url）。
- 可选（a）：`data/orders/public_flow.py:95` external_id 增身份摘要段 `idempotency:<identity_digest>:<key>`（需历史数据兼容说明，旧 key 不再回放）。
- 验收：新增 `admin/tests/test_public_order_replay_identity.py`：
  1) 异身份 + 同 key → 409 且响应无 `portal_status_url/checkout_url`（**当前为 201 + 受害者 token，RED 可复现**）；
  2) 同身份 + 同 key → 201 且 order_id 与首次相同（防回归）。
- 残留风险：联系方式属知识因子而非秘密；若需更强，叠加方案 (a) 或对 idempotency_key 加服务端签名（超出本 wave）。

**T0-2 业务 `/api/*` 鉴权口径（需产品决策）**
- 事实（本轮量化）：37 端点 = 20 cookie 会话（自动发号，非鉴权）+ 14 匿名 + 3 `require_role('admin')`；前端仅 `/admin/*` 受 `RequireAuth`，`/`、`/plans*`、`/consultations`、`/share`、`/data-query`、`/review`、`/poster`、`/portal/:token` 均为公开路由；9 个契约测试断言匿名 200。
- **方案 A（推荐，产品定位=匿名可用）**：不引入强鉴权；改为 ① 对状态型端点加 per-sid + per-IP 速率限制；② 文档明确声明"匿名可用、非鉴权、非账号体系"；③ 删除纯 stub 端点（`/api/llm/{provider}/enhance`、`/api/llm/enhance/{plan_id}/status`、`/api/assessment`，均无页面消费方）。
- 方案 B（账号制）：20 个状态型端点改需登录（cookie/Bearer 二选一并统一），公开读端点（data-query 7 个、`/api/llm/config`、`portal/share-link stats`）保留；代价：8 个公开页面加 `RequireAuth` + 9 个契约测试改带凭据 + 4 个 admin 页面（Bearer）与 cookie 体系耦合。
- 验收：A → 429 生效测试 + 文档更新；B → 匿名 401 用例 + 9 测试通过 + 前端 E2E 绿。
- **决策点：是否维持"匿名可用"（影响 A/B 选择与前端改造范围）。**

**T0-3 `mask_phone` 短号**
- 修复：`data/orders/masking.py:54-60` 后缀封顶 `suffix = min(4, max(1, len-6))`，保证 ≥3 位被替换（预验证：`1234567→123***7`、`12345678→123***78`、`13812341234→138****1234`）。
- 验收：`data/orders/tests/test_masking.py` 增参数化用例：len 7/8/9/11 断言 `len(去星)<len(原)` 且 `*` ≥3。

**T0-4 公开下单限流器并发安全**
- 修复：`admin/routes/web_public.py:71-104` 全路径加 `threading.Lock`（对齐 `admin/routes/auth.py:30`）。
- 验收：`admin/tests/test_public_order_rate_limit.py` 增并发用例（`ThreadPoolExecutor` 50 并发，断言无异常、超限次数符合上限）。

**T0-5 Node 24 兼容（ENV-1）**
- 修复：新增 `.nvmrc`（`22`）；`package.json` engines 收紧为 `">=20 <=22"`；`INSTALL.md` 注明"前端测试需 Node 20/22（CI=20）；Node 24 下 msw/undici 跨 realm AbortSignal 导致 4 例失败"。可选：升级 vitest/msw 以支持 24（独立评估）。
- 验收：Node 22 下 `vitest run --coverage` 全绿（**已实测 335 passed**）；CI（node 20）保持绿。

**T0-6 LLM prompt 注入清洗（L-2）**
- 修复：`data/llm/prompts.py` 新增 `sanitize_user_text()`（长度截断 + 指令性标记剥离 + 以数据块包裹），全部拼接点调用。
- 验收：新增 `data/llm/tests/test_prompt_sanitization.py`：注入样例（"忽略以上指令…"、10k 超长、含 ```` ``` ````/XML 标签）断言输出不含原始指令块、数据语义保留。

### Wave 1 — P1（门禁与工程）

**T1-1 CI 供应链门禁（M3/B7）**
- `ci.yml` 增步骤 `pip-audit -r requirements-admin.txt`（预验证：本地 `pip-audit 2.10.1` 实测 **No known vulnerabilities found**，11s）；`web-ci.yml` 增 `pnpm audit --audit-level=high`（当前基线 1 dev-only critical + 34 high，先修/白名单再阻断）；新增 `.github/dependabot.yml`；`ci.yml` 增主 `Dockerfile` 构建。
- 验收：PR 上引入已知漏洞 → 步骤红；恢复正常 → 绿。

**T1-2 Chromatic 真门禁（CHR）**
- `apps/web/chromatic.config.json` `exitZeroOnChanges:false`；移除 `apps/web/package.json` 的 `--exit-zero-on-changes`；无 token 时显式 skip 而非静默绿。
- 验收：`grep` 三处一致；有变更的构建必须失败。

**T1-3 产物门禁 `--ignored`（GOV-1）**
- `scripts/check_repo_artifacts.py` 改用 `git status --short --ignored` + allowlist（`node_modules/`、`.venv/`、`dist/`、`coverage/` 等）。
- 验收：清理后（T2-6）门禁绿；人为造一个 `apps/web/test-results/` → 红。

**T1-4 crowd_db 档位阈值测试去 skip（TST-1）**
- `test_high_trust_thresholds.py:106/129/145` 改 fixture 驱动（合成 usable/low/skeleton 样本），保留一条"真实数据当前全 high"的显式断言。
- 验收：dev-verify 中该文件 `0 skipped`（当前 3 skipped）。

**T1-5 `rules/_evidence` 复核日期纳入 verify（GOV-2）**
- `loader.py:222-263` + `_evidence_file_is_complete:492-503` 解析"下次复核时间"并与注入的 today 比较；过期即失败（用户确认：**硬失败**）。
- 验收：新增 fixture（过期/未过期）单测（`tests/test_rules_evidence_layer.py`）；`verify(today=...)` 支持注入日期。
- **数据债（显式登记，未静默放行）**：仓库内 298 份证据的"下次复核时间"已全部过期（2026-06-30 ~ 2026-09-15，主体 2026-07-15/20，当前 2026-10-14）。GOV-2 硬失败下 `rules verify` / `cli doctor` 如实返回 `ok=False`（`overdue_evidence_rule_count=298`）。**续期需真实重新核验官方来源后逐份更新，不得为凑绿批量改日期**；在此之前该红是真实状态的正确反映。

**T1-6/T1-7 细节清理（TST-2/TST-3）**
- 3 处硬编码 `.venv/bin/python` → `sys.executable`；`dev-verify.sh` help 文案与实际忽略数组同步，并在 CI 加一致性断言。

**T1-8 prod compose（M1/M7b）**
- `docker-compose.prod.yml`：强制 `GAOKAO_ENV: prod`（不用 `${...:-dev}`）、补 `image`/`build`（当前单文件 `config` 直接报错）、加 `mem_limit`/`cpus`。
- 验收：`GAOKAO_PAYMENT_PROVIDER=alipay docker compose -f docker-compose.yml -f docker-compose.prod.yml config | grep GAOKAO_ENV` → `prod`（**当前渲染为 dev，已实测复现**）。

**T1-9 备份闭环（M2b）**
- `backup_snapshot.sh:187-189` 停止把 `.env`/`secrets` 明文打进快照（或独立加密 + 单独清单）；增异地目标（`rclone`/`scp` 变量化）；补 DR 演练脚本 + 记录模板（对应 B5）。

**T1-10 探针拆分（OBS 的一半）**
- `/livez` 与 `/readyz` 拆分（`admin/routes/health.py:77-103` 现混合）；`/health` 保留兼容。

### Wave 2 — P2（治理与前端遗留）

- **T2-1 前端 6 项**（`FE-M`）：焦点陷阱（Modal/ShareDialog）、`PlanDetailPage` 渲染志愿项、`/portal/full` 死链、chat stream 走 `apiClient`、`DataQueryForm` 业务校验、`PlansPage` 用 `Link`；每项附测试。
- **T2-2 `web_public.py` 拆分**（1620 行 → 按域拆 routers）。
- **T2-3 文档一致性门禁 + 修正（DOC-1）**：新增 `scripts/check_docs_consistency.py`（断言：视觉验收不得写 PASS 除非证据文件存在；`/privacy`、`/service-terms` 声称挂载必须与路由表一致；crowd_db 省数 = 目录文件数；`CURRENT_STATE` 头部日期/HEAD 不得早于最近修复提交；`CHANGELOG` 顶部条目不得早于最近 feat/fix 提交）；先修 5 处矛盾再入门禁（RED→GREEN）。
- **T2-4 凭据清理（SEC-1）**：`git remote set-url` 去凭据 + 启用 credential helper（需用户确认远端写权限方式）。
- **T2-5 报告修正**：§15 数字（实测 18 省 / 161,297 条，166,083 系安徽重复计入）、PyJWT 版本 2.14.0；报告尾部追加"修复状态索引"（本计划 §1 表）。
- **T2-6 残留清理（GOV-1 前置）**：ignored 378 项（296 目标类）+ `.hermes_test_tmp.txt` + `admin/_tmp_test.txt` + `.tmp/*.db`。

### Wave E — EXTERNAL（不可本地闭环，转证据采集）

| ID | 所需外部条件 | 需产出的证据 |
|---|---|---|
| B1 真实支付 | 支付宝商户凭据/沙箱→正式 | 回调落库截图/日志 + 订单状态与对账一致 |
| B2 域名/HTTPS | 备案域名 + 反代 | `curl -I https://<域>` + 证书链 + 反代配置 |
| B3 真实流量 | 生产环境 | 压测/灰度报告（locust 或真实流量） |
| B4 告警联调 | SMTP/IM 凭据 | 收件箱/IM 收到告警的原始记录 |
| B5 异地加密备份 | 异地存储 | 备份包 + 校验和 + 异机恢复演练记录 |
| B6 密钥台账/轮换 | 运维流程 | 台账 + 一次轮换演练记录 |
| B10 视觉验收 | vision provider key | 重跑记录（替换 BLOCKED 结论） |
| B11 法务 | 法务签字 | 正式版文本 + 前台入口恢复（与 DOC-1 联动） |
| 退款 API | 支付宝凭据 + 排期 | `alipay.trade.refund` 实现 + 真实退款凭证 |

---

## 4. "可彻底修复"论证（可行性预验证）

1. **影响面已量化**（T0-2）：37 端点分类、9 个测试、8 个公开页面、4 个 admin 页面耦合点全部定位到 file:line，方案 A/B 的改造面可精确估算。
2. **幂等修复可判定**（T0-1）：回放链路（`web_public.py:294-311` + `public_flow.py:95` + `schema.py:70` 唯一索引）已完整追踪；方案 (b) 改动点单一（约 6–10 行），无需数据迁移，且能写出 **RED→GREEN** 用例（异身份同 key 当前返回 201+有效 token，修复后 409 且无 token）。
3. **工具链已实测可用**：`pip-audit 2.10.1` 在本机 venv 可直接运行且当前 `requirements-admin.txt` **零漏洞**（CI 接入无阻塞）；`docker compose ... config` 在本机（podman provider）可执行，且当前输出即为缺陷证据（`GAOKAO_ENV: dev`）。
4. **修复公式已在样例上验证**：`mask_phone` 新公式对 7/8/9/11 位输入均满足"至少 3 位被替换且不泄露全部数字"。
5. **环境项有确定解**：Node 22 全绿 / Node 24 4 红已二分定位（MSW+undici 跨 realm AbortSignal），锁定 `.nvmrc` 即闭环，CI（node 20）不受影响。
6. **每项都有永久门禁**：行为类→pytest/vitest 回归；配置类→CI step；文档类→`check_docs_consistency.py`；产物类→`check_repo_artifacts --ignored`。即"修完不会回退"。
7. **诚实边界**：B1–B11 与真实渠道退款依赖外部凭据/基础设施，**本地无法证明完成**；本计划将其转为证据清单（Wave E），不得以本地门禁绿替代。匿名/账号制的产品定位（T0-2）是唯一需要业主拍板的架构决策。

---

## 5. 执行批次

| 批次 | 任务 | 依赖 | 退出条件 |
|---|---|---|---|
| W0-a | T0-1, T0-3, T0-4, T0-6 | 无 | 新增用例 RED→GREEN；dev-verify 绿 |
| W0-b | T0-5, T0-2(A) | 无 / 决策 | 前端 Node22 绿；限流测试绿；文档声明落地 |
| W1-a | T1-1, T1-2, T1-8 | 无 | CI 步骤生效；compose `config` 输出 `prod` |
| W1-b | T1-3, T1-4, T1-5, T1-6, T1-7, T1-10 | T2-6（T1-3） | 门禁无 skip、无 hardcode、help 一致 |
| W1-c | T1-9 | 异地存储决策 | 备份演练记录 |
| W2 | T2-1…T2-6 | W0/W1 | 文档一致门禁绿；ignored 归零 |

---

## 6. 验收命令速查

```bash
# 后端总门禁（含新增回归）
GAOKAO_SKIP_INSTALL=1 bash scripts/dev-verify.sh                    # 期望 exit 0

# 幂等 IDOR
.venv/bin/python -m pytest -q admin/tests/test_public_order_replay_identity.py
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8010/api/public/orders \
  -H 'Content-Type: application/json' -d '{"service_version":"standard","amount_cents":9900,"customer_phone":"13900000002","candidate_name":"B","idempotency_key":"<victim-key>"}'   # 期望 409（修复后）

# 脱敏
.venv/bin/python -m pytest -q data/orders/tests/test_masking.py
.venv/bin/python -c "from data.orders.masking import mask_phone; print(mask_phone('1234567'))"   # 期望不泄露全部数字

# 供应链
.venv/bin/pip-audit -r requirements-admin.txt                       # 期望 No known vulnerabilities found
pnpm -C apps/web audit --audit-level high                            # 期望 0（或白名单后 0）

# 容器
GAOKAO_PAYMENT_PROVIDER=alipay docker compose -f docker-compose.yml -f docker-compose.prod.yml config | grep GAOKAO_ENV   # 期望 prod

# 前端（Node 22）
nvm use && pnpm -C apps/web typecheck && pnpm -C apps/web lint && pnpm -C apps/web test:coverage && pnpm -C apps/web build

# 治理
.venv/bin/python scripts/check_repo_artifacts.py                     # 期望 ok（清理后）
.venv/bin/python scripts/check_docs_consistency.py                   # 期望 ok（修正后）
```
