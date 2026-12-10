"""识别并剔除图框、标题栏和页边区域。

Detect and remove the drawing frame, title block, and margin furniture.
"""

from __future__ import annotations

from dataclasses import dataclass

from .boxes import BBox
from .primitives import PageContent, Primitive, TextLine


@dataclass
class Furniture:
    """一页的绘图区域和标题栏范围。One page's drawing area and title-block extent."""

    content_bbox: BBox
    title_block_bbox: BBox | None


def _is_horizontal_line(prim: Primitive) -> bool:
    """判断图元是否为水平直线。Return whether the primitive is a horizontal line.

    Args:
        prim: 待判断的图元。 The primitive to inspect.
    """
    # CAD 也会把粗直线导出为薄矩形或闭合路径。
    # CAD exporters can draw a thick straight line as a narrow filled path.
    return prim.bbox.height <= 1.5


def _is_vertical_line(prim: Primitive) -> bool:
    """判断图元是否为竖直直线。Return whether the primitive is a vertical line.

    Args:
        prim: 待判断的图元。 The primitive to inspect.
    """
    return prim.bbox.width <= 1.5


def detect_content_bbox(page: PageContent) -> BBox:
    """由跨页长边或矩形推断内图框。Infer the inner frame from page-spanning lines or rectangles.

    Args:
        page: 一页的图元和尺寸。 The page's primitives and size.
    """
    width, height = page.width, page.height
    eps_x, eps_y = 0.002 * width, 0.002 * height
    frame_width, frame_height = 0.8 * width, 0.8 * height

    horizontal = [
        p
        for p in page.primitives
        if _is_horizontal_line(p) and p.bbox.width > frame_width
    ]
    vertical = [
        p
        for p in page.primitives
        if _is_vertical_line(p) and p.bbox.height > frame_height
    ]

    ys = sorted({round(p.bbox.y0, 1) for p in horizontal})
    xs = sorted({round(p.bbox.x0, 1) for p in vertical})

    top_candidates = [y for y in ys if y > eps_y]
    bottom_candidates = [y for y in ys if y < height - eps_y]
    left_candidates = [x for x in xs if x > eps_x]
    right_candidates = [x for x in xs if x < width - eps_x]

    frames = [
        p.bbox
        for p in page.primitives
        if p.kind == "rect" and p.bbox.width > frame_width and p.bbox.height > frame_height
    ]
    if top_candidates and bottom_candidates and left_candidates and right_candidates:
        top, bottom = min(top_candidates), max(bottom_candidates)
        left, right = min(left_candidates), max(right_candidates)
        if right - left >= 0.5 * width and bottom - top >= 0.5 * height:
            frames.append(BBox(left, top, right, bottom))

    # 内外框同时存在时取较小的一框，避免外侧页边栏进入切片。
    # Prefer the smaller frame so the outer margin stays outside the slices.
    fallback = BBox(0.01 * width, 0.01 * height, 0.99 * width, 0.99 * height)
    return min(frames, key=lambda frame: frame.area, default=fallback)


def _count_grid(page: PageContent, bbox: BBox, content: BBox) -> tuple[int, int]:
    """统计候选区域内的横线和竖线数量。Count horizontal and vertical lines in a candidate box.

    Args:
        page: 一页的图元和文本行。 The page's primitives and text lines.
        bbox: 待统计的候选标题栏范围。 The candidate title-block box.
        content: 内图框范围，用于设置长度阈值。 The inner frame used for length thresholds.
    """
    content_width, content_height = content.width, content.height
    horizontal = 0
    vertical = 0
    for prim in page.primitives:
        cx, cy = prim.bbox.center
        if not bbox.contains_point(cx, cy):
            continue
        if _is_horizontal_line(prim) and prim.bbox.width > 0.1 * content_width:
            horizontal += 1
        elif _is_vertical_line(prim) and prim.bbox.height > 0.04 * content_height:
            vertical += 1
    return horizontal, vertical


def detect_title_block(page: PageContent, content: BBox) -> BBox | None:
    """在右下区域寻找密集网格，识别标题栏或明细表。Find a dense bottom-right grid such as a title block or BOM table.

    Args:
        page: 一页的图元和文本行。 The page's primitives and text lines.
        content: 内图框范围。 The inner drawing frame.
    """
    content_width, content_height = content.width, content.height

    top_candidates: set[float] = set()
    for prim in page.primitives:
        if not _is_horizontal_line(prim):
            continue
        if prim.bbox.width < 0.25 * content_width:
            continue
        if prim.bbox.y0 < content.y0 + 0.7 * content_height:
            continue
        if prim.bbox.x1 < content.x0 + 0.6 * content_width:
            continue
        top_candidates.add(round(prim.bbox.y0, 1))

    left_candidates: set[float] = set()
    for prim in page.primitives:
        if not _is_vertical_line(prim):
            continue
        if prim.bbox.height < 0.08 * content_height:
            continue
        if prim.bbox.x0 < content.x0 + 0.5 * content_width:
            continue
        left_candidates.add(round(prim.bbox.x0, 1))

    # 空白明细表也需要剔除，因此只按网格评分。
    # Score the grid alone so blank title blocks can also be excluded.
    best: BBox | None = None
    best_score = 0.0
    for top in sorted(top_candidates):
        for left in sorted(left_candidates):
            candidate = BBox(left, top, content.x1, content.y1)
            if candidate.width < 0.2 * content_width:
                continue
            if candidate.height < 0.05 * content_height:
                continue
            if candidate.width > 0.6 * content_width:
                continue
            if candidate.height > 0.35 * content_height:
                continue
            horizontal, vertical = _count_grid(page, candidate, content)
            if horizontal < 5 or vertical < 3:
                continue
            score = horizontal + 2.0 * vertical
            if score > best_score:
                best_score = score
                best = candidate
    return best


def is_frame_primitive(prim: Primitive, content: BBox) -> bool:
    """判断图元是否为内外框矩形或图框边线。Identify frame rectangles or long frame edges.

    Args:
        prim: 待判断的图元。 The primitive to inspect.
        content: 内图框范围。 The inner drawing frame.
    """
    if prim.kind == "rect" and prim.bbox.contains_bbox(content):
        return True
    if prim.bbox.height <= 2.0 and (
        abs(prim.bbox.y0 - content.y0) <= 2.0
        or abs(prim.bbox.y0 - content.y1) <= 2.0
    ):
        return prim.bbox.width > 0.5 * content.width
    if prim.bbox.width <= 2.0 and (
        abs(prim.bbox.x0 - content.x0) <= 2.0
        or abs(prim.bbox.x0 - content.x1) <= 2.0
    ):
        return prim.bbox.height > 0.5 * content.height
    return False


def select_page_content(
    page: PageContent, furniture: Furniture
) -> tuple[list[Primitive], list[TextLine]]:
    """只保留绘图区域之内、标题栏之外的图元和文本行。Keep primitives and text lines inside the drawing area and outside the title block.

    Args:
        page: 一页的图元和文本行。 The page's primitives and text lines.
        furniture: 已识别的内图框和标题栏范围。 The detected inner frame and title-block extent.
    """
    content = furniture.content_bbox
    title_block = furniture.title_block_bbox

    # 标题栏边框可能落在检测网格外侧一点，因此稍微扩大排除范围。
    # Title-block borders may sit slightly outside the detected grid, so pad the exclusion zone.
    title_block_zone = title_block.padded(3.0) if title_block is not None else None

    def keep(bbox: BBox) -> bool:
        """判断包围盒中心是否位于有效绘图区域。Return whether the box centre lies in the valid drawing area.

        Args:
            bbox: 待判断的包围盒。 The bounding box to check.
        """
        cx, cy = bbox.center
        if not content.contains_point(cx, cy):
            return False
        if title_block_zone is not None and title_block_zone.contains_point(cx, cy):
            return False
        return True

    primitives = [
        p
        for p in page.primitives
        if keep(p.bbox) and not is_frame_primitive(p, content)
    ]
    # 跨越内图框的文本行通常是两侧页边分区标签，直接丢弃。
    # Text lines crossing the frame are usually margin labels from both sides, so drop them.
    text_lines = [
        t for t in page.text_lines if keep(t.bbox) and content.contains_bbox(t.bbox, eps=2.0)
    ]
    return primitives, text_lines
