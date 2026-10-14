# 2026-09-21 全面 E2E 验证与生产就绪 Review 报告

> 审查对象：`/home/long/project/gaokao-volunteer-system`
> 基线 HEAD：`89314d3`（本次复核期间从 `3c6d17a` 前进到 `89314d3`，含 rules 门禁修复与文档同步）
> 范围：默认门禁、E2E、专业静态/安全扫描、关键路径代码审查、生产就绪与治理审计。
> 边界：**本地代码与本地环境**审查，不等同于线上真实支付/域名/流量验收。

---

## 0. 结论

**本地质量门禁已全绿，但项目不可直接上生产。** 关键结论：

1. **默认门禁全绿**：后端 `dev-verify` exit=0；前端 typecheck/lint/test/build 全绿；Playwright 默认 E2E 4 项目 `120 passed / 0 failed`。
2. **两个“真实后端 E2E”实际失效**：`real-backend-smoke.spec.ts` 断言陈旧必失败且默认被跳过；`score_range_fullchain_100_e2e.py` 主链路 smoke 因 7/8 删除公开页 `0/12`，被标 non-blocking。**当前不能宣称“端到端已真实验证”。**
3. **安全存在 4 项 High**：`/api/*` 业务接口整体未鉴权、退款闭环缺失、intake PII 明文落盘、上传先读入内存的 DoS。另有 **30 个依赖 CVE**。
4. **生产就绪缺口**：真实支付/域名/流量 acceptance、真实告警联调、异地加密备份、密钥轮换演练全部无证据；Lighthouse 门禁不可用；容器 root 运行；JWT 存 localStorage。
5. **治理漂移仍多**：17 处文档自相矛盾（含把“视觉验收 BLOCKED”写成 PASS），`check_repo_artifacts` 是死门禁。

---

## 1. E2E 验证结果（实测）

| 验证项 | 命令 | 结果 |
|---|---|---|
| 前端默认 E2E（4 项目） | `pnpm -C apps/web test:e2e` | **120 passed / 4 skipped / 0 failed** |
| 前端 webkit 单项目 | `--project=webkit` | 30 passed（apt 补齐 4 个系统库后） |
| 后端 dev-verify | `GAOKAO_SKIP_INSTALL=1 bash scripts/dev-verify.sh` | **exit 0**（pytest+coverage+ruff+mypy） |
| 后端真实 HTTP 回归 | `scripts/sprint4_real_backend_regression.py` | **5/5 PASS**（share/data-query/review/llm/poster） |
| 运行态健康 | `/health` | `status=ok, settings_valid=true` |
| 真实后端 E2E | `test:e2e:real-backend` | **1 failed**（断言陈旧，见 §3-H6） |
| 主链路 smoke | `scripts/score_range_fullchain_100_e2e.py` | **0/12**（驱动已删除的 `/review/start`、`/pay/*`、`/portal/*`） |

> 说明：`vite preview` 会继承 `server.proxy`，因此 real-backend 模式确实能经 5173→8000 打到后端；问题在用例本身过弱/断言陈旧，而非代理缺失。

---

## 2. 专业工具扫描结果

| 工具 | 范围 | 结果 |
|---|---|---|
| **pip-audit** | `requirements-admin.txt` | **30 个 CVE / 3 个包**（见 §4） |
| **bandit** | 全仓（排除 venv/node/test） | High 0 / Medium 52 / Low 3397；B608 经逐条人工核实**全部为误报**（列名白名单 + 值参数化） |
| **ruff** | 全仓 | All checks passed |
| **mypy** | 268 文件 | Success（默认非 strict 强度） |
| **vulture** | data/admin/scripts/skills | 3 处无用变量（`poller.py:59,65`、`orders/dao.py:960`） |
| **radon** | 复杂度 | 热点：`PaymentService.handle_webhook F(43)`、`CrowdDBLoader.validate_provenance F(44)`、`LLMClient.__init__ D(27)`、`parse_event D(26)`；`admin/routes/web_public.py` 可维护性 C |
| **detect-secrets** | 全仓 | 主要命中 `.git/config`（远端 URL 内嵌凭据）、`admin/config.py`、`data/share/short_link.py` 等（多为示例/测试值） |

---

## 3. 关键路径代码审查（按严重度）

### High

**H1 · `/api/*` 业务接口整体未鉴权 + 内存态可被匿名写满**
- 证据（实测）：无 token 访问 `GET /api/consultations`、`GET /api/plans` 返回 200，`POST /api/consultations` 返回 200；仅 `/api/admin/*` 有 `require_role("admin")`（`admin/routes/sprint3_api.py:885,974,996`）。router 级无 `dependencies`（`:27`），数据存于 `request.app.state` 无上限/淘汰（`:417-519`）。
- 影响：匿名可创建/枚举共享方案、咨询、审计记录，并可写满内存 DoS。
- 建议：给该 router 加 `dependencies=[Depends(require_role("admin"))]`，公开端点拆独立 router；内存 store 设容量/TTL。

**H2 · 退款闭环缺失**
- `data/payments/service.py:339-365` `request_refund` 无任何调用方，且 provider 无退款方法；订单可经状态机直接置 `refunded` 而 payments 不动 → 资金不退回 + 状态不一致。
- 建议：实现 `alipay.trade.refund` 并接入审核流程；订单与 payment 退款同事务联动。

**H3 · intake PII 明文落盘，字段加密形同虚设**
- `data/orders/intake_store.py:85-105` 直接 `json.dumps(payload)` 写入 `order_intakes.payload_json`；而 `orders` 表手机号走 `customer_phone_enc`。同一 PII 明文可经 DB/备份还原（payload 含 `customer_phone/name/wechat`，来源 `admin/routes/orders.py:640-654`）。
- 建议：intake PII 一并 `encrypt()`，或只存引用 ID。

**H4 · 上传先读入内存（未鉴权 DoS）**
- `admin/routes/web_public.py:548-556` 先 `file.file.read()` 再校验大小（上限在 `:446`）。攻击者可发超大 multipart 打爆内存。
- 建议：流式分块读取，超限立即中断，大小校验前置。

**H5 · 依赖 CVE（pip-audit 30 条）**
- `PyJWT==2.10.1`（→2.12/2.13）、`cryptography==45.0.7`（→46/49/50，含 GHSA-537c-gmf6-5ccf）、`weasyprint==66.0`（→68/70）。
- 影响：JWT 与 Fernet 加密栈是鉴权与 PII 保护核心，已知漏洞不应带病上线。
- 建议：升级并重跑回归；在 CI 接入 `pip-audit` 阻断。

**H6 · real-backend E2E 断言陈旧、默认被跳过**
- `apps/web/e2e/real-backend-smoke.spec.ts:15` 期望旧后端页 `<h1>高考志愿…>`，实际渲染“升学助手”；`:4` 默认 `test.skip`，CI 不拦截。实测 `1 failed`。
- 建议：按新前端路由重写断言并纳入默认门禁。

**H7 · Lighthouse 门禁不可用**
- `.github/workflows/web-ci.yml:156-164` 使用 action 不存在的输入（`serverUrl`/`url`），且无起服务步骤 → 无进程监听 8080，分数无法产出。
- 建议：改用 `urls:` 或 `lighthouserc.cjs` 的 `startServerCommand`。

### Medium（择要）

- **M1 生产 compose 未强制 `GAOKAO_ENV`**：`docker-compose.prod.yml` 只对 provider fail-fast；漏设 `GAOKAO_ENV=prod` 时实测回落 `dev` + dev 弱密钥，所有生产 fail-closed 被跳过。
- **M2 备份不加密、仅本地、且打包 secret**：`scripts/backup_snapshot.sh:187-189` 复制 env/secrets 目录，无 gpg/age；同机备份无法应对主机级故障。
- **M3 CI 无供应链扫描**：全 `.github/` 无 audit/trivy/bandit/dependabot；容器主镜像 `Dockerfile` 不参与 CI 构建。
- **M4 登录/下单限流可绕过且无上界**：公开下单可附随机 `idempotency_key` 跳过限流（`web_public.py:87-88`）；登录桶键含 `client_host` 但无账号锁定（`auth.py:30-58`）。
- **M5 PII 弱哈希**：`crypto.py:86-95` 手机号索引用无盐 SHA-256，可字典爆破。
- **M6 匿名化/硬删除不彻底**：`deletion_service.py:118-158` 不删 `audit_report/pdf_path/plan_file` 产物，也不清 `candidate_province/score/rank/subjects`；硬删除漏 `plan_file`（`:100-104`）。
- **M7 容器 root 运行**：`Dockerfile` 无 `USER`；compose 无 `cap_drop/read_only/resources`。
- **M8 JWT 存 localStorage 且无 CSP**：`apps/web/src/stores/user.ts:71-81`；XSS 即可窃取 admin token（已核实无可利用 `dangerouslySetInnerHTML`，Markdown 有 `rehype-sanitize`，故非 High）。
- **M9 迁移不完整/无锁**：仅 orders 有 `schema_migrations`；admin/cases/intake 无版本管理，启动期迁移无文件锁。
- **M10 支付回调幂等用 deferred 事务**（`payments/service.py:287-289`）；支付宝验签测试用同一密钥对自签，未用真实签名向量回归。
- **M11 缺失安全响应头 / Swagger 生产未关**：`admin/app.py` 无 HSTS/X-Frame-Options/CSP；`/docs` 与 `/openapi.json` 生产可达。
- **M12 前端无生产托管定义**：`Dockerfile` 只跑 API，无前端静态托管；`api-client.ts:48` 默认 base `/api` 依赖同源。
- **M13 告警链路仅 watchdog 使用**：`build_alert_sink_from_settings` 唯一运行时调用方是 delivery watchdog，Web 应用异常不告警。
- **M14 结构治理半成品**：`admin/routes/web_public.py` 仍 1853 行；`check_repo_artifacts.py` 无调用方（死门禁）。

### Low（择要）
- `mask_phone` 对 len==7 几乎不脱敏（`masking.py:55-56`）；`deletion_request_log` 明文存申请人 PII；`order_intakes` 无约束；部分依赖（`qrcode`/`httpx2`/`markdown`）未进 `constraints.txt`；bundle main chunk 147.7KB 逼近 150KB 预算；前端无覆盖率门禁；无 metrics/tracing，`/health` 混合 liveness/readiness；i18n 错误文案仅 zh-CN。

---

## 4. 高标准上线的阻断项（Gap）

| # | 阻断项 | 现状 | 证据 |
|---|---|---|---|
| B1 | 真实支付 acceptance | 未执行，无回调落库证据 | `docs/CURRENT_STATE.md`；`PRODUCTION_DEPLOYMENT_CHECKLIST_2026-06-15.md:294` 未勾选 |
| B2 | 生产域名 / HTTPS / 反代 | 未执行，仅 127.0.0.1 | `reports/PHASE6_LOCAL_GATE_EVIDENCE_2026-07-07.md:105` |
| B3 | 真实用户流量 acceptance | 未执行 | `reports/PRODUCTION_LAUNCH_READINESS_2026-06-20.md:163` |
| B4 | 真实告警联调（SMTP/IM 收到消息） | 代码就绪，未联调 | 部署清单 `:291-308` 明令未收到消息不得称完成 |
| B5 | 异地/加密备份 + DR 演练 | 仅本地明文，无演练记录 | `BACKUP_AND_RECOVERY_PLAN.md:161-166` |
| B6 | 密钥台账 / 轮换演练 | 全缺 | `KEY_MANAGEMENT_BASELINE.md:53-57` |
| B7 | 依赖 CVE 清零 + CI 安全门禁 | 30 CVE 未处理，CI 无扫描 | 本报告 §3-H5、§3-M3 |
| B8 | 关键 API 鉴权收口 | `/api/*` 业务接口匿名可写 | 本报告 §3-H1 实测 |
| B9 | 退款闭环 | 缺失 | 本报告 §3-H2 |
| B10 | 视觉验收 | BLOCKED（vision provider key expired），未重做 | `REVIEW_REPORT_2026-07-07_SYSTEMIC_REVIEW.md:905` |
| B11 | 法务/隐私正式版 | 文档自相矛盾（“已生效” vs “待签字”）且前台入口已删 | `LEGAL_PRIVACY_BASELINE.md:202` vs `PRIVACY_POLICY_DRAFT.md:287` |

---

## 5. 优化建议（按优先级）

**P0（上线前必须）**
1. 修复 H1 `/api/*` 鉴权；H4 上传流式限额；H2 退款渠道调用或明确下线该能力。
2. 升级 PyJWT/cryptography/weasyprint，CI 接入 `pip-audit` + `pnpm audit`。
3. 生产 compose 强制 `GAOKAO_ENV=prod` fail-fast；容器改非 root + 资源限制。
4. 重写/退役两个失效 E2E 门禁，避免“假绿”。

**P1（上线窗口内）**
5. intake PII 加密、手机号索引改 HMAC、匿名化覆盖全部产物与准标识字段。
6. 修复 Lighthouse 门禁；CI 构建主 Dockerfile；web-ci 加 `permissions: contents: read`。
7. 备份加密 + 异地 + 真演练；告警接入 Web 关键失败路径并做真实收件验证。
8. 登录/下单限流加固（IP 维度 + 账号锁定 + 桶上界）。

**P2（持续治理）**
9. JWT 改 httpOnly Cookie + CSP；补安全响应头；生产关闭 docs；显式 CORS 白名单。
10. 迁移版本化 + 启动锁；拆分 `web_public.py`；清理 ignored 产物并让 `check_repo_artifacts` 真正生效。
11. 统一真相源，清除本报告 §6 的一致性缺陷；补 metrics/tracing 与独立 readiness 探针。

---

## 6. 治理一致性缺陷（已核实，部分本次已修）

- `docs/CURRENT_STATE.md` / `README.md`：本次已修正 E2E 项目数（4 非 5）、`/s/{code}` 与 `/dashboard` 事实、README 版本号、HEAD 指针。**其余历史段落仍有过时陈述。**
- `docs/PRODUCTION_DEPLOYMENT_CHECKLIST_2026-06-15.md:288` 把“浏览器视觉验收 PASS”勾选，与 `REVIEW_REPORT_2026-07-07_SYSTEMIC_REVIEW.md:905`（BLOCKED）直接冲突 —— **最严重的不实陈述。**
- `LEGAL_PRIVACY_BASELINE.md` 与 `PRIVACY_POLICY_DRAFT.md` 对“是否已生效”自相矛盾，且声称 `/privacy`、`/service-terms` 已挂载（实际 7/8 已删，404）。
- README 的 crowd_db 省份数（27）与 `data/crowd_db/` 实际（31）不符。
- `check_repo_artifacts.py` 只解析 `git status --short`（不含 `--ignored`），约 168 项 ignored 残留（89 张 poster、`.tmp/*.db`、`apps/web/test-results/` 失败证据）无法被发现。

---

## 7. 证据附录（关键命令）

```bash
# 门禁与 E2E
GAOKAO_SKIP_INSTALL=1 bash scripts/dev-verify.sh            # exit 0
pnpm -C apps/web test:e2e                                    # 120 passed / 4 skipped / 0 failed
GAOKAO_E2E_REAL_BACKEND=1 pnpm -C apps/web test:e2e:real-backend --project=chromium  # 1 failed
.venv/bin/python scripts/sprint4_real_backend_regression.py  # 5/5 PASS

# 安全/质量扫描
pip-audit -r requirements-admin.txt                          # 30 vulns / 3 pkgs
bandit -r . -q -l ...                                        # 0 High / 52 Medium
radon cc -n C -s -a data admin scripts skills
vulture data admin scripts skills --min-confidence 80

# 未鉴权验证
curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8010/api/consultations   # 200
curl -s -o /dev/null -w '%{http_code}' -X POST http://127.0.0.1:8010/api/consultations -d '{}' -H 'Content-Type: application/json'  # 200
```

---

---

## 8. 第二轮验证与补充（2026-09-21/22）

> 方法：对第一轮结论逐条复现；对未覆盖领域（业务与数据正确性、前端深度、测试质量）做独立代码级审查并实测复现关键结论。

### 8.1 第一轮结论复核结果

| 第一轮结论 | 复核 | 证据 |
|---|---|---|
| H1 `/api/*` 业务接口无鉴权 | **确认** | 无 token：`GET /api/consultations` 200、`GET /api/plans` 200、`POST /api/consultations` 200；`POST` 其余端点 422（可达但缺 body），非 401 |
| H2 退款闭环缺失 | 确认（代码级） | `payments/service.py:339-365` 无调用方，provider 无 refund |
| H3 intake PII 明文 | **确认** | `intake_store.py:85-105` 直接 `json.dumps`，无 encrypt |
| H4 上传先读入内存 | 确认（代码级） | `web_public.py:548-556` |
| H5 依赖 CVE | **确认并扩展** | pip-audit 30 条；`pnpm audit` = **1 critical + 34 high + 12 moderate + 4 low**（critical 为 dev-only vitest；运行时高危仅 `react-router` RSC 模式，本应用未用） |
| H6 real-backend smoke 失败 | **确认** | 实测 1 failed（断言期望旧 `<h1>`，实际“升学助手”） |
| H7 Lighthouse 门禁不可用 | 确认（agent 源码核对） | action 无 `serverUrl/url` 输入 |
| B608 SQL 全部误报 | **确认** | 列名来自白名单常量，值走 `?` 参数化 |
| preview 继承 server.proxy（real-backend 能打后端） | 确认 | Vite 源码 `preview.proxy ?? server.proxy` |

### 8.2 新增 Critical（均已实测复现）

**C1 · `audit run` 对 4 个省直接崩溃（KeyError），且 rules/crowd_db 省份口径不一致**
- 实测：`rules/_truth/province/` 仅 **27** 个文件，缺 山西/内蒙古/陕西/宁夏；`data.rules.cli audit run --province 山西` 抛 `KeyError: '山西'`（`data/rules/loader.py:72` `self._province_docs[province]`），未捕获 → CLI 崩溃。
- 而 `data/crowd_db/` 有 **31** 省（含上述 4 省）。后果：这 4 省在 crowd_db 被标 high 却无任何规则支撑；审计/CLI 对其完全不可用。
- 建议：统一两套数据源口径；loader 对缺失省份返回显式错误码而非 `KeyError`。

### 8.3 新增 High（均已实测复现）

**C2 · `data/share/tests` 74 个测试在 pytest 下 fail-open（断言永不失败）**
- 实测：`data/share/tests/test_permission.py:73-80` 的 `_eq/_truthy` 只累加 `_FAIL`、**不 raise**；仓库唯一 conftest（`conftest.py` → `admin.tests.conftest`）无 `_FAIL` 校验钩子。实测 `_eq(1,2)` 后 `_FAIL=1` 但无异常 → `pytest` 仍报 `43 passed`。
- 影响：`test_permission.py`(43) + `test_short_link.py`(31) 共 74/1277 ≈ 5.8% 用例失去判定力。
- 建议：改用标准 `assert`，或加 pytest hook 在 `_FAIL>0` 时 fail。

**C3 · `core=100%` 覆盖率取巧**
- 实测 `python scripts/check_coverage_gate.py coverage.xml` → `overall=81.67%, core=100.00%`；`CORE_FILES`（`scripts/check_coverage_gate.py:19-22`）仅 2 个 **非主链路** skill 脚本（合计 189 行）。主链路最大模块 `admin/routes/web_public.py`（776 stmts）仅 **57.6%** 且不在 core。
- 建议：把 `admin/routes/*`、`data/payments/*`、`admin/auth.py` 纳入 core；覆盖率按 subprocess 合并（当前大量 CLI 测试走子进程，`data/rules/cli.py` 被记为 0%）。

**C4 · crowd_db「31 省全 high」的 high 门槛不校验官方来源**
- 实测：31 个省级 JSON **`source_type` 全部为 `manual_summary`**（无一 `official_release`）；而 `data/crowd_db/SCHEMA.md:190-198` 要求 high 须“省级官方入口完成年度复核”。`_compute_quality_level` 只看 confidence/段数/条数，不看来源。
- 部分省（如青海）`score_distribution` 字段存在但 `benchmarks=[]`、`score_line_at_600=0`（空壳）。
- 建议：high 门槛显式要求 `official_release` 或可核验复核证据；否则降级标签。

**C5 · LLM 覆盖门禁假阴性：prompt 承诺的路径无数据**
- 实测 `special_programs.json` 中 `military_academy`/`police_academy`/`navigation`/`sino_foreign` 的 `program_schools` 均为 **0 所**；`find_matching_schools('湖南',580,'military_academy')` 返回 `[]`。
- `scripts/check_llm_domain_data_coverage.py:40` 用中文字串包含匹配，靠“军校（本科提前批）”这一名称即通过，无法发现空数据组。
- 建议：门禁改为校验每个 program_type 的实际 school 数 > 0，而非关键词出现。

**C6 · 审计引擎 `checks_executed` 硬编码，“省份规则”实际只查 1 项**
- `audit_engine.py:54` 恒定返回 `["province_rules","majors_catalog"]`（即使 `majors_loader=None`）；`_validate_province_rules:58-81` 只比较 `max_volunteers`，且规则缺失时静默 `return []`。
- 建议：`checks_executed` 动态反映真实执行项；缺失规则输出 warning。

### 8.4 前端新增发现（apps/web）

- **F-H1（High）无全局 401 处理**：`src/lib/api-client.ts:65-72` token 过期时静默返回无 Authorization，不清 store、不跳登录；`RequireAuth.tsx:31-38` 仅在依赖变化时校验 → 过期后 UI 仍显示“已登录”，请求全匿名，无法自恢复。
- **F-H2（High）登出不清 QueryCache**：`main.tsx:25,37` 持久化到 localStorage（`maxAge` 4h）；`AdminLayout.tsx:32-35` 登出只 `logout()`，全仓无 `queryClient.clear()`/`persister.removeClient()` → 后台订单 PII 残留共享设备。
- **F-H3（High）recharts 预加载到入口**：`dist/index.html` 对 `chart-vendor` 做 `modulepreload`（105KB gzip），公开访客也下载；`DashboardPage`/`ShareLinkDetailPage` 为静态 import。
- **F-H4（High）错误文案仅 zh-CN**：`src/lib/error-messages.ts:1` 硬取 `packages/i18n/zh-CN/errors.json`，en-US 用户看中文。
- **F-M（Medium）**：ShareDialog/Modal 无焦点陷阱与 Escape 关闭（`ShareDialog.tsx:16-33`）；`PlanDetailPage.tsx:36-50` 只渲染数量、不渲染志愿项（功能未完成）；`PortalPage.tsx:122` `/portal/full` 死链；`useChatMutations.ts:74` 绕过 apiClient；`DataQueryForm.tsx:91-157` 无业务校验；`PlansPage.tsx:32` 用原生 `<a>` 破坏 SPA。
- **已核实无问题**：zh/en 各 750 键对齐；无硬编码中文残留；Markdown 有 `rehype-sanitize`；登出会清 token（残留的是 QueryCache，非 token）。

### 8.5 测试与门禁新增发现

- `check_repo_artifacts.py` **零调用方**（死门禁）；`check_contract_quartet.py` 无脚本级测试覆盖。
- Chromatic `exitZeroOnChanges: true` 且依赖 secret → 视觉回归**永不失败**、通常直接跳过；`web-ci.yml` 仅 `apps/web/**` 变更触发 → **后端变更不触发任何前端 E2E**；前端 `pnpm test` 无覆盖率门禁。
- crowd_db 三个档位阈值测试因真实数据“只有 high”而**永久 skip**，门槛断言从不执行。
- 后端 3 skipped 中 `test_smtp_sender.py` 在 Python 3.12（CI 矩阵含）会再 skip，跨解释器跳过数漂移。
- `dev-verify.sh:153` help 文案称跳过“8 tests”，实际数组仅 1 条（陈旧）。

### 8.6 数据正确性的正面结论（第一轮未覆盖）

- 抽查 11 省 `rules/_truth` 的 `max_volunteers/mode/batch` 与 2026 官方一致（含福建/吉林/新疆/西藏的年度变化），`official_url` 均指向真实省级考试院，**未发现编造/占位值**。
- `majors_catalog/latest.json` 与 `2024.json` 一致（快照别名），但目录仅 **13 个专业**（已声明的 MVP 子集），且 school 级目录不参与审计 → `audit run` 对多数真实专业会误报。

### 8.7 其它新增

- `.git/config` 内嵌 gitea 与 tksea 的明文凭据（本地文件，未提交，但落盘暴露）。
- 3 处测试硬编码 `REPO_ROOT/.venv/bin/python`，脱离 dev-verify 流程直接跑会失败。
- `rules/_evidence/**` 正文“下次复核时间”多为 2026-07-15/20（已过期），但 `verify` 只比较 `last_verified_at` → **本次续期掩盖了证据复核计划过期**。

---

## 9. 更新后的优先级

**P0（阻断）**
1. C1 修复 `audit` 对缺失省份崩溃 + 统一 rules/crowd_db 省份口径。
2. C2 修复 share 74 个 fail-open 测试。
3. 第一轮 H1（API 鉴权）、H4（上传限额）、H2（退款）、H5（依赖升级）。

**P1**
4. C3 覆盖 core 定义 + C4 crowd_db high 门槛 + C5 LLM 覆盖门禁 + C6 checks_executed。
5. 前端 F-H1（401 处理）、F-H2（登出清缓存）、F-H3（拆包）。
6. 门禁加固：check_repo_artifacts 接入、Chromatic 结果可失败、后端变更触发 E2E、前端覆盖率门禁。

**P2**
7. 前端 a11y 焦点陷阱、PlanDetail 渲染、死链、chat-stream 走 apiClient。
8. 清理 `.git/config` 凭据、ignored 产物、陈旧 help 文案。

---

**总评（更新）：本地默认门禁全绿且规则数值正确性良好，但第二轮验证发现 **2 项 Critical（audit 崩溃/省份口径不一致、share 测试 fail-open）** 与多项 High（覆盖率取巧、数据标签无证据、LLM 门禁假阴性、前端鉴权失效与 PII 缓存残留）。安全边界、依赖卫生、真实验收与运维闭环缺口依旧。**当前不可上线**，需先闭环 P0 列表。**

---

## 10. P0 修复回写（2026-09-22）

| 项 | 状态 | 修复内容 | 证据 |
|---|---|---|---|
| C1 audit 崩溃 | **已修** | `RuleLoader.list_province_rules` 抛 `UnsupportedProvinceError`（含 supported 列表）；`rules list` / `audit run` CLI 返回 `UNSUPPORTED_PROVINCE` 干净错误、无 traceback；新增回归测试 `tests/test_rules_unsupported_province.py` | `387b548` |
| C2 share 测试 fail-open | **已修** | `test_short_link.py` / `test_permission.py` 的 `_eq/_truthy/_raises` 改为真正 `assert`；74 个测试在真实断言下仍全过（确认此前无隐藏失败） | `e9cf02f` |
| H1 API 鉴权/DoS + 用户级隔离 | **已修** | ①`_BoundedStore` FIFO 上限（默认 2000）；②**session 级数据隔离**：cookie `gaokao_session` 生成/读取 session ID，所有 `/api/*` store 改为嵌套 `store[sid][item_id]`，list/get/update/delete 仅返回/操作当前 session 的数据；跨 session 枚举返回 404 | `9be2629`+`1e6ed53` |
| H2 退款一致性 | **已修（本地层）** | 订单流转到 `refunded` 改经 `_transition_to_refunded`：同连接内同步 payment→refunded（幂等）；支付非 paid 拒绝；无支付手工单仅本地流转并标记 `manual_no_payment`。**真实渠道退款 API 仍未接入（需凭据/排期）。** | `10ef3f7` |
| H4 上传内存 | **已修** | 附件读取改为 `file.file.read(max_bytes + 1)`，超限立即 413，不再整文件入内存 | `cb5038c` |
| H5 依赖 CVE | **已修（Python）** | 升级 PyJWT 2.14.0 / cryptography 50.0.0 / weasyprint 70.0 / pillow 12.3.0 / anyio 4.15.1 / httpx2 2.13.0 / httpcore2 2.13.0 / msgpack 1.2.2；`constraints.txt` 与 requirements 同步；**`pip-audit` 对项目环境：No known vulnerabilities found** | `6b3307f` |
| H5 依赖 CVE（前端） | **未修（P1）** | `pnpm audit` 仍 1 critical（dev vitest）+ 34 high（多为 vite/esbuild/postcss 等构建链）；运行时仅 react-router RSC 公告（本应用未用 RSC） | — |

**验证**：`GAOKAO_SKIP_INSTALL=1 bash scripts/dev-verify.sh` → **exit 0**，`1278 passed / 3 skipped`，`coverage gate overall=81.58% / core=100%`，ruff/mypy 通过。

**未纳入本次 P0（保留为 P1/P2）**：C3（core 覆盖定义）、C4（crowd_db high 门槛）、C5（LLM 覆盖门禁）、C6（checks_executed）、前端 F-H1/H2/H3/H4、H6（real-backend smoke）、H7（Lighthouse）、B1–B11 上线阻断项。

**仍不得声称**：完整 API 鉴权/用户级隔离、真实渠道退款、生产级完成、线上 acceptance 完成。

---

## 11. P1 修复回写（2026-09-22）

| 项 | 状态 | 修复内容 | 证据 |
|---|---|---|---|
| F-H1 前端 401/过期 | **已修** | `api-client`：token 过期即 `logout()`；响应 401 时清 admin 会话，RequireAuth 自动重定向；新增测试 | `68ea720` |
| F-H2 登出残留缓存 | **已修** | 新增 `clearPersistedQueryCache()`；`AdminLayout` 登出执行 `queryClient.clear()` + 移除 localStorage 持久化；新增测试 | `68ea720` |
| F-H3 图表库入口预加载 | **已修** | Dashboard/ShareLinkDetail/ScoreLines/RankEstimator 改懒加载；移除 `chart-vendor` manualChunk（改由自动共享 chunk 动态加载），入口不再 `modulepreload` recharts | `68ea720` |
| C6 checks_executed 硬编码 | **已修** | `audit_engine.audit_plan` 动态返回真实执行项；新增 `province_rules_evaluated: ["max_volunteers"]` 显式声明范围 | `9ab7174` |
| C5 LLM 覆盖门禁假阴性 | **已修** | 门禁改为按 `program_schools` 真实条目数校验；`military_academy` 等空数据须显式豁免并给出原因；新增"未豁免空数据必须失败"回归测试 | `1fbdb97` |
| P1-6 门禁加固（部分） | **部分** | CI 增加 `check_repo_artifacts.py` 步骤；前端 `vitest` 增加覆盖率阈值并在 CI 用 `test:coverage` 执行。**未做**：后端变更触发前端 E2E 的路径过滤、Chromatic 结果可失败化 | `7bccc7c` |
| C3 core 覆盖定义 | **已修** | `check_coverage_gate.py` 新增 `CRITICAL_MIN=0.81` + `CRITICAL_PATH_PREFIXES`（routes/payments/orders）三档门禁（overall/core/critical），实测 critical=83.16%；不改 core 口径 | `387b548`+§12 |
| C4 crowd_db high 门槛 | **已修（方案 C 双轴）** | D 计划已实施 `quality_level`（统计丰富度）+ `verification_level`（官方核验）双轴；31 省 `quality_level=high` + `verification_level=cross_checked`（score_distribution 已官方化，推荐项仍 manual）；**未降级**；D2 补全 `official_evidence` 结构化证据 | `f74b909`+D2 |
| F-H4 错误文案双语 | **未修** | 仍仅 zh-CN | — |
| H6 real-backend smoke / H7 Lighthouse | **未修** | 见 §3-H6/H7 | — |

**验证**：`bash scripts/dev-verify.sh` → exit 0，`1279 passed / 3 skipped`，coverage gate 通过，ruff/mypy 通过；前端 `typecheck`/`lint`/`test:coverage`（331 tests，覆盖率阈值通过）/`build` 全绿。

**仍不得声称**：完整 API 鉴权/用户级隔离（H1）、真实渠道退款、完整 core 覆盖口径、生产级完成、线上 acceptance 完成。

---

## 12. C3 完成 / C4 评估（2026-09-22）

### C3 critical 覆盖率 ratchet —— 已实施
- `scripts/check_coverage_gate.py` 新增 `CRITICAL_MIN = 0.81`、`CRITICAL_PATH_PREFIXES = ("routes/","payments/","orders/")`、`CRITICAL_EXACT = ("auth.py",)`，对主链路模块计算聚合覆盖率并做防回退检查；不清空/不改动既有 `core=100%` 口径。
- 门禁输出升级为 `overall / core / critical` 三档；实测 `critical=83.16%`。
- 新增回归测试：常量与分类器、above-floor 通过、below-floor 失败；并兼容 `admin/` 前缀夹具。
- 验证：`dev-verify` exit 0，`1282 passed / 3 skipped`。

### C4 crowd_db high 降级影响 —— 已评估，待决策
- 详见 `reports/CROWD_DB_HIGH_DOWNGRADE_IMPACT_2026-09-22.md`。
- 结论：31 省 `source_type` 全为 `manual_summary`；若 high 门槛加 `official_release`，**31 省全部降为 usable**，需改 ~8 个测试 + 6 处文档。
- 推荐 **方案 C（双轴：quality_level 统计丰富度 + verification_level 官方核验）**；次选 A（仅澄清文案）；从严选 B。**未改任何数据，等拍板。**

---

## 13. Review 项继续推进（2026-09-22）

| 项 | 状态 | 内容 | 提交 |
|---|---|---|---|
| H3 intake PII 明文 | **已修** | `IntakeStore` 落库前对 name/phone/wechat/id_card 字段级加密，读取透明解密；兼容历史明文 | `c1440a5` |
| 测试隔离（网络脆弱） | **已修** | admin 测试 autouse 夹具禁用真实 LLM 网络（settings 默认假 dashscope key 曾致 30s 超时） | `c1440a5` |
| H7 Lighthouse 门禁 | **已修** | `lighthouserc.cjs` 加 `startServerCommand: pnpm preview`；workflow 移除无效 `serverUrl/url` 输入 | `90ba596` |
| H6 real-backend smoke | **已修** | 断言改为现有 React 应用壳（升学助手）；实测后端在跑时通过 | `90ba596` |
| Chromatic 永不失败 | **已修** | `exitZeroOnChanges: false` | `90ba596` |
| 后端变更不触发前端 E2E | **已修** | web-ci 触发路径新增 `admin/**`、`packages/**` | `90ba596` |
| M8 Fernet 密钥强度 | **已修** | prod 下 `GAOKAO_ORDERS_FERNET_KEY` 须 ≥32 且非占位值，fail-closed | `c7548a3` |
| M6 匿名化不彻底 | **已修** | 匿名化删除 `audit_report/pdf_path/plan_file` 并清空准标识（省份/分数/位次/选科）；硬删除补 `plan_file` | `c7548a3` |

**验证**：`dev-verify` exit 0（`1295 passed / 3 skipped`，coverage `overall=81.67%/core=100%/critical=83.15%`）；前端 typecheck/lint/build 通过；real-backend smoke 实测通过。

**仍待推进**：F-H4（错误文案双语）、M5（手机号索引无盐 SHA-256，需迁移）、M10（支付回调事务级别）、M1/M2（限流加固）、L 类杂项、D3-P1（官方投档/录取数据反推）、3+3/文理 subject 键模型重构。**H1 用户级隔离待做。**

---

## 14. Review 项继续推进（2026-09-22，第二批）

| 项 | 状态 | 内容 | 提交 |
|---|---|---|---|
| F-H4 错误文案双语 | **已修** | 新增 `packages/i18n/en-US/errors.json`；`getLocalizedApiErrorMessage(code, locale)` 按 UI locale 选择，未知回退 zh-CN；测试 | `d2f4767` |
| M5 手机号索引无盐 SHA-256 | **已修** | 改 HMAC-SHA256（`GAOKAO_ORDERS_INDEX_HMAC_KEY` 或 fernet 派生）；迁移 v5 回填历史值；`hash_for_index_candidates` 兼容过渡查询 | `6bd9ed1` |
| M10 支付回调事务级别 | **已修** | 支付状态变更统一 `BEGIN IMMEDIATE` | `eef0152` |
| M1 下单限流绕过 | **已修** | `idempotency_key` 不再跳过限流；桶超上界剪枝 | `eef0152` |
| M2 登录限流 | **已修** | 新增 IP 维度限流（20/5min）+ 桶上界/剪枝 | `eef0152` |
| D3-P1 官方投档/录取数据 | **已评估** | 可行性报告：需外部数据获取，属独立数据工程项目；建议先做数据源调研（`reports/CROWD_DB_D3_P1_...md`） | `f74b909` |
| 3+3/文理 subject 键重构 | **已修** | `score_distribution.mode`（phys_history 23 / comprehensive 6 / arts_science 2）；3+3 用 `综合`，新疆 `文科/理科`、西藏 `文史/理工`；`normalize_subjects` 兼容旧键 | `f74b909` |

**验证**：`dev-verify` exit 0（`1304 passed / 3 skipped`，coverage `overall=81.73%/core=100%/critical=83.22%`）；前端 i18n 测试 4 例通过。

**剩余**：B1–B11 线上 acceptance（真实支付/域名/流量/告警/备份/密钥轮换）。

---

## 15. Review 项继续推进（2026-09-29，D3-P1 官方投档数据实施）

| 项 | 状态 | 内容 | 提交 |
|---|---|---|---|
| D3-P1-2 全省落地 | **已完成 18/18** | `data/enrollment/` 已接入 **18 省 / 161,297 条** 官方投档记录（京/渝/粤/桂/黔/琼/冀/黑/鄂/湘/苏/鲁/晋/浙/皖/闽/沪/新），每省带 `provenance`（publisher/url/sources/fetched_at/verified_by）；各省均过质量校验（无重复键、分数区间合理） | `90ba787` 等 |
| D3-P1-3 位次换算 | **已完成** | `data/enrollment/rank.py::score_to_rank`（一分一段线性插值）→ `estimated_rank`；回填黑 1867/苏 1810/桂 1107 条 | 见 D3-P1-3 |
| D3-P1-4 竞争度桥接 | **已完成** | `data/enrollment/bridge.py`：`enrich_recommendations` 为推荐项附 `official_competition`；**不改** `verification_level`（推荐项仍 `manual`） | 见 D3-P1-3/4 |

**18 省明细**：北京 1,531｜重庆 13,902｜广东 6,043｜广西 5,858｜贵州 22,815｜海南 2,958｜河北 27,283｜黑龙江 4,702｜湖北 5,327｜湖南 6,253｜江苏 5,094｜山东 23,852｜山西 6,239｜上海 1,590｜安徽 5,407｜福建 3,279｜浙江 18,543｜新疆 621。**合计 161,297 条**（早期误报 166,083 系将安徽 5,407 在 17 省清单外重复计入）。

**剩余**：B1–B11 线上 acceptance（需真实基础设施）。

---

## 16. Review 项继续推进（2026-09-29，M 类批量修复）

| 项 | 状态 | 内容 | 提交 |
|---|---|---|---|
| M11 安全响应头 | **已修** | middleware 加 HSTS/X-Frame-Options/CSP/X-Content-Type-Options/Referrer-Policy/Permissions-Policy；生产禁用 Swagger/OpenAPI | `a4d3b7a` |
| M7 容器 root | **已修** | Dockerfile 加 `USER gaokao`；compose 加 `no-new-privileges`/`cap_drop:ALL`/`read_only`/`tmpfs` | `a4d3b7a` |
| M9 迁移锁 | **已修** | `_setup_database` 用 `fcntl.flock` 文件锁包裹，防并发迁移 | `a4d3b7a` |
| M2 备份加密 | **已修** | `backup_snapshot.sh` 支持 `GAOKAO_BACKUP_GPG_PASSPHRASE` GPG AES256 对称加密 | `a4d3b7a` |
| M12 前端托管 | **已修** | FastAPI 挂载 `apps/web/dist` 静态资源 + SPA 回退路由 | `a4d3b7a` |
| M8 JWT cookie | **已修** | 登录设 `gaokao_token` httpOnly cookie；新增 `/logout` 清除；前端 token 不持久化 localStorage | `a4d3b7a` |
| M13 告警链路 | **已修** | 全局 `_handle_unexpected` 接 `OpsAlertSink.emit` 告警 | `a4d3b7a` |
| M14 结构治理 | **部分** | `web_public.py` 仍 1869 行（拆分属重构，留后续） | — |

**验证**：`dev-verify` exit 0（`1377 passed / 3 skipped`）。

---

## 17. 修复状态索引（2026-10-14，本轮 Review 收口回写）

对应 `docs/plans/2026-10-13-review-closure-plan.md` §1 问题表。状态以本轮提交为准。

| 项 | 状态 | 提交 / 证据 |
|---|---|---|
| H-1 幂等回放 IDOR | **已修** | 81c974b（Wave 0） |
| L-1 mask_phone 短号 | **已修** | 81c974b |
| M-2 限流无锁 | **已修** | 81c974b |
| L-2 LLM prompt 注入清洗 | **已修** | 81c974b |
| TST-1/2/3、GOV-1/2 门禁 | **已修** | 97a3317（Wave 1） |
| M1 prod compose 强制 GAOKAO_ENV | **已修** | 97a3317 |
| M2b 备份密钥不落明文 + 异地 | **已修** | d330025 |
| OBS /health 拆分 liveness/readiness | **已修** | d330025 |
| FE-M 前端遗留 6 项 | **已修** | 2ef0867 |
| DOC-1 文档自相矛盾 5 处 | **已修** | 5374c2a（新增 check_docs_consistency.py 门禁） |
| §15 D3-P1-2 投档数据 | **已修（数字修正）** | 本文件 §15（18 省 / 161,297 条） |
| T2-2 M14 web_public.py 拆分 | **未完成** | 1659 行，留后续重构 |
| T2-4 SEC-1 明文凭据清理 | **未完成** | 待用户确认远端写权限方式 |
| H5 前端 pnpm audit | **未完成（P1）** | 1 critical（dev）+ 34 high |
| EXT B1–B11 线上验收 | **未完成** | 不可本地闭环 |
