"""切片流程的可调参数。

Tunable parameters for the slicing pipeline.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class SliceConfig:
    """一页切片的聚类、吸附和导出参数。Clustering, attachment, and export parameters for one page."""

    # 栅格化与文字吸附 / Rasterisation and text attachment
    cell_pt: float = 1.0  # 每个像素代表的 PDF 点数。 PDF points per mask pixel.
    dilation_pt: float = 10.0  # 连通域膨胀半径，单位为 PDF 点。 Component dilation radius in PDF points.
    merge_margin_pt: float = 12.0  # 内部组件并入视图的容差，单位为 PDF 点。 Inner-component merge tolerance in PDF points.
    merge_area_ratio: float = 0.35  # 内部组件与视图的面积比上限。 Maximum inner-to-view area ratio.
    text_attach_pt: float = 25.0  # 文字吸附到视图的最大距离，单位为 PDF 点。 Maximum text attachment distance in PDF points.

    # 组件过滤 / Component filtering
    min_primitives: int = 2  # 有效视图至少需要的图元数。 Minimum primitives for a valid view.
    min_ink_length_pt: float = 40.0  # 单图元视图的最小路径长度，单位为 PDF 点。 Minimum path length for a single-primitive view.

    # 导出 / Export
    padding_pt: float = 8.0  # 切片四周留白，单位为 PDF 点。 Slice padding in PDF points.
    dpi: int = 300  # 输出 PNG 分辨率。 Output PNG resolution.

    def as_dict(self) -> dict:
        """返回可写入 JSON 的配置副本。Return a JSON-serialisable copy of the configuration."""
        return asdict(self)
