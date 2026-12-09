"""编排单张或批量矢量 PDF 的视图切片。

Orchestrate view slicing for one drawing or a batch of vector PDFs.
"""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium

from drawing_association.slicing.config import SliceConfig
from drawing_association.slicing.pipeline import slice_page
from drawing_association.slicing.render import (
    build_manifest,
    render_overlay,
    render_slice,
    write_manifest,
)
from drawing_association.workflows.run_cases import read_cases


def parse_pages(value: str | None) -> set[int] | None:
    """解析 1 起始的页码表达式。Parse a 1-based page specification.

    Args:
        value: 形如 "1,3" 或 "2-4" 的页码表达式，None 表示全部页。
            A page expression such as "1,3" or "2-4"; None selects all pages.
    """
    if not value:
        return None
    pages: set[int] = set()
    for chunk in value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            start, end = chunk.split("-", 1)
            pages.update(range(int(start), int(end) + 1))
        else:
            pages.add(int(chunk))
    return pages


def slice_drawing(
    source: Path,
    output_dir: Path,
    config: SliceConfig,
    pages: set[int] | None = None,
) -> dict:
    """生成一张 PDF 的切片、叠图和清单，并返回清单。Write slices, overlays, and a manifest for one PDF, then return the manifest.

    Args:
        source: 输入矢量 PDF 的路径。 The input vector PDF path.
        output_dir: 保存切片、叠图和 slices.json 的目录。 The directory for slices, overlays, and slices.json.
        config: 切片配置。 The slicing configuration.
        pages: 要处理的 1 起始页码集合，None 表示全部页。 1-based pages to process, or None for all pages.
    """
    source = source.resolve()
    output_dir = output_dir.resolve()
    # 两个 PDF 库读取同一份字节，保证提取坐标和渲染页面一致。
    # Give both PDF libraries the same bytes so extraction and rendering agree.
    drawing_bytes = source.read_bytes()
    document = pdfium.PdfDocument(BytesIO(drawing_bytes))
    results = []

    with pdfplumber.open(BytesIO(drawing_bytes)) as pdf:
        for index, page in enumerate(pdf.pages):
            page_number = index + 1
            if pages is not None and page_number not in pages:
                continue

            result = slice_page(page, config, page_number=page_number)
            results.append(result)

            for order, region in enumerate(result.slices, start=1):
                slice_id = f"p{page_number:02d}_s{order:03d}"
                png_path = output_dir / f"page_{page_number:02d}" / f"{slice_id}.png"
                render_slice(
                    document,
                    index,
                    result.width,
                    result.height,
                    region.bbox,
                    config.dpi,
                    png_path,
                )

            render_overlay(
                document,
                index,
                result,
                scale=2.0,
                out_path=output_dir / f"overlay_page_{page_number:02d}.png",
            )

    if not any(result.slices for result in results):
        raise ValueError("No view slices found.")

    manifest = build_manifest(source, results, config, output_dir)
    write_manifest(manifest, output_dir / "slices.json")
    return manifest


def slice_cases(
    source: Path,
    output: Path,
    config: SliceConfig,
    pages: set[int] | None = None,
) -> list[dict]:
    """运行一个 PDF 或目录下的全部案例，返回每个案例的状态。Run one PDF or every case in a directory and return per-case status.

    Args:
        source: 一张 PDF 或待递归扫描的目录。 A single PDF or a directory to scan recursively.
        output: 保存所有案例产物的运行目录。 The run directory for all case outputs.
        config: 切片配置。 The slicing configuration.
        pages: 要处理的 1 起始页码集合，None 表示全部页。 1-based pages to process, or None for all pages.
    """
    source = source.resolve()
    output = output.resolve()
    if source.is_dir() and output.is_relative_to(source):
        raise ValueError("The output folder must be outside the input folder.")

    records = []
    for case, source_pdf in read_cases(source).items():
        case_dir = output / "cases" / case
        # 每个案例独立运行，坏文件只影响本案例和命令的退出状态。
        # Isolate failures per case so one bad PDF does not block the rest of the run.
        try:
            manifest = slice_drawing(source_pdf, case_dir, config, pages)
            records.append(
                {
                    "case": case,
                    "status": "ok",
                    "pages": len(manifest["pages"]),
                    "slices": sum(len(page["slices"]) for page in manifest["pages"]),
                    "manifest": f"cases/{case}/slices.json",
                }
            )
        except Exception as exc:
            records.append(
                {
                    "case": case,
                    "status": "error",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    records.sort(key=lambda record: record["case"])
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return records
