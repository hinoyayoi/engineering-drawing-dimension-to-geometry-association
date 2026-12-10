"""生成离线标注复核报告。Build an offline annotation review report."""

from html import escape
from pathlib import Path
from urllib.parse import quote


# 低于此置信度的 OCR 记录优先复核。
# Prioritize OCR records below this confidence for review.
LOW_CONFIDENCE = 0.8

# 内嵌样式让本地报告无需网络。
# Embed styles so the local report works offline.
REPORT_STYLE = """
body { max-width: 112rem; margin: 2rem auto; padding: 0 1.25rem; color: #162535;
       background: #f6f8fa; font: 1rem/1.55 system-ui, sans-serif; }
main, section { min-width: 0; }
h1, h2, h3 { line-height: 1.25; overflow-wrap: anywhere; }
a { color: #14549d; }
article { margin-block: 2rem; }
.page-grid { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 1rem; }
.drawing { width: 100%; height: auto; display: block; background: white; }
.drawing rect { fill: none; stroke-width: 1.5; vector-effect: non-scaling-stroke; pointer-events: all; }
.drawing .pdf-text { stroke: #00778b; }
.drawing .ocr { stroke: #ba6100; }
.drawing .low { stroke: #a83324; stroke-dasharray: 4 2; }
.drawing a:hover rect, .drawing a:focus rect, .drawing a:target rect { stroke-width: 3; }
.table-scroll { max-height: 70vh; overflow: auto; background: white; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: .48rem .55rem; border-bottom: 1px solid #d5dee7; vertical-align: top; }
th { white-space: nowrap; position: sticky; top: 0; background: #eef3f7; }
td { overflow-wrap: anywhere; }
tr:target { background: #fff3c9; }
.needs-review { color: #8c360d; }
details { margin-top: .25rem; font-size: .875rem; }
ul { padding-inline-start: 1.5rem; }
@media (max-width: 960px) { .page-grid { grid-template-columns: 1fr; } .table-scroll { max-height: 60vh; } }
"""


def _page_section(page: dict, section_id: str, artifact_dir: str) -> str:
    """并排展示同一页的标注框和文字。Show one page's boxes and text side by side.

    Args:
        page: 包含图片、显示范围和标注的单页记录。 Page record with image, display bounds, and annotations.
        section_id: 报告中该页的 HTML 锚点。 HTML anchor for this page in the report.
        artifact_dir: 该样图产物目录的相对 URL。 Relative URL of this case's artifact directory.
    """
    page_number = page["page_index"] + 1
    x0, y0, x1, y1 = page["visible_box"]
    width, height = x1 - x0, y1 - y0
    image_url = f'{artifact_dir}/{quote(page["image"])}'
    boxes = []
    rows = []
    for index, annotation in enumerate(page["annotations"], 1):
        row_id = f"{section_id}-annotation-{index}"
        box_id = f"{row_id}-box"
        xmin, ymin, xmax, ymax = annotation["bbox"]
        text = escape(annotation["text"])
        label = escape(str(annotation["id"]))
        confidence = annotation["confidence"]
        is_pdf_text = annotation["source"] == "pdf_text"
        low_confidence = confidence is None or confidence < LOW_CONFIDENCE
        style = "pdf-text" if is_pdf_text else "ocr low" if low_confidence else "ocr"
        source = "PDF 文字" if is_pdf_text else "OCR · 低置信，待复核" if low_confidence else "OCR · 待复核"
        score = f"{confidence:.0%}" if confidence is not None else "—"

        # 两边共用锚点，让复核者可以在位置和文字之间跳转。
        # Link the box and row so a reviewer can move between position and text.
        boxes.append(
            f'<a id="{box_id}" href="#{row_id}" aria-label="{label} {text}">'
            f'<title>{label} {text}</title><rect class="{style}" x="{xmin:.3f}" y="{ymin:.3f}" '
            f'width="{xmax - xmin:.3f}" height="{ymax - ymin:.3f}"/></a>'
        )
        alternatives = annotation.get("ocr_alternatives") or []
        evidence = ""
        if alternatives:
            items = []
            for alternative in alternatives:
                value = alternative.get("confidence")
                alternative_score = f" · {value:.0%}" if value is not None else ""
                items.append(f'<li>{escape(alternative["text"])}{alternative_score}</li>')
            evidence = f"<details><summary>OCR 备选</summary><ul>{''.join(items)}</ul></details>"
        row_style = "" if is_pdf_text else ' class="needs-review"'
        rows.append(
            f'<tr id="{row_id}"><td><a href="#{box_id}">{label}</a></td>'
            f"<td>{text}{evidence}</td><td{row_style}>{source}</td><td>{score}</td></tr>"
        )

    # 使用显示页的坐标范围，裁剪或旋转后的图片与框线保持同一坐标系。
    # Use display-page coordinates so a cropped or rotated image stays aligned with its boxes.
    return f"""
<section id="{section_id}">
  <h3>第 {page_number} 页 · {len(rows)} 条识别记录</h3>
  <div class="page-grid">
    <svg class="drawing" xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {width} {height}"
         role="group" aria-label="第 {page_number} 页原图及可点击标注框">
      <image href="{image_url}" x="{x0}" y="{y0}" width="{width}" height="{height}" preserveAspectRatio="none"/>
      {''.join(boxes)}
    </svg>
    <div class="table-scroll" tabindex="0" aria-label="第 {page_number} 页识别记录">
      <table>
        <thead><tr><th scope="col">编号</th><th scope="col">识别文字</th><th scope="col">来源</th><th scope="col">置信度</th></tr></thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </div>
  </div>
</section>
"""


def _reference_section(evaluation: dict | None, case_id: str) -> str:
    """展示人工对照的命中数和未匹配项。Show matched counts and remaining manual reference entries.

    Args:
        evaluation: 人工对照统计，未提供对照时为 None。 Manual reference results, or None without a reference.
        case_id: 该样图的 HTML 锚点前缀。 HTML anchor prefix for this case.
    """
    if evaluation is None:
        return ""
    expected = evaluation["expected_count"]
    matched = evaluation["matched_count"]
    summary = f"<p>人工对照命中 <strong>{matched} / {expected}</strong>（文字及位置）</p>"
    missing = []
    for entry in evaluation["missing"]:
        page_number = entry["page_index"] + 1
        x, y = entry["point"]
        missing.append(
            f'<li><a href="#{case_id}-page-{page_number}">第 {page_number} 页</a> '
            f'{escape(entry["text"])} · ({x:.1f}, {y:.1f}) pt</li>'
        )
    if not missing:
        return summary
    return f"{summary}<details open><summary>未匹配 {len(missing)} 条</summary><ul>{''.join(missing)}</ul></details>"


def write_annotation_report(output: Path, cases: list[dict]) -> None:
    """写出供浏览器本地打开的图纸复核报告。Write a drawing review report for a local browser.

    Args:
        output: 报告及各样图产物所在的目录。 Directory containing the report and per-case artifacts.
        cases: 样图状态、逐页识别结果和可选人工对照。 Case statuses, page annotations, and optional manual evaluations.
    """
    sections = []
    for index, case in enumerate(cases, 1):
        case_id = f"case-{index}"
        name = escape(case["case"])
        if case["status"] != "ok":
            message = escape(case.get("error", "处理失败"))
            sections.append(f'<article><h2>{name}</h2><p class="needs-review">{message}</p></article>')
            continue
        artifact_dir = f'cases/{quote(case["case"])}'
        pages = [
            _page_section(page, f'{case_id}-page-{page["page_index"] + 1}', artifact_dir)
            for page in case["pages"]
        ]
        sections.append(
            f'<article><h2>{name}</h2><p><a href="{artifact_dir}/annotations.json">识别结果 JSON</a></p>'
            f'{_reference_section(case.get("evaluation"), case_id)}{"".join(pages)}</article>'
        )
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>工程图标注复核</title>
  <style>{REPORT_STYLE}</style>
</head>
<body><main>
  <h1>工程图标注复核</h1>
  <p>青色框来自 PDF 文字层，橙色框来自 OCR，红色虚线框为低置信 OCR。点击框线可定位文字记录。</p>
  {''.join(sections)}
</main></body>
</html>
"""
    (output / "report.html").write_text(html, encoding="utf-8")
