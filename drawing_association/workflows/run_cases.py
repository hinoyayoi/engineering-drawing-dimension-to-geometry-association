"""发现样图并编排批量处理和结果记录。

Discover drawing cases and orchestrate their processing and result recording.
"""

import json
from pathlib import Path

from drawing_association.evaluation.baseline import compare_case
from drawing_association.visualization.case_report import write_previews, write_report

from .number_drawing import number_drawing


def read_cases(source: Path) -> dict[str, Path]:
    """读取一个 PDF 或递归读取目录下的 PDF，以相对路径作为案例名。

    Read one PDF or discover PDFs recursively, keyed by relative path.

    Args:
        source: 一张 PDF 或待递归扫描的目录。 A single PDF or a directory to scan recursively.
    """
    root = source if source.is_dir() else source.parent
    paths = source.rglob("*") if source.is_dir() else (source,)
    cases = {
        path.relative_to(root).as_posix(): path
        for path in paths
        if path.suffix.lower() == ".pdf" and path.is_file()
    }
    if not cases:
        raise ValueError(f"No PDF cases found in {source}")
    return dict(sorted(cases.items()))


def run_cases(source: Path, output: Path, baseline: Path | None = None) -> list[dict]:
    """运行每个案例并保存产物和报告，返回可供脚本检查的结果。

    Run each case, save artifacts and the report, and return the case results.

    Args:
        source: 一张 PDF 或样图目录。 A single PDF or a directory of case PDFs.
        output: 保存本次产物和报告的运行目录。 The directory for this run's artifacts and report.
        baseline: 之前的运行目录，默认为 None，跳过对比。 A prior run directory, with None skipping comparison.
    """
    source = source.resolve()
    output = output.resolve()
    if source.is_dir() and output.is_relative_to(source):
        raise ValueError("The output folder must be outside the input folder.")
    if baseline is not None:
        baseline = baseline.resolve()
        if output == baseline:
            raise ValueError("Use an output folder separate from the baseline.")
        with (baseline / "results.json").open(encoding="utf-8") as stream:
            previous_cases = {record["case"]: record for record in json.load(stream)}
    else:
        previous_cases = {}

    sources = read_cases(source)
    records = []
    for case, source_pdf in sources.items():
        previous = previous_cases.get(case, {})
        record = {
            "case": case,
            "previous_segments": previous.get("segments"),
            "previous_labels": previous.get("labels"),
        }
        case_dir = output / "cases" / case
        # 每个案例独立运行，坏文件只影响本案例和命令的退出状态。
        # Isolate failures per case so one bad PDF does not block the rest of the run.
        try:
            drawing = number_drawing(source_pdf, case_dir)
            pages = drawing["pages"]
            previews = write_previews(source_pdf, case_dir / "overlay.pdf", case_dir)
            comparison = compare_case(case, case_dir, previous or None, baseline)
        except Exception as exc:
            record.update(status="error", comparison="unavailable", error=f"{type(exc).__name__}: {exc}")
        else:
            record.update(
                status="ok",
                comparison=comparison,
                pages=len(pages),
                segments=sum(len(page["line_segments"]) for page in pages),
                labels=sum(page["overlay_label_count"] for page in pages),
                previews=previews,
            )
        records.append(record)

    # 基线中曾成功但当前输入已移除的案例也保留一行。
    # Keep a row for successful baseline cases that are missing from the current inputs.
    for case, previous in previous_cases.items():
        if case not in sources and previous["status"] == "ok":
            records.append({
                "case": case,
                "status": "missing",
                "comparison": "removed",
                "previous_segments": previous["segments"],
                "previous_labels": previous["labels"],
            })
    records.sort(key=lambda record: record["case"])
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_report(output, records, baseline)
    return records
