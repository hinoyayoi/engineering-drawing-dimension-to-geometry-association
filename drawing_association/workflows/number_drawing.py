"""执行单张工程图的解析、编号和叠图输出。

Orchestrate extraction, numbering, and overlay output for one drawing.
"""

import json
from importlib.metadata import version
from io import BytesIO

import pdfplumber
from pypdf import PdfReader, PdfWriter

from drawing_association.geometry.pdf_paths import COORDINATE_DECIMALS, extract_page
from drawing_association.visualization.overlay import add_overlay


def number_drawing(source, output_dir):
    """生成绘图 JSON 和 PDF 叠图，并返回解析结果供批量测试使用。

    Write drawing JSON and a PDF overlay, and return the result for batch runs.

    Args:
        source: 输入矢量 PDF 的 Path 对象。 The Path to the input vector PDF.
        output_dir: 保存 drawing.json 和 overlay.pdf 的目录。 The directory for drawing.json and overlay.pdf.
    """
    overlay = output_dir / "overlay.pdf"
    drawing_json = output_dir / "drawing.json"
    # 允许用旧叠图作为输入，但输出路径不能指向该输入文件。
    # An existing overlay can be an input, but no output path may point to that input.
    for path in (overlay, drawing_json):
        if source.resolve() == path.resolve() or (path.exists() and source.samefile(path)):
            raise ValueError("The output would overwrite the source drawing.")
    # 两个 PDF 库读取同一份数据，保持图元提取和叠图对应。
    # Give both PDF libraries the same bytes so extraction and overlay match.
    drawing_bytes = source.read_bytes()
    writer = PdfWriter(clone_from=PdfReader(BytesIO(drawing_bytes)))
    with pdfplumber.open(BytesIO(drawing_bytes)) as document:
        pages = []
        for page, pdf_page in zip(document.pages, writer.pages, strict=True):
            page_data = extract_page(page, pdf_page)
            page_data["overlay_label_count"] = add_overlay(pdf_page, page_data, page)
            pages.append(page_data)
    if not any(page["line_segments"] for page in pages):
        raise ValueError("No stroked vector line segments found.")
    output_dir.mkdir(parents=True, exist_ok=True)
    drawing = {
        "parser": f"pdfplumber {version('pdfplumber')}",
        "coordinate_system": "rotated MediaBox, origin top_left, x right, y down",
        "coordinate_precision_pdf_units": 10 ** -COORDINATE_DECIMALS,
        "pages": pages,
    }
    writer.write(overlay)
    drawing_json.write_text(json.dumps(drawing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return drawing
