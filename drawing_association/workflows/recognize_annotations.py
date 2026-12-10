"""编排独立的工程图标注识别流程。

Run drawing annotation recognition independently of geometry processing.
"""

import json
from pathlib import Path

import pdfplumber
from pypdf import PdfReader

from drawing_association.annotations.merge import merge_annotations
from drawing_association.annotations.native_text import extract_native_text
from drawing_association.annotations.ocr_engine import create_ocr_engine, recognize_page
from drawing_association.evaluation.annotation_reference import evaluate_annotations
from drawing_association.geometry.page_coordinates import page_display_coordinates
from drawing_association.visualization.annotation_report import write_annotation_report

from .case_inputs import read_cases


# 整页以 288 DPI 渲染，让小字号标注仍有足够的像素。
# Render at 288 DPI so small dimension text has enough pixels.
OCR_DPI = 288


def recognize_drawing(source: Path, case_dir: Path, engine) -> list[dict]:
    """提取一张图各页的文字候选，并保存对应的页面预览。

    Extract text candidates for each page and save the matching source preview.

    Args:
        source: 输入工程图 PDF。 The source drawing PDF.
        case_dir: 单个案例的输出目录。 Output directory for this case.
        engine: 本次运行共用的本地 OCR 引擎。 The local OCR engine shared by the run.
    """
    native_pages = extract_native_text(source)
    reader = PdfReader(source)
    case_dir.mkdir(parents=True, exist_ok=True)
    output_pages = []
    with pdfplumber.open(source) as document:
        for page_index, (page, source_page, native) in enumerate(
            zip(document.pages, reader.pages, native_pages, strict=True)
        ):
            coordinates = page_display_coordinates(page, source_page)
            image = page.to_image(resolution=OCR_DPI, antialias=True).original
            image_name = f"page-{page_index + 1:03d}.png"
            image.save(case_dir / image_name)
            left, top, right, bottom = coordinates["visible_box"]
            unit_x = (right - left) / image.width
            unit_y = (bottom - top) / image.height
            # 整页栅格对应 PDF 的可见范围，OCR 像素框需映射回同一页面坐标。
            # Map OCR pixels from the visible raster back to the shared page coordinates.
            ocr = recognize_page(engine, image)
            for candidate in ocr:
                x0, y0, x1, y1 = candidate["bbox"]
                candidate["bbox"] = [
                    left + x0 * unit_x, top + y0 * unit_y,
                    left + x1 * unit_x, top + y1 * unit_y,
                ]
            output_pages.append({
                "page_index": page_index,
                "image": image_name,
                **coordinates,
                "ocr_candidate_count": len(ocr),
                "annotations": merge_annotations(native, ocr, page_index),
            })
    return output_pages


def run_annotation_cases(source: Path, output: Path, reference: Path | None = None) -> list[dict]:
    """识别单图或一批图，写入 JSON 和逐页复核报告。

    Recognize one or more drawings and write JSON and a page review report.

    Args:
        source: 单个 PDF 或样图目录。 A single PDF or directory of sample PDFs.
        output: 保存所有案例产物的运行目录。 Output directory for all case artifacts.
        reference: 单图的人工参考 JSON，None 表示跳过验收。 Single-drawing reference JSON, or None to skip evaluation.
    """
    sources = read_cases(source)
    if reference is not None and len(sources) != 1:
        raise ValueError("An annotation reference requires exactly one PDF.")
    output.mkdir(parents=True, exist_ok=True)
    engine = create_ocr_engine()
    results = []
    for case, source_pdf in sources.items():
        case_dir = output / "cases" / case
        try:
            pages = recognize_drawing(source_pdf, case_dir, engine)
            annotations = [page["annotations"] for page in pages]
            evaluation = evaluate_annotations(annotations, reference) if reference is not None else None
            drawing = {
                "coordinate_system": "rotated MediaBox, origin top_left, x right, y down",
                "pages": pages,
                "evaluation": evaluation,
            }
            (case_dir / "annotations.json").write_text(
                json.dumps(drawing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        except Exception as exc:
            results.append({"case": case, "status": "error", "error": f"{type(exc).__name__}: {exc}"})
            continue
        results.append({
            "case": case,
            "status": "ok",
            "pages": pages,
            "evaluation": evaluation,
            "pdf_text_count": sum(item["source"] == "pdf_text" for page in annotations for item in page),
            "ocr_only_count": sum(item["source"] == "ocr" for page in annotations for item in page),
        })
    summary = [{key: value for key, value in result.items() if key != "pages"} for result in results]
    (output / "results.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_annotation_report(output, results)
    return results
