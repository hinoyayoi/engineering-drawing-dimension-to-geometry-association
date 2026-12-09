"""生成本地 PDF 对比预览和离线报告。

Render local PDF comparison previews and write an offline report.
"""

from html import escape
from pathlib import Path
from urllib.parse import quote

import pdfplumber


# 报告中的案例运行状态。
# Case run statuses displayed in the report.
STATUS_LABELS = {"ok": "成功", "error": "失败", "missing": "本次未运行"}

# 报告中的基线比较结论。
# Baseline comparison conclusions displayed in the report.
COMPARISON_LABELS = {
    "unchanged": "与基线相同",
    "changed": "与基线不同",
    "new": "新增案例",
    "removed": "本次已移除",
    "not_compared": "未选择基线",
    "unavailable": "无法比较",
}


def write_previews(source_pdf: Path, overlay_pdf: Path, case_dir: Path) -> list[tuple[str, str]]:
    """按页渲染原图与叠图，返回成对的相对文件名。

    Render the source and overlay page by page and return paired relative filenames.

    Args:
        source_pdf: 原始工程图 PDF 路径。 Path to the source drawing PDF.
        overlay_pdf: 已编号的叠图 PDF 路径。 Path to the numbered overlay PDF.
        case_dir: 保存逐页 PNG 预览的案例目录。 The case directory for page preview PNGs.
    """
    previews = []
    with pdfplumber.open(source_pdf) as source, pdfplumber.open(overlay_pdf) as overlay:
        for index, (source_page, overlay_page) in enumerate(zip(source.pages, overlay.pages, strict=True), 1):
            source_name = f"source-page-{index:03d}.png"
            overlay_name = f"overlay-page-{index:03d}.png"
            # 两张图使用相同的分辨率，便于逐页比较细节。
            # Keep resolution consistent so both views show the same level of detail.
            source_page.to_image(resolution=110, antialias=True).save(case_dir / source_name, quantize=False)
            overlay_page.to_image(resolution=110, antialias=True).save(case_dir / overlay_name, quantize=False)
            previews.append((source_name, overlay_name))
    return previews


def write_report(output_dir: Path, cases: list[dict], baseline: Path | None) -> None:
    """写出案例状态、计数及逐页对比图。

    Write case statuses, counts, and side-by-side comparisons for every page.

    Args:
        output_dir: 写入 report.html 的本次运行目录。 The current run directory where report.html is written.
        cases: 含状态、计数和预览文件名的案例记录。 Case records with statuses, counts, and preview filenames.
        baseline: 报告中标注的基线目录，未指定时为 None。 The baseline directory shown in the report, or None.
    """
    rows = []
    details = []
    for index, case in enumerate(cases, 1):
        name = escape(case["case"])
        status = case["status"]
        comparison = COMPARISON_LABELS[case["comparison"]]
        case_anchor = f"case-{index}"
        counts = f'{case["pages"]} / {case["segments"]} / {case["labels"]}' if status == "ok" else "—"
        previous_segments = case.get("previous_segments")
        previous_labels = case.get("previous_labels")
        previous_counts = f"{previous_segments} / {previous_labels}" if previous_segments is not None else "—"
        rows.append(
            f'<tr><th scope="row"><a href="#{case_anchor}">{name}</a></th>'
            f'<td class="{status}">{STATUS_LABELS[status]}</td><td>{counts}</td>'
            f"<td>{previous_counts}</td><td>{comparison}</td></tr>"
        )
        details.append(f'<section id="{case_anchor}"><h2>{name}</h2>')
        if status == "ok":
            # 相对 URL 需要编码文件名，报告移到其他目录后仍可离线打开。
            # Quote relative URLs so the report works offline when its directory is moved.
            artifact_dir = f'cases/{quote(case["case"])}'
            details.append(
                f'<p><a href="{artifact_dir}/overlay.pdf">打开叠图 PDF</a> · '
                f'<a href="{artifact_dir}/drawing.json">查看编号数据</a></p>'
            )
            for page, (source_name, overlay_name) in enumerate(case["previews"], 1):
                details.append(f'<h3>第 {page} 页</h3><div class="comparison">')
                for caption, filename in (("原图", source_name), ("编号叠图", overlay_name)):
                    image_url = f"{artifact_dir}/{quote(filename)}"
                    details.append(
                        f'<figure><figcaption>{caption}</figcaption><a href="{image_url}">'
                        f'<img src="{image_url}" alt="第 {page} 页{caption}，点击查看大图" loading="lazy">'
                        "</a></figure>"
                    )
                details.append("</div>")
        elif status == "missing":
            details.append("<p>仅在基线运行中出现。</p>")
        elif case.get("error"):
            details.append(f'<pre>{escape(case["error"])}</pre>')
        details.append("</section>")
    baseline_text = f"对比基线 {escape(baseline.name)}" if baseline is not None else "本次未指定对比基线"
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>工程图案例报告</title>
  <style>
    body {{ margin: 2rem auto; padding: 0 1rem; max-width: 90rem; color: #162535;
      background: #f6f8fa; font: 1rem/1.55 system-ui, sans-serif; }}
    h1, h2, h3 {{ line-height: 1.25; }}
    a {{ color: #164998; }}
    section {{ margin-block: 2rem; }}
    .summary {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; background: white; }}
    th, td {{ text-align: left; padding: .65rem; border-bottom: 1px solid #d5dee7; }}
    td {{ white-space: nowrap; }}
    .ok {{ color: #136137; }}
    .error {{ color: #9b281b; }}
    .comparison {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .8rem; }}
    figure {{ margin: 0; padding: .75rem; background: white; border: 1px solid #d5dee7; }}
    figcaption {{ margin-bottom: .4rem; font-weight: 600; }}
    img {{ display: block; width: 100%; height: auto; }}
    pre {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
    @media (max-width: 650px) {{ .comparison {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <main>
    <h1>工程图案例报告</h1>
    <p>{baseline_text}</p>
    <div class="summary">
      <table>
        <thead><tr><th scope="col">案例</th><th scope="col">运行状态</th>
          <th scope="col">页 / 线段 / 叠图编号</th><th scope="col">基线线段 / 编号</th>
          <th scope="col">对比结果</th></tr></thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </div>
    {''.join(details)}
  </main>
</body>
</html>
"""
    (output_dir / "report.html").write_text(html, encoding="utf-8")
