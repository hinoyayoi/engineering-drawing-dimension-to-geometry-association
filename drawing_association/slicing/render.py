"""渲染切片 PNG、QA 叠图和 JSON 清单。

Render slice PNGs, QA overlays, and the JSON manifest.
"""

from __future__ import annotations

import json
from importlib.metadata import version
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont

from .boxes import BBox
from .config import SliceConfig
from .pipeline import PageResult


def render_slice(
    document: pdfium.PdfDocument,
    page_index: int,
    page_width: float,
    page_height: float,
    bbox: BBox,
    dpi: int,
    out_path: Path,
) -> tuple[int, int]:
    """按 PDF 页面坐标裁剪并渲染一张 PNG 切片。Render one PNG slice from a PDF page box.

    Args:
        document: 已打开的 pypdfium2 文档。 The opened pypdfium2 document.
        page_index: 0 起始的页索引。 The 0-based page index.
        page_width: 页面宽度，单位为 PDF 点。 The page width in PDF points.
        page_height: 页面高度，单位为 PDF 点。 The page height in PDF points.
        bbox: 切片范围，左上原点坐标。 The slice box in top-left-origin coordinates.
        dpi: 输出分辨率。 The output resolution in dots per inch.
        out_path: PNG 输出路径。 The destination PNG path.
    """
    scale = dpi / 72.0
    # pypdfium2 的 crop 为左、下、右、上的裁切量，需把左上原点坐标换算成页边距。
    # pypdfium2 takes left, bottom, right, top cut amounts, so convert the top-left box to margins.
    crop = (
        max(0.0, bbox.x0),
        max(0.0, page_height - bbox.y1),
        max(0.0, page_width - bbox.x1),
        max(0.0, bbox.y0),
    )
    bitmap = document[page_index].render(scale=scale, crop=crop)
    image = bitmap.to_pil()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")
    return image.size


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """加载叠图标注字体，缺失时退回 Pillow 默认字体。Load an overlay label font, falling back to Pillow's default.

    Args:
        size: 字体大小，单位为像素。 The font size in pixels.
    """
    for candidate in (
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def render_overlay(
    document: pdfium.PdfDocument,
    page_index: int,
    result: PageResult,
    scale: float,
    out_path: Path,
) -> None:
    """把内图框、标题栏和切片框画回原页。Draw the inner frame, title block, and slice boxes back onto the page.

    Args:
        document: 已打开的 pypdfium2 文档。 The opened pypdfium2 document.
        page_index: 0 起始的页索引。 The 0-based page index.
        result: 该页的切片结果。 The page's slicing result.
        scale: 页面点到位图的缩放比例。 Scale from page points to bitmap pixels.
        out_path: 叠图 PNG 输出路径。 The destination overlay PNG path.
    """
    bitmap = document[page_index].render(scale=scale)
    image = bitmap.to_pil().convert("RGB")
    draw = ImageDraw.Draw(image)
    font_size = max(14, int(11 * scale))
    font = _load_font(font_size)

    def px(bbox: BBox) -> tuple[int, int, int, int]:
        """把页面坐标包围盒换算成像素矩形。Convert a page-space box to a pixel rectangle.

        Args:
            bbox: 页面坐标包围盒。 The page-space bounding box.
        """
        return (
            int(round(bbox.x0 * scale)),
            int(round(bbox.y0 * scale)),
            int(round(bbox.x1 * scale)),
            int(round(bbox.y1 * scale)),
        )

    draw.rectangle(px(result.content_bbox), outline=(0, 150, 0), width=2)
    if result.title_block_bbox is not None:
        draw.rectangle(px(result.title_block_bbox), outline=(210, 0, 0), width=2)

    for order, region in enumerate(result.slices, start=1):
        rect = px(region.bbox)
        draw.rectangle(rect, outline=(0, 90, 255), width=3)
        label = f"p{result.page_number:02d}_s{order:03d}"
        y = max(0, rect[1] - font_size - 2)
        draw.text((rect[0] + 4, y), label, fill=(0, 90, 255), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")


def build_manifest(
    pdf_path: Path,
    results: list[PageResult],
    config: SliceConfig,
    out_dir: Path,
) -> dict:
    """汇总切片结果与运行配置。Collect slice results and run configuration into one manifest.

    Args:
        pdf_path: 输入 PDF 路径。 The input PDF path.
        results: 各页切片结果。 The per-page slicing results.
        config: 本次运行的切片配置。 The slicing configuration for this run.
        out_dir: 本次运行的输出目录。 The output directory for this run.
    """
    pages = []
    for result in results:
        slices = []
        for order, region in enumerate(result.slices, start=1):
            slice_id = f"p{result.page_number:02d}_s{order:03d}"
            png_path = out_dir / f"page_{result.page_number:02d}" / f"{slice_id}.png"
            slices.append(
                {
                    "slice_id": slice_id,
                    "kind": region.kind,
                    "bbox_pt": [round(v, 3) for v in region.bbox.as_tuple()],
                    "geom_bbox_pt": [
                        round(v, 3) for v in region.geom_bbox.as_tuple()
                    ],
                    "n_primitives": len(region.primitives),
                    "texts": [line.text for line in region.texts],
                    "png": str(png_path.relative_to(out_dir)).replace("\\", "/"),
                }
            )
        pages.append(
            {
                "page_number": result.page_number,
                "width_pt": round(result.width, 3),
                "height_pt": round(result.height, 3),
                "rotation_degrees": result.rotation_degrees,
                "content_bbox_pt": [
                    round(v, 3) for v in result.content_bbox.as_tuple()
                ],
                "title_block_bbox_pt": (
                    [round(v, 3) for v in result.title_block_bbox.as_tuple()]
                    if result.title_block_bbox is not None
                    else None
                ),
                "n_primitives": result.n_primitives,
                "slices": slices,
            }
        )

    return {
        "source_pdf": str(pdf_path),
        "parser": f"pdfplumber {version('pdfplumber')}",
        "renderer": f"pypdfium2 {version('pypdfium2')}",
        "coordinate_system": "rotated page, origin top_left, x right, y down",
        "coordinate_precision_pdf_units": 0.001,
        "config": config.as_dict(),
        "pages": pages,
    }


def write_manifest(manifest: dict, path: Path) -> None:
    """把清单写入 UTF-8 JSON 文件。Write the manifest to a UTF-8 JSON file.

    Args:
        manifest: 待写入的清单。 The manifest to write.
        path: 输出 JSON 路径。 The destination JSON path.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
