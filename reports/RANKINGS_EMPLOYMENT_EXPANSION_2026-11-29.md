# 专业排名与就业信息扩展报告（2026-11-29）

## 一、目标与结果

在 2026-11-28 将专业目录升级到教育部 2026 版（883 专业）后，衍生数据存在明显缺口：
排名仅覆盖 692 专业（2024 版基准）、官方就业数据仅 194 份（22%）。本轮扩展：

| 数据 | 扩展前 | 扩展后 | 说明 |
|---|---|---|---|
| 官方就业维度（`employment_official/2024/`） | 194 份 | **769 份** | 覆盖 2026 目录 766/883（86.7%） |
| 金平果本科专业排名（`rankings_nseac/2026/`） | 0 | **423 份 / 12,317 条榜单记录** | 2026 版分专业竞争力排行榜 |
| 证据门禁 official_release 总量 | 2,422 | **2,845** | 含新增 575 份官方就业 + 423 份金平果 |

## 二、数据来源与口径

### 2.1 就业：学职平台（官方）

- **来源**：教育部学生服务与素质发展中心（学信网·学职平台）`xz.chsi.com.cn`，
  专业目录缓存 1,778 条，每专业抓 `ksyx.action`（院校就业满意度，按样本量加权）
  与详情页 `byfzVo`（从业方向、期望方向、创业行业、升学专业）。
- **扩展方式**：`scripts/fetch_xz_speciality.py` 新增 `--names-from`，
  从 `national/2024.json` 与 `national/2026.json` 读取专业名称做身份匹配
  （学职平台存在年际代码漂移，必须按名称优先），分两批抓取 448 + 457 个专业，
  零 unmatched。
- **质量处理**：`scripts/normalize_employment_official.py` 为 640 份补
  `verified_by=agent:fetch_xz_speciality.py`，移除 28 份无任何实质维度的空文件。
- **最终维度覆盖**：706 份有就业满意度、624 份有从业方向、669 份有升学专业。
- **诚实边界**：
  - 官方不公布专业级直接就业率与薪资绝对值，官方区**不含**这两项；
  - 薪酬指数/升学指数/就业省份在平台仅 PNG 图片，无结构化数值，未采集；
  - 207 份满意度样本量 < 30，前端需保留样本量展示以提示置信度；
  - `direction_scope` 非空表示样本不足回退到专业类口径，非真正专业级数据。

### 2.2 排名：金平果（中评榜）旁路

- **来源**：中国科教评价网 `nseac.com` 2026 年中国大学分专业竞争力排行榜，
  由杭州电子科技大学中国科教评价研究院 / 武汉大学中国科学评价研究中心联合推出。
- **抓取**：`scripts/fetch_nseac_rankings.py` 遍历索引页、按标题年份筛出 423 个
  2026 榜单（全部匹配 2026 国家目录），并发抓取表格，423 份全部写盘成功。
- **口径隔离**：金平果是**本科专业口径**（直接按专业名），与现有 `rankings/`
  下软科 BCSR「专业类→一级学科」映射口径不同，故写入独立目录
  `rankings_nseac/2026/`，**不覆盖、不混排**主榜。
- **数据特点**：只公布等级（5★+/5★/5★-/4★/3★），不公布数值分数，故 `score=null`；
  名次并列跳号（如 2/4/6）按发布页原样保留，不重排。

### 2.3 软科 BCMR：未采用（诚实说明）

2026 软科中国大学专业排名（838 专业）是更贴切的本科专业口径榜单，但实测：
- 页面 Nuxt Payload 只含报告元数据，`fetch:{}` 为空；
- 排名本体走 `/api/v2010/*`，未授权请求返回 **401 Unauthorized**；
- 无公开免授权批量接口。

因此**未写入任何 BCMR 数据**，避免伪造。金平果作为可核验的替代旁路源。

## 三、代码与契约变更

- `scripts/fetch_xz_speciality.py`：`--names-from` 支持从国家专业目录批量扩展。
- `scripts/normalize_employment_official.py`（新增）：证据字段修复 + 空文件清理。
- `scripts/fetch_nseac_rankings.py`（新增）：金平果榜单抓取，默认 dry-run，`--apply` 写盘。
- `admin/routes/sprint3_api.py`：
  - 就业端点支持「仅官方数据」分支：估算区全空、顶层 provenance 为空，
    证据只在 `official.provenance`，避免为凑 200 编造估算指标；
  - 补齐既有契约丢字段 `salary_p90 / unemployment_rate / top_cities`；
  - 排名响应新增 `alternate_rankings / alternate_source`，支持「仅旁路数据」分支。
- `apps/web/src/hooks/useDataQuery.ts` 与 `MajorsPage.tsx`：同步新字段；
  详情页分块展示金平果榜单；仅在有估算值时渲染就业摘要。
- `scripts/check_majors_evidence.py` 与 provenance 测试：KINDS 纳入 `employment_official`。

## 四、验证结果

- 专业数据相关 **65 项测试全绿**（含新增 `test_employment_coverage.py` 5 项、
  `test_nseac_rankings.py` 5 项、仅官方/仅旁路分支契约测试）。
- 全套 Python：**1492 passed / 9 failed**，9 项失败全部是 `tests/test_backup_*.py`
  既有环境问题（`backup_snapshot.sh` 的 `mapfile < <(find ...)` 进程替换在沙箱 `/dev/fd`
  不可用），与本次专业数据改动无关（上次 2026-11-28 已单独复跑确认）。
- 前端：88 文件 / **355 项测试全绿**；`tsc --noEmit` 0 error。
- 证据门禁 PASS：`official_derived 2,450 / official_release 2,845 / seed_estimated 276`。
- 文档一致性门禁 PASS；ruff 全绿。
- 端到端实测：哲学（010101）返回主榜 30 条 + 金平果旁路 18 条；
  就业仅官方分支返回满意度 3.399（3,413 样本）、估算区全空。

## 五、遗留与建议

1. 2026 版目录中仍有 117 专业无官方就业数据（多为 2026 新增、学职平台尚未收录），
   保持留空不编造；下年度可重跑 `fetch_xz_speciality.py --names-from` 增量补齐。
2. 207 份官方满意度样本量 < 30，建议在 UI 增加显著提示，避免小样本误读。
3. 金平果榜单为等级制，无分数；软科 BCMR 若后续开放授权接口，可作为更高口径来源接入。
4. 就业估算（`employment/2024/`，194 份 `seed_estimated`）仍无 source_url，
   建议商务采购麦可思数据后升级为官方源，不要通过改 evidence_level 凑绿。
5. `data/cache/xz_catalog.json` 被 `.gitignore` 忽略，重抓需联网；建议将目录快照
   版本化并带 provenance，保证扩展可复现。
