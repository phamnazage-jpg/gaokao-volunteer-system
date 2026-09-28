from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Optional

from .models import EnrollmentDataError, EnrollmentRecord

DEFAULT_ROOT = Path(__file__).resolve().parent


@dataclass
class ProvinceEnrollment:
    province: str
    year: int
    records: list[EnrollmentRecord]
    provenance: dict[str, Any] = field(default_factory=dict)


class EnrollmentLoader:
    """加载 `data/enrollment/<slug>.json`（每省一个文件）。

    文件结构::

        {
          "province": "贵州",
          "year": 2026,
          "provenance": {"publisher": "...", "url": "...", "fetched_at": "..."},
          "records": [ { "school": "...", "min_score": 580, ... } ]
        }
    """

    def __init__(self, root: Path | str = DEFAULT_ROOT) -> None:
        self._root = Path(root)

    @classmethod
    def from_root(cls, root: Path | str = DEFAULT_ROOT) -> "EnrollmentLoader":
        return cls(root)

    def _files(self) -> list[Path]:
        if not self._root.exists():
            return []
        return sorted(
            p for p in self._root.glob("*.json") if not p.name.startswith("_")
        )

    def list_provinces(self) -> list[str]:
        provinces: list[str] = []
        for path in self._files():
            data = self._read(path)
            if data is not None and data.get("province"):
                provinces.append(str(data["province"]))
        return provinces

    def load_province(self, province: str) -> Optional[ProvinceEnrollment]:
        for path in self._files():
            data = self._read(path)
            if data is None or str(data.get("province") or "") != province:
                continue
            year = int(data.get("year") or 0)
            records = [
                EnrollmentRecord.from_dict(
                    {**item, "province": province, "year": item.get("year", year)}
                )
                for item in (data.get("records") or [])
            ]
            return ProvinceEnrollment(
                province=province,
                year=year,
                records=records,
                provenance=dict(data.get("provenance") or {}),
            )
        return None

    def iter_records(
        self, *, province: Optional[str] = None, year: Optional[int] = None
    ) -> Iterator[EnrollmentRecord]:
        for path in self._files():
            data = self._read(path)
            if data is None:
                continue
            file_province = str(data.get("province") or "")
            if province is not None and file_province != province:
                continue
            loaded = self.load_province(file_province)
            if loaded is None:
                continue
            for record in loaded.records:
                if year is None or record.year == year:
                    yield record

    def _read(self, path: Path) -> Optional[dict[str, Any]]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise EnrollmentDataError(f"无法读取 {path.name}: {exc}") from exc
        if not isinstance(data, dict):
            raise EnrollmentDataError(f"{path.name} 顶层应为对象")
        return data
