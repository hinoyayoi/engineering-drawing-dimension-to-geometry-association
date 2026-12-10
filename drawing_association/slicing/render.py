"""渲染切片 PNG、QA 叠图和 JSON 清单。

Render slice PNGs, QA overlays, and the JSON manifest.
"""

from __future__ import annotations

from contextlib import closing
from importlib.metadata import version
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont

from .boxes import BBox
from .config import SliceConfig
from .pipeline import PageResult


def slice_artifact_names(page_number: int, order: int) -> tuple[str, str]:
    """生成切片 ID 和可写入清单的相对 PNG 路径。

    Return the slice ID and its manifest-relative PNG path.

    Args:
        page_number: 从 1 起算的 PDF 页码。 1-based PDF page number.
        order: 从 1 起算的页内切片序号。 1-based slice order within the page.
    """
    slice_id = f"p{page_number:02d}_s{order:03d}"
    return slice_id, f"page_{page_number:02d}/{slice_id}.png"


def render_slice(
    page: pdfium.PdfPage,
    visible_bbox: BBox,
    bbox: BBox,
    dpi: int,
    out_path: Path,
) -> None:
    """按 PDF 页面坐标裁剪并渲染一张 PNG 切片。Render one PNG slice from a PDF page box.

    Args:
        page: 已打开的 PDFium 页面。 The opened PDFium page.
        visible_bbox: 旋转后的可见页框，单位为 PDF 点。 Rotated visible page box in PDF points.
        bbox: 切片范围，左上原点坐标。 The slice box in top-left-origin coordinates.
        dpi: 输出分辨率。 The output resolution in dots per inch.
        out_path: PNG 输出路径。 The destination PNG path.
    """
    scale = dpi / 72.0
    # PDFium 的四边裁切量相对于可见 CropBox。切片坐标以旋转后的 MediaBox 为基准。
    # PDFium measures crop margins from the visible CropBox. Slice coordinates use the rotated MediaBox.
    crop = (
        bbox.x0 - visible_bbox.x0,
        visible_bbox.y1 - bbox.y1,
        visible_bbox.x1 - bbox.x1,
        bbox.y0 - visible_bbox.y0,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(page.render(scale=scale, crop=crop)) as bitmap:
        image = bitmap.to_pil()
        image.save(out_path, format="PNG")


def render_overlay(
    page: pdfium.PdfPage,
    result: PageResult,
    scale: float,
    out_path: Path,
) -> None:
    """把内图框、标题栏和切片框画回原页。Draw the inner frame, title block, and slice boxes back onto the page.

    Args:
        page: 已打开的 PDFium 页面。 The opened PDFium page.
        result: 该页的切片结果。 The page's slicing result.
        scale: 页面点到位图的缩放比例。 Scale from page points to bitmap pixels.
        out_path: 叠图 PNG 输出路径。 The destination overlay PNG path.
    """
    with closing(page.render(scale=scale)) as bitmap:
        image = bitmap.to_pil().convert("RGB")
    draw = ImageDraw.Draw(image)
    font_size = max(14, int(11 * scale))
    font = ImageFont.load_default(size=font_size)
    visible = result.visible_bbox

    def px(bbox: BBox) -> tuple[int, int, int, int]:
        """把页面坐标包围盒换算成像素矩形。Convert a page-space box to a pixel rectangle.

        Args:
            bbox: 页面坐标包围盒。 The page-space bounding box.
        """
        return (
            int(round((bbox.x0 - visible.x0) * scale)),
            int(round((bbox.y0 - visible.y0) * scale)),
            int(round((bbox.x1 - visible.x0) * scale)),
            int(round((bbox.y1 - visible.y0) * scale)),
        )

    draw.rectangle(px(result.content_bbox), outline=(0, 150, 0), width=2)
    if result.title_block_bbox is not None:
        draw.rectangle(px(result.title_block_bbox), outline=(210, 0, 0), width=2)

    for order, region in enumerate(result.slices, start=1):
        rect = px(region.bbox)
        draw.rectangle(rect, outline=(0, 90, 255), width=3)
        label, _ = slice_artifact_names(result.page_number, order)
        y = max(0, rect[1] - font_size - 2)
        draw.text((rect[0] + 4, y), label, fill=(0, 90, 255), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")


def build_manifest(
    pdf_path: Path,
    results: list[PageResult],
    config: SliceConfig,
) -> dict:
    """汇总切片结果与运行配置。Collect slice results and run configuration into one manifest.

    Args:
        pdf_path: 输入 PDF 路径。 The input PDF path.
        results: 各页切片结果。 The per-page slicing results.
        config: 本次运行的切片配置。 The slicing configuration for this run.
    """
    pages = []
    for result in results:
        slices = []
        for order, region in enumerate(result.slices, start=1):
            slice_id, png = slice_artifact_names(result.page_number, order)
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
                    "png": png,
                }
            )
        pages.append(
            {
                "page_number": result.page_number,
                "width_pt": round(result.width, 3),
                "height_pt": round(result.height, 3),
                "rotation_degrees": result.rotation_degrees,
                "visible_bbox_pt": [round(v, 3) for v in result.visible_bbox.as_tuple()],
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
        "coordinate_system": "rotated MediaBox, origin top_left, x right, y down",
        "coordinate_precision_pdf_units": 0.001,
        "config": config.as_dict(),
        "pages": pages,
    }
