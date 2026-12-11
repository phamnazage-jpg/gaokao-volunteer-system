#!/usr/bin/env python3
"""将 zjsxply/China-Discipline-Evaluation 的 original_data.csv 转为项目学科评估维度数据。
数据性质：第五轮学科评估【官宣汇总】(各校自宣拼凑, 每条带原始出处+存档)。
  - 教育部官方不公开第五轮结果, 此为公开可查证的官方渠道自宣汇总, evidence_level=seed_estimated
  - 每条保留: 等级原话/推测等级(或第四轮)/来源/渠道/链接/存档
输出: data/majors_catalog/discipline_eval_5th/
  discipline_index.json  (按学科聚合, 主入口)
  by_school.json         (按学校聚合)
  raw_records.json       (全部760条原始记录)
用法: python3 scripts/import_discipline_eval_5th.py --csv <原csv>
"""

import csv
import io
import json
import os
import argparse
import datetime
import collections
import re as _re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "data", "majors_catalog", "discipline_eval_5th")

PROVENANCE = {
    "evidence_level": "seed_estimated",
    "source_repo": "https://github.com/zjsxply/China-Discipline-Evaluation",
    "declared_source": "教育部第五轮学科评估（各校官方渠道自宣汇总）",
    "note": "教育部第五轮学科评估官方不公开（以保密件定向反馈各高校，不得公开），本数据为各校在官网/公众号/贺词等官方渠道自行披露的结果汇总，每条带原始出处；等级原话参差、部分为模糊表述，仅供参考，不作为录取依据。官方完整榜单未公开。",
    "fetched_at": None,
    "verified_by": "agent:import_discipline_eval_5th.py",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    raw = open(args.csv, "rb").read()
    txt = raw.decode("gbk", errors="ignore")
    rows = list(csv.reader(io.StringIO(txt)))
    # 列: 学校,学科,等级/结果,推测等级或第四轮等级,时间,来源,渠道,标题,链接,备注,存档
    recs = []
    for r in rows[1:]:
        if len(r) < 11 or not r[0].strip() or not r[1].strip():
            continue
        recs.append(
            {
                "school": r[0].strip(),
                "discipline": r[1].strip(),
                "grade_raw": r[2].strip(),
                "grade_inferred": r[3].strip(),
                "time": r[4].strip(),
                "source": r[5].strip(),
                "channel": r[6].strip(),
                "title": r[7].strip(),
                "url": r[8].strip(),
                "note": r[9].strip(),
                "archive": r[10].strip(),
            }
        )
    # 按学科聚合
    by_disc = collections.defaultdict(list)
    by_school = collections.defaultdict(list)
    # 伪学科过滤: "11个学科""多个学科""其他各个学科""80%学科""学校排位进入前40%学科数"等
    # 是原文"某校X个学科获评"的整体表述被误当学科名，非真实一级学科，剔除。

    def _is_real_discipline(name: str) -> bool:
        if not name or len(name) < 2 or len(name) > 12:
            return False
        if _re.search(
            r"\d+个学科|多个学科|各个学科|学科数|%学科|个优势|排位进入", name
        ):
            return False
        # 泛称/整体表述(非具体一级学科): A类学科/一批学科/上榜学科/各学科/主体学科/高峰学科等
        if _re.search(
            r"(各类|各|多|A类|B类|一批|上榜|主体|参评|大部分|绝大多数|近半数|半数|高峰|高水平|基础|主干)学科$",
            name,
        ):
            return False
        if name.endswith("门类") or name.endswith("主干学科"):
            return False
        # 剩余极端杂项: "参评学科中60%""近半数一级博士点学科""社会科学类学科""信息管理学院学科"
        if _re.search(r"学科中\d|级博士点学科|社会科学类学科|管理学院学科", name):
            return False
        return True

    for x in recs:
        if not _is_real_discipline(x["discipline"]):
            continue
        by_disc[x["discipline"]].append(x)
        by_school[x["school"]].append(x)
    # 学科索引: 每学科每校取一条(去重: 同校同学科保留 grade_raw 最具体的一条)
    disc_out = {}
    for disc, items in by_disc.items():
        seen = {}
        for it in items:
            s = it["school"]
            # 优先保留 grade_raw 明确(A+/A/A-/B+/...)的
            if s not in seen or (len(it["grade_raw"]) < len(seen[s]["grade_raw"])):
                seen[s] = it
        disc_out[disc] = {
            "discipline": disc,
            "count": len(seen),
            "schools": sorted(seen.values(), key=lambda x: x["school"]),
        }
    today = datetime.date.today().isoformat()
    if not args.apply:
        print(f"[DRY] 记录{len(recs)}条 学科{len(by_disc)} 学校{len(by_school)}")
        print("学科样例:", list(by_disc)[:5])
        return
    os.makedirs(OUT, exist_ok=True)
    prov = dict(PROVENANCE)
    prov["last_verified_at"] = today
    json.dump(
        {
            "meta": {
                "year": 5,
                "generated_at": today,
                "record_count": len(recs),
                "discipline_count": len(by_disc),
                "school_count": len(by_school),
                "provenance": prov,
            },
            "disciplines": {k: disc_out[k] for k in sorted(disc_out)},
        },
        open(os.path.join(OUT, "discipline_index.json"), "w"),
        ensure_ascii=False,
        indent=1,
    )
    json.dump(
        {
            "meta": {
                "generated_at": today,
                "school_count": len(by_school),
                "provenance": prov,
            },
            "schools": {
                k: sorted(v, key=lambda x: x["discipline"])
                for k, v in sorted(by_school.items())
            },
        },
        open(os.path.join(OUT, "by_school.json"), "w"),
        ensure_ascii=False,
        indent=1,
    )
    json.dump(
        {
            "meta": {
                "generated_at": today,
                "record_count": len(recs),
                "provenance": prov,
            },
            "records": recs,
        },
        open(os.path.join(OUT, "raw_records.json"), "w"),
        ensure_ascii=False,
        indent=1,
    )
    print(f"已写入 {OUT}: {len(recs)}条 / {len(by_disc)}学科 / {len(by_school)}学校")


if __name__ == "__main__":
    main()
