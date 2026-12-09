"""比较同一案例的当前结果和基线。

Compare the current output of a case with its baseline.
"""

import json
from pathlib import Path


def compare_case(case: str, case_dir: Path, previous: dict | None, baseline: Path | None) -> str:
    """比较当前的页级数据与基线，区分相同、变化、新增和无可比结果。

    Compare page-level data and distinguish unchanged, changed, new, and unavailable results.

    Args:
        case: 案例的相对 PDF 路径。 The case's relative PDF path.
        case_dir: 当前案例的产物目录。 The artifact directory for the current case.
        previous: 基线中的案例记录，缺失时为 None。 The baseline case record, or None if absent.
        baseline: 基线运行目录，未指定时为 None。 The baseline run directory, or None to skip comparison.
    """
    if baseline is None:
        return "not_compared"
    if previous is None or previous["status"] == "missing":
        return "new"
    if previous["status"] != "ok":
        return "unavailable"
    previous_drawing = json.loads((baseline / "cases" / case / "drawing.json").read_text(encoding="utf-8"))
    drawing = json.loads((case_dir / "drawing.json").read_text(encoding="utf-8"))
    # 数量可能相同而坐标或锚点不同，所以比较完整的页级数据。
    # Compare complete page data so unchanged counts do not hide shifted anchors.
    return "unchanged" if drawing["pages"] == previous_drawing["pages"] else "changed"
