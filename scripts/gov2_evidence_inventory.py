"""GOV-2 证据续期核验：提取全部证据的官方来源元数据。

不做任何日期修改。仅导出：rule_id / province / 当前复核日期 / 官方 URL 列表 /
官方原文摘录，供人工或脚本逐份回源核验。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "rules" / "_evidence"
REVIEW_RE = re.compile(r"下次复核时间\s*[:：]\s*(\S+)")
URL_RE = re.compile(r"""https?://[^\s)"'\">]+""")


def main() -> None:
    rows: list[dict[str, Any]] = []
    for prov_dir in sorted(EVID.iterdir()):
        if not prov_dir.is_dir():
            continue
        for f in sorted(prov_dir.glob("*.md")):
            if f.name == "INDEX.md":
                continue
            text = f.read_text(encoding="utf-8")
            rule_id = f.stem
            review = REVIEW_RE.search(text)
            urls = URL_RE.findall(text)
            # 去重保持顺序
            seen, uniq_urls = set(), []
            for u in urls:
                u = u.rstrip(".,，。")
                if u not in seen:
                    seen.add(u)
                    uniq_urls.append(u)
            rows.append(
                {
                    "rule_id": rule_id,
                    "province": prov_dir.name,
                    "review_date_raw": review.group(1) if review else None,
                    "n_urls": len(uniq_urls),
                    "urls": uniq_urls,
                }
            )
    out = ROOT / "reports" / "gov2_evidence_inventory.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {"total": len(rows), "rows": rows},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    n_prov = len({r["province"] for r in rows})
    n_with_url = sum(1 for r in rows if r["n_urls"] > 0)
    n_no_review = sum(1 for r in rows if not r["review_date_raw"])
    print(
        f"证据条目: {len(rows)}  省份: {n_prov}  有官方URL: {n_with_url}  无复核日期: {n_no_review}"
    )
    print(f"已导出: {out}")


if __name__ == "__main__":
    main()
