"""单页切片流程：提取、剔除家具、聚类和文字归属。

Per-page slicing pipeline: extraction, furniture removal, clustering, and text assignment.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .boxes import BBox
from .config import SliceConfig
from .furniture import (
    Furniture,
    detect_content_bbox,
    detect_title_block,
    select_page_content,
)
from .pdf_content import extract_page
from .primitives import Primitive, TextLine
from .segmentation import segment_components
from .text_assignment import assign_text_lines


@dataclass
class SliceRegion:
    """一张切片及其来源图元和文字。One slice together with its source primitives and text lines."""

    # "view" 表示视图切片，"parameter_note" 表示独立参数说明。
    # "view" is a view slice; "parameter_note" is a standalone parameter note.
    kind: str
    geom_bbox: BBox
    bbox: BBox
    primitives: list[Primitive] = field(default_factory=list)
    texts: list[TextLine] = field(default_factory=list)


@dataclass
class PageResult:
    """一页的切片结果和识别出的家具范围。One page's slices and detected furniture extents."""

    page_number: int
    width: float
    height: float
    rotation_degrees: int
    visible_bbox: BBox
    content_bbox: BBox
    title_block_bbox: BBox | None
    slices: list[SliceRegion] = field(default_factory=list)
    n_primitives: int = 0


# 只包含视图标签的小组件：A-A、B-B、罗马数字、比例或单个大写字母。
# Small components containing only view labels: A-A, B-B, Roman numerals, ratios, or one capital letter.
_LABEL_PATTERN = re.compile(
    r"^(?:[A-Z]\s*-\s*[A-Z]|[Ⅰ-ⅿ]+|[IVX]+|[A-Z]|\d+\s*:\s*\d+)$"
)


def _mostly_inside(bbox: BBox, container: BBox, ratio: float = 0.5) -> bool:
    """判断包围盒是否有指定比例落在容器内。Return whether the box lies inside the container above the given ratio.

    Args:
        bbox: 待检查的包围盒。 The box to check.
        container: 容器包围盒。 The containing box.
        ratio: 交集面积占 bbox 面积的最低比例，默认 0.5。
            Minimum intersection-to-bbox area ratio, default 0.5.
    """
    if bbox.area <= 0.0:
        return container.contains_point(*bbox.center)
    intersection = bbox.clipped(container)
    return intersection is not None and intersection.area >= ratio * bbox.area


def _flush_with_content_corner(bbox: BBox, content: BBox, eps: float = 2.0) -> bool:
    """判断包围盒是否同时贴住内图框的两条相邻边。Return whether the box hugs two adjacent inner-frame edges.

    Args:
        bbox: 待判断的包围盒。 The box to inspect.
        content: 内图框范围。 The inner drawing frame.
        eps: 贴边容差，单位为 PDF 点，默认 2。 Edge tolerance in PDF points, default 2.
    """
    near_left = abs(bbox.x0 - content.x0) <= eps
    near_right = abs(bbox.x1 - content.x1) <= eps
    near_top = abs(bbox.y0 - content.y0) <= eps
    near_bottom = abs(bbox.y1 - content.y1) <= eps
    return (
        (near_left and near_top)
        or (near_right and near_top)
        or (near_left and near_bottom)
        or (near_right and near_bottom)
    )


def _has_cjk(text: str) -> bool:
    """判断文本是否包含中日韩统一表意文字。Return whether the text contains a CJK unified ideograph.

    Args:
        text: 待检查的文本。 The text to inspect.
    """
    return any("一" <= char <= "鿿" for char in text)


def _starts_with_dimension(text: str) -> bool:
    """判断文字开头是否为带可选符号的尺寸值。Return whether the text starts with a dimension value.

    Args:
        text: 待判断的文本。 The text to inspect.
    """
    return text.lstrip("RrØøΦφ⌀(±+- ")[:1].isdigit()


def _is_technical_note(
    bbox: BBox, texts: list[TextLine], page_area: float
) -> bool:
    """判断小组件是否为纯中文技术要求说明。Return whether a small component is a CJK-only technical note.

    Args:
        bbox: 组件包围盒。 The component box.
        texts: 归属到组件的文本行。 Text lines attached to the component.
        page_area: 页面面积，单位为平方 PDF 点。 The page area in square PDF points.
    """
    if bbox.area > 0.01 * page_area:
        return False
    # 说明块可以带英文标准号，尺寸也可以带“深”等中文后缀。
    # Note blocks may include standard numbers and dimensions may have CJK suffixes.
    if any(line.text.strip() in ("技术要求", "工艺路线") for line in texts):
        return True
    return bool(texts) and all(
        _has_cjk(line.text) and not _starts_with_dimension(line.text) for line in texts
    )


def _is_label_text(text: str) -> bool:
    """判断文本是否属于视图标签。Return whether the text is a view label.

    Args:
        text: 待判断的文本。 The text to inspect.
    """
    return bool(_LABEL_PATTERN.match(text.strip()))


def _merge_label_components(
    components: list,
    component_texts: dict[int, list[TextLine]],
    page_area: float,
    max_distance_pt: float = 150.0,
) -> list:
    """把只含视图标签的小组件并入最近的视图。Merge label-only components into their nearest view.

    Args:
        components: 过滤后的组件。 The filtered components.
        component_texts: 组件标签到文本行的映射。 Mapping from component label to attached text lines.
        page_area: 页面面积，单位为平方 PDF 点。 The page area in square PDF points.
        max_distance_pt: 标签并入视图的最大距离，单位为 PDF 点，默认 150。
            Maximum label-to-view merge distance in PDF points, default 150.
    """
    labels = []
    views = []
    for component in components:
        texts = component_texts.get(component.label, [])
        is_label = (
            bool(texts)
            and component.bbox.area <= 0.01 * page_area
            and all(_is_label_text(line.text) for line in texts)
        )
        (labels if is_label else views).append(component)

    if not views:
        return components

    for label in labels:
        best = None
        best_distance = float("inf")
        for view in views:
            distance = label.bbox.distance_to(view.bbox)
            if distance < best_distance or (
                distance == best_distance
                and best is not None
                and view.bbox.area > best.bbox.area
            ):
                best = view
                best_distance = distance
        if best is None or best_distance > max_distance_pt:
            continue
        best.primitives.extend(label.primitives)
        component_texts.setdefault(best.label, []).extend(
            component_texts.get(label.label, [])
        )
        components.remove(label)

    return components


def _avoid_title_block(bbox: BBox, title_block: BBox | None) -> BBox:
    """把切片范围裁掉与标题栏重叠的部分。Trim the slice extent so it does not overlap the title block.

    Args:
        bbox: 切片候选范围。 The candidate slice extent.
        title_block: 标题栏范围，可能为 None。 The title-block extent, possibly None.
    """
    if title_block is None or not bbox.intersects(title_block):
        return bbox
    cx, cy = bbox.center
    adjusted = bbox
    if cx < title_block.x0 and bbox.x1 > title_block.x0:
        adjusted = BBox(bbox.x0, bbox.y0, title_block.x0, bbox.y1)
    elif cy < title_block.y0 and bbox.y1 > title_block.y0:
        adjusted = BBox(bbox.x0, bbox.y0, bbox.x1, title_block.y0)
    if adjusted.width > 0 and adjusted.height > 0:
        return adjusted
    return bbox


def _final_bbox(
    geom_bbox: BBox,
    texts: list[TextLine],
    config: SliceConfig,
    content_bbox: BBox,
    title_block: BBox | None,
    prose_boxes: list[BBox],
) -> BBox | None:
    """合并几何与文字范围，加留白并裁到绘图区域。Union geometry and text extents, pad, and clip to the drawing area.

    Args:
        geom_bbox: 组件几何包围盒。 The component geometry box.
        texts: 归属到组件的文字。 Text lines attached to the component.
        config: 切片配置。 The slicing configuration.
        content_bbox: 内图框范围。 The inner drawing frame.
        title_block: 标题栏范围，可能为 None。 The title-block extent, possibly None.
        prose_boxes: 已排除的说明文字范围。 Bounds of the excluded prose text.
    """
    extent = geom_bbox
    for line in texts:
        extent = extent.union(line.bbox)
    bbox = extent.padded(config.padding_pt).clipped(content_bbox)
    if bbox is None:
        return None
    # 下方说明与留白相交时缩小留白，完整保留已有视图和标注。
    # Trim bottom padding that overlaps nearby prose while retaining the view and its annotations.
    for prose in prose_boxes:
        if prose.y0 >= extent.y1 and bbox.intersects(prose):
            bbox = BBox(bbox.x0, bbox.y0, bbox.x1, prose.y0)
    return _avoid_title_block(bbox, title_block)


def slice_page(
    page, config: SliceConfig, page_number: int, visible_bbox: BBox | None = None
) -> PageResult:
    """检测一页中的所有视图切片。Detect all view slices on one page.

    Args:
        page: pdfplumber 页面对象。 The pdfplumber page.
        config: 切片配置。 The slicing configuration.
        page_number: 1 起始的页码。 The 1-based page number.
        visible_bbox: 旋转页面坐标中的可见框，默认整页。 The visible box in rotated page coordinates, defaulting to the full page.
    """
    page_content = extract_page(page)
    visible_bbox = visible_bbox if visible_bbox is not None else page_content.page_bbox
    content_bbox = detect_content_bbox(page_content)
    content_bbox = content_bbox.clipped(visible_bbox) or visible_bbox
    title_block = detect_title_block(page_content, content_bbox)
    furniture = Furniture(content_bbox=content_bbox, title_block_bbox=title_block)

    primitives, text_lines = select_page_content(page_content, furniture)
    components = segment_components(
        primitives,
        page_content.width,
        page_content.height,
        cell_pt=config.cell_pt,
        dilation_pt=config.dilation_pt,
        merge_margin_pt=config.merge_margin_pt,
        merge_area_ratio=config.merge_area_ratio,
    )

    # 过小的连通域多是符号或杂点，不构成视图。
    # Tiny components are mostly symbols or noise rather than views.
    kept = []
    for component in components:
        ink_length = sum(p.path_length for p in component.primitives)
        if (
            len(component.primitives) >= config.min_primitives
            or ink_length >= config.min_ink_length_pt
        ):
            kept.append(component)

    assignment = assign_text_lines(text_lines, kept, config.text_attach_pt)

    note_boxes = [note.bbox for note in assignment.parameter_notes]
    prose_lines = [
        line
        for line in text_lines
        if sum("一" <= char <= "鿿" for char in line.text) >= 4
        and (not _starts_with_dimension(line.text) or any(mark in line.text for mark in "、，。："))
    ]
    prose_boxes = [line.bbox.padded(1.0) for line in prose_lines]
    page_area = page_content.width * page_content.height
    final_components = []
    for component in kept:
        bbox = component.bbox
        # 图号框等家具贴住内图框角；参数说明字形与说明框重叠；纯中文说明不是视图。
        # Drawing-number boxes hug frame corners, note glyphs overlap note boxes, and CJK notes are not views.
        if _flush_with_content_corner(bbox, content_bbox):
            continue
        if any(_mostly_inside(bbox, note_box) for note_box in note_boxes):
            continue
        # 仅当整个连通域都是说明行的字形时才排除，避免截掉附近的视图图元。
        # Drop outlined prose only if every primitive fits within a prose line.
        if prose_boxes and all(
            any(box.contains_bbox(primitive.bbox) for box in prose_boxes)
            for primitive in component.primitives
        ):
            continue
        attached = assignment.component_texts.get(component.label, [])
        if _is_technical_note(bbox, attached, page_area):
            continue
        final_components.append(component)

    final_components = _merge_label_components(
        final_components, assignment.component_texts, page_area
    )

    regions: list[SliceRegion] = []
    for component in final_components:
        attached = [
            line for line in assignment.component_texts.get(component.label, [])
            if line not in prose_lines
        ]
        geom_bbox = component.bbox
        final = _final_bbox(
            geom_bbox, attached, config, content_bbox, title_block, prose_boxes
        )
        if final is None:
            continue
        regions.append(
            SliceRegion(
                kind="view",
                geom_bbox=geom_bbox,
                bbox=final,
                primitives=list(component.primitives),
                texts=list(attached),
            )
        )

    view_boxes = [r.geom_bbox for r in regions]
    for note in assignment.parameter_notes:
        if any(box.contains_bbox(note.bbox) for box in view_boxes):
            continue
        final = _final_bbox(note.bbox, [], config, content_bbox, title_block, prose_boxes)
        if final is None:
            continue
        regions.append(
            SliceRegion(
                kind="parameter_note",
                geom_bbox=note.bbox,
                bbox=final,
                texts=[note],
            )
        )

    # 按自上而下、再自左而右的阅读顺序排序，保证切片编号稳定。
    # Sort top-to-bottom and then left-to-right for stable slice numbering.
    band = max(1.0, 0.08 * page_content.height)
    regions.sort(
        key=lambda r: (round(r.geom_bbox.y0 / band), r.geom_bbox.x0)
    )

    return PageResult(
        page_number=page_number,
        width=page_content.width,
        height=page_content.height,
        rotation_degrees=int(page.rotation),
        visible_bbox=visible_bbox,
        content_bbox=content_bbox,
        title_block_bbox=title_block,
        slices=regions,
        n_primitives=len(primitives),
    )
