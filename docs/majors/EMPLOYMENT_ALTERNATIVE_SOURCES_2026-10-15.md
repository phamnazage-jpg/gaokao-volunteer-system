# employment 替代数据源调研（2026-10-15）

> 背景：当前 `data/majors_catalog/employment/2024/*.json`（194 份）全部为 `seed_estimated`
> 估算数据，来源为网络整理，整体偏乐观（计算机类 +11.6pp，见
> `docs/majors/EMPLOYMENT_CROSS_VALIDATION_2026-10-15.md`）。
> 用户决策：**暂不采购**麦可思《就业蓝皮书》商业授权，需评估是否有官方/免费替代源。

---

## 1. 结论摘要

| 候选源 | 主体 | 可编程性 | 数据粒度 | 覆盖 | 结论 |
| --- | --- | --- | --- | --- | --- |
| **学职平台「专业洞察」** | 教育部学生服务与素质发展中心（学信网） | ✅ JSON 接口可用 | 专业级（zyId/zymc/zydm）+ 毕业发展维度 | 1778 专业方向 | **推荐：可作为 official_release 替代源（有限维度）** |
| 阳光高考「阳光志愿·职业前景」 | 教育部/学信网 | ⚠️ 需登录 + 反爬（412） | 专业类级 | 6 专业类上限 | 备选（需人工/受限） |
| 国家大学生就业服务平台 ncss.cn | 教育部学生服务与素质发展中心 | ⚠️ 仅托管各高校 PDF 报告 | 高校级（非专业级） | 2000+ 高校 | 不适用（无专业级结构化） |
| 麦可思《就业蓝皮书》 | 麦可思（商业） | ❌ 付费出版物 | 专业级 | 全国抽样 | 用户已决定暂不采购 |
| 各高校就业质量报告 | 各高校 | ⚠️ PDF 文档 | 高校级 | 逐年 | 聚合成本高，非专业级 |

---

## 2. 推荐源详解：学职平台「专业洞察」

### 2.1 归属与可信度
- 主办：**教育部学生服务与素质发展中心**（学信网），`xz.chsi.com.cn`
- 页面元信息明确标注："教育部就业指导中心 / 毕业生就业 / 高考志愿填报"
- 版权：`Copyright © 2003-2026 学信网`，京ICP备19004913号

### 2.2 已实测可用接口

**专业列表（分页 JSON）：**
```
GET https://xz.chsi.com.cn/speciality/list.action?start=0&phbType=1&cc=&ml=&xk=&zymc=&_t=<ts>
Referer: https://xz.chsi.com.cn/speciality/index.action
```
返回字段（实测）：
```json
{"data":{"totalCount":1778,"totalPage":119,"pageCount":15,"curPage":1,
 "pageArray":[
   {"cc":"本科（普通教育）","evlNum":144133,"evlValue":4.1,
    "ml":"105008","mlmc":"工学","specId":"woqt114tyt2flxjh",
    "xk":"计算机类","zyId":"73384336","zydm":"080901","zymc":"计算机科学与技术"}
 ]}}
```
- `zydm` = 教育部专业代码（与本地 `data/majors_catalog` 的 code 口径一致）
- `evlNum`/`evlValue` = 评价人数 / 评分（平台用户评价，非就业率）
- 覆盖 1778 个专业方向（本科普通/本科职业/高职专科）

**专业子类目（筛选维度）：**
```
GET https://xz.chsi.com.cn/speciality/subcategory.action?df=10&_t=<ts>
→ [{"code":"50","id":"1050","name":"本科（普通教育）"}, ...]
```

**专业详情页（服务端渲染）：**
```
GET https://xz.chsi.com.cn/speciality/detail/ptbk.action?specId=<specId>
```
「毕业发展」标签页含官方跟踪调查维度（实测 080901）：
- **升学指数** = 该专业毕业生升学人数占比 / 门类升学人数占比
  （注：来源"学职平台 2017-2021 年毕业生跟踪调查"）
- **薪酬指数**（按专业类）：该专业类学生在某省市平均薪资 / 全国平均薪资
  （注：来源"学职平台职业调查"）
- **在校生期望从业方向 / 已毕业人员从业方向 / 创业方向**
- **已毕业学生就业省份**分布

> 实现备注（2026-10-16）：薪酬指数 / 升学指数 / 就业省份在详情页仅为服务端预渲染 PNG（柱状图，无数据标签，见 `docs/majors/EMPLOYMENT_CHART_OCR_ASSESSMENT.md`），无结构化数值，已评估否决 OCR 方案，故官方维度未采集这三项。可结构化采集的是从业/期望方向、创业行业、考研方向与院校满意度。

**院校维度：**
```
GET https://xz.chsi.com.cn/speciality/ksyx.action?specId=<specId>&ssdm=&schoolType=&_t=<ts>
```

### 2.3 局限（诚实标注）
- 薪酬是**指数**（相对值，非绝对值元/月），与本地 `avg_salary`（元）口径不同。
- 无**专业级直接就业率**（只有升学指数；就业率在国家层面公布为 86.7% 等宏观值）。
- 详情页为服务端 HTML（非纯 JSON），需解析 DOM 或调内部 action。
- 反爬：`gaokao.chsi.com.cn`（阳光高考）412 需登录；`xz.chsi.com.cn` 直连可用（带 UA+Referer）。
- 学术使用/合规：数据为公开页面，用于产品展示需标注来源与"指数"口径，**不得**改写为精确就业率。

---

## 3. 建议落地路径（选项）

### 选项 A（推荐）：引入学职平台官方维度，替换估算的"薪酬/去向"字段
- 新增 importer `scripts/fetch_xz_speciality.py`：抓 `speciality/list.action` + `detail` 页「毕业发展」
- 将 `employment` 数据重构为两个来源分层的字段：
  - `salary_index`（官方指数，`official_release`，标注省市相对口径）
  - `career_directions` / `employment_provinces`（官方分布，`official_release`）
  - 保留原估算字段为 `provisional_*`（`seed_estimated` + 强警示），或直接下线
- 前端 ProvenanceBadge 已支持三级分级，可直接透出。

### 选项 B：用教育部宏观就业率锚定，专业级保持"未公开"标注
- 全国就业率 86.7% + 分学科门类就业率（官方公布）作为 `official_release` 锚点。
- 专业级无官方源 → 保留 `seed_estimated` 或标注"官方未公开"。
- 诚实但产品价值低。

### 选项 C：维持现状（路径 C 已落地）
- 194 份保持 `seed_estimated` + 强警示，不引入新源。
- 仅在 UI 明示"估算，不作为决策依据"。

---

## 4. 下一步（待用户决策）
- 若选 A：先做 importer 可行性 spike（抓 1 个专业全维度 → 落 JSON → 与本地 code 对齐），再评估覆盖率与合规标注。
- 若选 B/C：更新 `docs/majors/EMPLOYMENT_*` 报告与 CURRENT_STATE 说明"官方专业级就业率不可得"。

**参考实测证据（2026-10-15）**
- `speciality/list.action` → 200，1778 专业，字段含 zydm/zymc/xk/mlmc
- `speciality/detail/ptbk.action?specId=woqt114tyt2flxjh`（080901）→ 含"升学指数/薪酬指数/从业方向/就业省份"
- `gww.ncss.cn/.../jyzlbg2024.shtml` → 200，仅高校报告索引（非专业级）
- `gaokao.chsi.com.cn/zyck/zyqj/zyqx` → 412（需登录/反爬）
