"""汇总几何和标注识别的本地报告。

Combine the local geometry and annotation recognition reports.
"""

from html import escape
from pathlib import Path

from .case_report import COMPARISON_LABELS, STATUS_LABELS


def write_combined_report(output: Path, geometry_records: list[dict], ocr_records: list[dict]) -> None:
    """保存逐样图汇总和可展开的阶段报告。

    Write the per-case summary and expandable stage reports.

    Args:
        output: 同时包含 geometry/ 和 ocr/ 报告目录的输出路径。 Output directory containing both stage reports.
        geometry_records: 几何工作流返回的样图记录。 Case records returned by the geometry workflow.
        ocr_records: 标注识别工作流返回的样图记录。 Case records returned by the annotation workflow.
    """
    geometry_by_case = {record["case"]: record for record in geometry_records}
    ocr_by_case = {record["case"]: record for record in ocr_records}
    rows = []
    # 保留仅出现在几何基线中的样图，便于查看本次移除项。
    # Include baseline-only cases so removals are visible.
    for case in sorted(geometry_by_case.keys() | ocr_by_case.keys()):
        geometry = geometry_by_case.get(case)
        geometry_summary = "本次未运行"
        if geometry is not None:
            geometry_summary = STATUS_LABELS[geometry["status"]]
            if geometry["status"] == "ok":
                geometry_summary += f' · {geometry["segments"]} 条线段'
            comparison = geometry["comparison"]
            if comparison in ("unchanged", "changed", "new", "removed"):
                geometry_summary += f" · {COMPARISON_LABELS[comparison]}"

        ocr = ocr_by_case.get(case)
        ocr_summary = "本次未运行"
        reference_summary = "—"
        if ocr is not None:
            ocr_summary = STATUS_LABELS[ocr["status"]]
            if ocr["status"] == "ok":
                ocr_summary += f' · {ocr["pdf_text_count"]} 条 PDF 文字 · {ocr["ocr_only_count"]} 条 OCR 待复核'
                if evaluation := ocr.get("evaluation"):
                    reference_summary = f'{evaluation["matched_count"]} / {evaluation["expected_count"]}'
        rows.append(
            f'<tr><th scope="row">{escape(case)}</th>'
            f"<td>{geometry_summary}</td><td>{ocr_summary}</td><td>{reference_summary}</td></tr>"
        )

    # 内嵌阶段报告可直接复用原有页面交互及其相对资源路径。
    # Embed the stage reports to retain their interactions and relative asset paths.
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>工程图运行报告</title>
  <style>
    body {{ max-width: 112rem; margin: 2rem auto; padding: 0 1rem; color: #162535;
      background: #f6f8fa; font: 1rem/1.55 system-ui, sans-serif; }}
    h1 {{ line-height: 1.25; }}
    a {{ color: #164998; }}
    .table-scroll {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; background: white; }}
    th, td {{ text-align: left; padding: .65rem; border-bottom: 1px solid #d5dee7; }}
    th[scope="row"] {{ overflow-wrap: anywhere; }}
    details {{ margin-block: 1rem; padding: .8rem; border: 1px solid #d5dee7; background: white; }}
    summary {{ cursor: pointer; font-weight: 600; }}
    iframe {{ display: block; box-sizing: border-box; width: 100%; height: 75vh;
      min-height: 24rem; border: 1px solid #d5dee7; }}
  </style>
</head>
<body><main>
  <h1>工程图运行报告</h1>
  <div class="table-scroll">
    <table>
      <thead><tr><th scope="col">样图</th><th scope="col">线段编号</th>
        <th scope="col">标注识别</th><th scope="col">人工对照命中 / 总数</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
  </div>
  <details open>
    <summary>线段编号</summary>
    <p><a href="geometry/report.html">单独打开线段编号报告</a></p>
    <iframe src="geometry/report.html" title="线段编号报告" loading="lazy"></iframe>
  </details>
  <details open>
    <summary>标注识别</summary>
    <p><a href="ocr/report.html">单独打开标注识别报告</a></p>
    <iframe src="ocr/report.html" title="标注识别报告" loading="lazy"></iframe>
  </details>
</main></body>
</html>
"""
    (output / "report.html").write_text(html, encoding="utf-8")
