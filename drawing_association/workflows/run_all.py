"""复用两条独立工作流并汇总报告。

Reuse the two independent workflows and combine their reports.
"""

from pathlib import Path

from drawing_association.visualization.combined_report import write_combined_report

from .recognize_annotations import run_annotation_cases
from .run_cases import run_cases


def run_all(
    source: Path,
    output: Path,
    baseline: Path | None = None,
    reference: Path | None = None,
) -> dict[str, list[dict]]:
    """分别执行线段编号和标注识别，生成统一报告。

    Run line numbering and annotation OCR independently, then write their combined report.

    Args:
        source: 一张 PDF 或样图目录。 A single PDF or directory of case PDFs.
        output: 总报告及各阶段产物所在的目录。 Directory for the combined report and stage artifacts.
        baseline: 线段编号的基线目录，None 表示跳过对比。 Geometry baseline directory, or None to skip comparison.
        reference: 单图的 OCR 人工参考 JSON，None 表示跳过验收。 Manual OCR reference for one PDF, or None to skip evaluation.
    """
    geometry_records = run_cases(source, output / "geometry", baseline)
    ocr_records = run_annotation_cases(source, output / "ocr", reference)
    write_combined_report(output, geometry_records, ocr_records)
    return {"geometry": geometry_records, "ocr": ocr_records}
