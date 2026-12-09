"""轴对齐包围盒与几何辅助函数。

Axis-aligned bounding boxes and geometry helpers.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

# 页面坐标点类型，单位为 PDF 点。
# A page-space point type, measured in PDF points.
Point = tuple[float, float]


@dataclass(frozen=True)
class BBox:
    """页面坐标系中的矩形，原点在左上角，y 轴向下。A page-space rectangle with top-left origin and y growing downward."""

    x0: float
    y0: float
    x1: float
    y1: float

    @classmethod
    def from_points(cls, points: Iterable[Point]) -> "BBox":
        """由点集构造最小包围盒。Build the minimal box enclosing the given points.

        Args:
            points: 至少一个页面坐标点。 At least one page-space point.
        """
        pts = list(points)
        if not pts:
            raise ValueError("BBox.from_points() requires at least one point")
        return cls(
            min(p[0] for p in pts),
            min(p[1] for p in pts),
            max(p[0] for p in pts),
            max(p[1] for p in pts),
        )

    @property
    def width(self) -> float:
        """返回宽度。Return the width."""
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        """返回高度。Return the height."""
        return self.y1 - self.y0

    @property
    def area(self) -> float:
        """返回面积，退化线段的面积为 0。Return the area; degenerate line boxes have area 0."""
        return max(0.0, self.width) * max(0.0, self.height)

    @property
    def center(self) -> Point:
        """返回中心点。Return the centre point."""
        return ((self.x0 + self.x1) / 2.0, (self.y0 + self.y1) / 2.0)

    def union(self, other: "BBox") -> "BBox":
        """返回同时包含两个包围盒的最小包围盒。Return the minimal box containing both boxes.

        Args:
            other: 另一个包围盒。 The other bounding box.
        """
        return BBox(
            min(self.x0, other.x0),
            min(self.y0, other.y0),
            max(self.x1, other.x1),
            max(self.y1, other.y1),
        )

    def padded(self, pad: float) -> "BBox":
        """向四周扩展指定距离。Grow the box by the given distance on every side.

        Args:
            pad: 扩展量，单位为 PDF 点。 The expansion in PDF points.
        """
        return BBox(self.x0 - pad, self.y0 - pad, self.x1 + pad, self.y1 + pad)

    def clipped(self, bounds: "BBox") -> "BBox | None":
        """裁剪到给定边界，空结果返回 None。Clip to the given bounds, returning None when empty.

        Args:
            bounds: 允许保留的页面范围。 The page region allowed to remain.
        """
        x0 = max(self.x0, bounds.x0)
        y0 = max(self.y0, bounds.y0)
        x1 = min(self.x1, bounds.x1)
        y1 = min(self.y1, bounds.y1)
        if x0 >= x1 or y0 >= y1:
            return None
        return BBox(x0, y0, x1, y1)

    def intersects(self, other: "BBox") -> bool:
        """判断两个包围盒是否相交。Return whether the two boxes intersect.

        Args:
            other: 另一个包围盒。 The other bounding box.
        """
        return not (
            self.x1 <= other.x0
            or other.x1 <= self.x0
            or self.y1 <= other.y0
            or other.y1 <= self.y0
        )

    def intersection(self, other: "BBox") -> "BBox | None":
        """返回两个包围盒的交集，无交集返回 None。Return the intersection, or None when disjoint.

        Args:
            other: 另一个包围盒。 The other bounding box.
        """
        x0 = max(self.x0, other.x0)
        y0 = max(self.y0, other.y0)
        x1 = min(self.x1, other.x1)
        y1 = min(self.y1, other.y1)
        if x0 >= x1 or y0 >= y1:
            return None
        return BBox(x0, y0, x1, y1)

    def contains_point(self, x: float, y: float, eps: float = 0.0) -> bool:
        """判断点是否落在盒内。Return whether the point lies inside the box.

        Args:
            x: 点的页面 x 坐标。 The point's page x coordinate.
            y: 点的页面 y 坐标。 The point's page y coordinate.
            eps: 边界容差，单位为 PDF 点，默认 0。 Boundary tolerance in PDF points, default 0.
        """
        return (
            self.x0 - eps <= x <= self.x1 + eps
            and self.y0 - eps <= y <= self.y1 + eps
        )

    def contains_bbox(self, other: "BBox", eps: float = 0.0) -> bool:
        """判断另一个包围盒是否完全落在盒内。Return whether the other box is fully contained.

        Args:
            other: 待检查的包围盒。 The box to check.
            eps: 边界容差，单位为 PDF 点，默认 0。 Boundary tolerance in PDF points, default 0.
        """
        return (
            other.x0 >= self.x0 - eps
            and other.y0 >= self.y0 - eps
            and other.x1 <= self.x1 + eps
            and other.y1 <= self.y1 + eps
        )

    def distance_to(self, other: "BBox") -> float:
        """返回两个矩形之间的最短距离，重叠时为 0。Return the shortest gap between the two rectangles, or 0 when overlapping.

        Args:
            other: 另一个包围盒。 The other bounding box.
        """
        dx = max(other.x0 - self.x1, self.x0 - other.x1, 0.0)
        dy = max(other.y0 - self.y1, self.y0 - other.y1, 0.0)
        return math.hypot(dx, dy)

    def as_tuple(self) -> tuple[float, float, float, float]:
        """按 x0、y0、x1、y1 顺序返回坐标。Return coordinates as x0, y0, x1, y1."""
        return (self.x0, self.y0, self.x1, self.y1)


def union_bboxes(boxes: Iterable[BBox]) -> BBox | None:
    """合并一组包围盒，空输入返回 None。Merge a sequence of boxes, returning None for an empty input.

    Args:
        boxes: 待合并的包围盒序列。 The bounding boxes to merge.
    """
    iterator = iter(boxes)
    try:
        result = next(iterator)
    except StopIteration:
        return None
    for box in iterator:
        result = result.union(box)
    return result
