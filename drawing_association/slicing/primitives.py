"""切片流程共享的图元、文本行和页面数据结构。

Primitive, text-line, and page data structures shared by the slicing pipeline.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .boxes import BBox, Point


@dataclass
class Primitive:
    """从 PDF 内容流提取的一条矢量路径。A vector path extracted from the PDF content stream."""

    # 图元在页面内的解析顺序编号，用于稳定追踪来源。
    # Parser-order index within the page, used to trace the source deterministically.
    index: int
    # 路径类别：line、rect 或 curve。 Path kind: line, rect, or curve.
    kind: str
    bbox: BBox
    points: list[Point]
    # 深色填充路径参与墨迹聚类，浅色背景填充不参与。
    # Darkly filled paths contribute to the ink mask; light background fills do not.
    filled: bool = False
    linewidth: float = 1.0

    @property
    def path_length(self) -> float:
        """估算路径总长度，单位为 PDF 点。Estimate the total path length in PDF points."""
        pts = self.points
        if len(pts) < 2:
            return 0.0
        length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        if self.kind == "rect" and len(pts) >= 3:
            length += math.dist(pts[-1], pts[0])
        return length


@dataclass
class TextLine:
    """一条带页面包围盒的文本行。One text line with its page-space bounding box."""

    bbox: BBox
    text: str


@dataclass
class PageContent:
    """一页的尺寸、图元和文本行。One page's size, primitives, and text lines."""

    width: float
    height: float
    primitives: list[Primitive] = field(default_factory=list)
    text_lines: list[TextLine] = field(default_factory=list)

    @property
    def page_bbox(self) -> BBox:
        """返回整页包围盒。Return the full-page bounding box."""
        return BBox(0.0, 0.0, self.width, self.height)
