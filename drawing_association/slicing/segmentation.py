"""把图元聚类成视图候选区域。

Cluster primitives into view-region candidates.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from .boxes import BBox, union_bboxes
from .primitives import Primitive


@dataclass
class Component:
    """一簇连通的图元，对应一个视图候选。A connected group of primitives representing a view candidate."""

    label: int
    primitives: list[Primitive]

    @property
    def bbox(self) -> BBox:
        """返回簇内所有图元的并集包围盒。Return the union box of all primitives in the component."""
        bbox = union_bboxes(p.bbox for p in self.primitives)
        assert bbox is not None
        return bbox


def build_ink_mask(
    primitives: list[Primitive], width: float, height: float, cell_pt: float
) -> np.ndarray:
    """把图元栅格化为布尔墨迹占位图。Rasterise primitives into a boolean ink mask.

    Args:
        primitives: 参与聚类的图元。 The primitives to cluster.
        width: 页面宽度，单位为 PDF 点。 The page width in PDF points.
        height: 页面高度，单位为 PDF 点。 The page height in PDF points.
        cell_pt: 每个像素代表的 PDF 点数。 PDF points represented by one pixel.
    """
    cols = int(math.ceil(width / cell_pt)) + 2
    rows = int(math.ceil(height / cell_pt)) + 2
    image = Image.new("L", (cols, rows), 0)
    draw = ImageDraw.Draw(image)

    for prim in primitives:
        points = [(x / cell_pt, y / cell_pt) for x, y in prim.points]
        if len(points) >= 2:
            width_px = 1
            if prim.linewidth >= 2.0:
                width_px = min(3, int(round(prim.linewidth)))
            draw.line(points, fill=255, width=width_px)
        if prim.filled and len(points) >= 3:
            draw.polygon(points, fill=255)
        if prim.kind == "rect" and len(points) >= 3:
            draw.line([points[-1], points[0]], fill=255, width=1)

    return np.asarray(image) > 0


def _find_label(parents: list[int], label: int) -> int:
    """找到连通域的最早标签。Find the earliest label of a component.

    Args:
        parents: 暂定标签的父节点表。 The parent table for provisional labels.
        label: 待查找的暂定标签。 The provisional label to resolve.
    """
    while parents[label] != label:
        parents[label] = parents[parents[label]]
        label = parents[label]
    return label


def _label_components(mask: np.ndarray) -> np.ndarray:
    """按扫描顺序为相邻或对角相接的墨迹编号。Label 8-connected ink in scan order.

    Args:
        mask: 布尔墨迹占位图。 The boolean ink mask.
    """
    labels = np.zeros(mask.shape, dtype=np.int32)
    parents = [0]
    previous: list[tuple[int, int, int]] = []
    for row_index, row in enumerate(mask):
        edges = np.flatnonzero(np.diff(row, prepend=False, append=False))
        current = []
        lower = 0
        for left, right in zip(edges[::2], edges[1::2]):
            label = len(parents)
            parents.append(label)
            # 半开区间的边界相接也算连通，保留对角相邻的墨迹。
            # Include touching half-open boundaries so diagonal neighbors connect.
            while lower < len(previous) and previous[lower][1] < left:
                lower += 1
            upper = lower
            while upper < len(previous) and previous[upper][0] <= right:
                neighbor = _find_label(parents, previous[upper][2])
                parents[max(label, neighbor)] = min(label, neighbor)
                label = min(label, neighbor)
                upper += 1
            current.append((left, right, label))
            labels[row_index, left:right] = label
        previous = current

    ids = np.zeros(len(parents), dtype=np.int32)
    next_id = 1
    for label in range(1, len(parents)):
        root = _find_label(parents, label)
        if root == label:
            ids[label] = next_id
            next_id += 1
        else:
            ids[label] = ids[root]
    return ids[labels]


def dilate_and_label(
    mask: np.ndarray, dilation_pt: float, cell_pt: float
) -> np.ndarray:
    """膨胀墨迹并对连通域编号。Dilate the ink mask and label connected components.

    Args:
        mask: 布尔墨迹占位图。 The boolean ink mask.
        dilation_pt: 膨胀半径，单位为 PDF 点。 The dilation radius in PDF points.
        cell_pt: 每个像素代表的 PDF 点数。 PDF points represented by one pixel.
    """
    radius_px = max(1, int(round(dilation_pt / cell_pt)))
    rows, cols = mask.shape
    padded = np.pad(mask, radius_px)
    dilated = np.zeros(mask.shape, dtype=bool)
    # 圆盘中每个偏移对应一次平移，补零避免从页边绕回。
    # OR the shifts in the disk. Zero padding prevents wrapping around page edges.
    for dy in range(-radius_px, radius_px + 1):
        reach = math.isqrt(radius_px * radius_px - dy * dy)
        top = radius_px + dy
        for dx in range(-reach, reach + 1):
            left = radius_px + dx
            dilated |= padded[top : top + rows, left : left + cols]
    return _label_components(dilated)


def _sample_points(prim: Primitive, step_pt: float = 2.0) -> list[tuple[float, float]]:
    """沿路径按固定步长采样，用于读取连通域标签。Sample along the path at a fixed step to read component labels.

    Args:
        prim: 待采样的图元。 The primitive to sample.
        step_pt: 采样间距，单位为 PDF 点，默认 2。 Sampling step in PDF points, default 2.
    """
    points = prim.points
    if not points:
        return []
    sampled = list(points)
    segments = list(zip(points, points[1:]))
    if prim.kind == "rect" and len(points) >= 3:
        segments.append((points[-1], points[0]))
    for (x0, y0), (x1, y1) in segments:
        distance = math.hypot(x1 - x0, y1 - y0)
        count = max(1, int(distance / step_pt))
        for index in range(1, count):
            t = index / count
            sampled.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    return sampled


def assign_components(
    primitives: list[Primitive], labels: np.ndarray, cell_pt: float
) -> list[Component]:
    """按采样点多数投票把图元分配到连通域。Assign each primitive to the component with the majority of its sampled pixels.

    Args:
        primitives: 已栅格化的图元。 The rasterised primitives.
        labels: 膨胀后的连通域标签图。 The labelled mask after dilation.
        cell_pt: 每个像素代表的 PDF 点数。 PDF points represented by one pixel.
    """
    rows, cols = labels.shape
    groups: dict[int, list[Primitive]] = {}

    for prim in primitives:
        votes: dict[int, int] = {}
        for x, y in _sample_points(prim):
            col = int(x / cell_pt)
            row = int(y / cell_pt)
            if not (0 <= row < rows and 0 <= col < cols):
                continue
            label = int(labels[row, col])
            if label:
                votes[label] = votes.get(label, 0) + 1
        if not votes:
            continue
        label = max(votes, key=votes.get)
        groups.setdefault(label, []).append(prim)

    return [Component(label=label, primitives=prims) for label, prims in groups.items()]


def merge_contained(
    components: list[Component],
    margin_pt: float = 12.0,
    area_ratio: float = 0.35,
) -> list[Component]:
    """把落在较大视图内部的小组件并入该视图。Merge small components contained inside a larger view into it.

    Args:
        components: 初步聚类结果。 The initial components.
        margin_pt: 允许小包围盒超出大包围盒的容差，单位为 PDF 点，默认 12。
            Tolerance for a small box to extend beyond the large box, in PDF points, default 12.
        area_ratio: 小盒子面积占大盒子面积的上限，默认 0.35。
            Maximum area ratio of the small box to the large box, default 0.35.
    """
    merged = list(components)
    changed = True
    while changed:
        changed = False
        ordered = sorted(merged, key=lambda c: c.bbox.area)
        for small in ordered:
            small_bbox = small.bbox
            for big in merged:
                if small is big:
                    continue
                big_bbox = big.bbox
                if small_bbox.area >= big_bbox.area * area_ratio:
                    continue
                if not big_bbox.padded(margin_pt).contains_bbox(small_bbox):
                    continue
                big.primitives.extend(small.primitives)
                merged.remove(small)
                changed = True
                break
            if changed:
                break
    return merged


def segment_components(
    primitives: list[Primitive],
    width: float,
    height: float,
    cell_pt: float,
    dilation_pt: float,
    merge_margin_pt: float,
    merge_area_ratio: float,
) -> list[Component]:
    """完成栅格化、膨胀、连通域标记和内部组件合并。Rasterise, dilate, label, and merge contained components.

    Args:
        primitives: 参与聚类的图元。 The primitives to cluster.
        width: 页面宽度，单位为 PDF 点。 The page width in PDF points.
        height: 页面高度，单位为 PDF 点。 The page height in PDF points.
        cell_pt: 每个像素代表的 PDF 点数。 PDF points represented by one pixel.
        dilation_pt: 膨胀半径，单位为 PDF 点。 The dilation radius in PDF points.
        merge_margin_pt: 内部组件并入视图的包含容差，单位为 PDF 点。
            Containment tolerance for merging inner components, in PDF points.
        merge_area_ratio: 内部组件与视图的面积比例上限。 Maximum inner-to-view area ratio.
    """
    if not primitives:
        return []
    mask = build_ink_mask(primitives, width, height, cell_pt)
    labels = dilate_and_label(mask, dilation_pt, cell_pt)
    components = assign_components(primitives, labels, cell_pt)
    return merge_contained(components, merge_margin_pt, merge_area_ratio)
