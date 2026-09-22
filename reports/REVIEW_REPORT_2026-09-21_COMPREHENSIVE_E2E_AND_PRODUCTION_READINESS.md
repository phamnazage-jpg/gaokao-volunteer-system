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

**总评：代码工程基本面良好（门禁全绿、覆盖率 88.66%、无 Critical、测试可信度优于多数同类项目），但安全边界、依赖卫生、真实验收与运维闭环存在明确缺口，距离“高标准生产上线”仍有 B1–B11 待闭环。**
