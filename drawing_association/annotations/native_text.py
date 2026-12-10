"""从原生 PDF 文字还原标注内容及页面坐标。

Recover annotation text and page coordinates from native PDF glyphs.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from math import atan2, degrees, hypot
from pathlib import Path

import pdfplumber
from pdfminer.pdfinterp import PDFPageInterpreter
from pdfplumber.page import PDFPageAggregatorWithMarkedContent


class _TextRunAggregator(PDFPageAggregatorWithMarkedContent):
    # 每个页面从零开始计数，记录文字显示指令的边界。
    # Start at zero on each page and retain text-show operator boundaries.
    run_id = 0

    def render_string(self, textstate, seq, ncs, graphicstate):
        """用同一个编号标记一次 PDF 文字显示命令产生的字形。

        Give glyphs from one PDF text-show operator a shared identifier.

        Args:
            textstate: 当前文字位置、字体及间距。 Current text position, font, and spacing.
            seq: PDF 编码的文字及间距调整。 PDF-encoded text and spacing adjustments.
            ncs: PDFMiner 的非描边颜色空间。 PDFMiner's nonstroking color space.
            graphicstate: 当前图形状态。 Current graphics state.
        """
        self.run_id += 1
        self.cur_mcid = self.run_id
        super().render_string(textstate, seq, ncs, graphicstate)


@dataclass
class _Span:
    text: str
    bbox: tuple[float, float, float, float]
    angle: float
    start: float
    end: float
    baseline: float
    height: float

    def append(self, other, text: str) -> None:
        """扩展包围框，保留合并后标注的阅读顺序。

        Expand the bounds and retain the grouped annotation's reading order.

        Args:
            other: 合并到当前标注的文字段。 The text span to absorb.
            text: 用于拼接的文本，包含需要保留的间隔。 Text to append, with any required separator.
        """
        x0, top, x1, bottom = self.bbox
        ox0, otop, ox1, obottom = other.bbox
        self.text += text
        self.bbox = (min(x0, ox0), min(top, otop), max(x1, ox1), max(bottom, obottom))
        self.end = max(self.end, other.end)


def _make_span(chars: list[dict], page) -> _Span:
    """从同一条文字指令计算方向、包围框和投影区间。

    Compute bounds, orientation, and projected extent for one PDF text-show operator.

    Args:
        chars: 按绘制顺序排列的指令字形，含至少一个可见字形。 The operator's glyphs in display order, with visible text.
        page: 包含这些字形的 pdfplumber 页面。 The pdfplumber page containing the glyphs.
    """
    origin_x, origin_y = page.mediabox[:2]
    a, b, _, _, x, y = chars[0]["matrix"]
    scale = hypot(a, b)
    cosine, sine = (a / scale, -b / scale) if scale else (1.0, 0.0)
    angle = round(degrees(atan2(sine, cosine)), 1)
    visible = [char for char in chars if char["text"].strip()]
    # 沿文字方向投影后，旋转标注与水平标注可以使用相同的间距规则。
    # Project onto the writing direction so rotated labels use the same spacing rules.
    start = x * cosine + (page.height - y) * sine
    end = max(
        char["matrix"][4] * cosine
        + (page.height - char["matrix"][5]) * sine
        + char["adv"] * hypot(*char["matrix"][:2])
        for char in visible
    )
    height = max(
        abs(sine) * (char["x1"] - char["x0"]) + abs(cosine) * (char["bottom"] - char["top"])
        for char in visible
    )
    bbox = (
        min(char["x0"] for char in visible) - origin_x,
        min(char["top"] for char in visible) - origin_y,
        max(char["x1"] for char in visible) - origin_x,
        max(char["bottom"] for char in visible) - origin_y,
    )
    text = "".join(char["text"] for char in chars).strip()
    baseline = -x * sine + (page.height - y) * cosine
    return _Span(text, bbox, angle, start, end, baseline, height)


def _merge_adjacent(spans: list[_Span]) -> list[_Span]:
    """合并同一基线上紧邻的 CAD 文字段。

    Join neighboring CAD text fragments that share a baseline.

    Args:
        spans: 按 PDF 文字命令提取的页面文字段。 Page text spans extracted per PDF text-show operator.
    """
    groups: list[_Span] = []
    for span in sorted(spans, key=lambda item: (item.angle, item.start)):
        # shortcut: 以字高估计正常片段间距，待多种 CAD 导出样本验证后调整。
        # Use glyph height for spacing until a broader set of CAD exports is available.
        matches = [
            group
            for group in groups
            if group.angle == span.angle
            and abs(group.baseline - span.baseline) <= 0.16 * min(group.height, span.height)
            and -0.2 * min(group.height, span.height)
            <= span.start - group.end
            <= 0.25 * min(group.height, span.height)
        ]
        if matches:
            group = min(matches, key=lambda item: abs(item.end - span.start))
            group.append(span, span.text)
        else:
            groups.append(span)
    return groups


def _merge_tolerances(spans: list[_Span]) -> None:
    """将上下排布的公差合并到对应的尺寸文字段。

    Attach stacked upper and lower tolerances to their nominal dimension.

    Args:
        spans: 已合并同行文字段的列表，将原地更新。 Same-baseline spans, updated in place.
    """
    for nominal in spans[:]:
        if not re.search(r"\d\(?$", nominal.text) or nominal not in spans:
            continue
        height = nominal.height
        near = [
            span
            for span in spans
            if span is not nominal
            and span.angle == nominal.angle
            and abs(span.start - nominal.end) <= 0.45 * height
            and span.height < 0.95 * height
        ]
        # 上下公差各位于名义尺寸基线的一侧，还需共享文字沿线的位置。
        # Upper and lower deviations straddle the nominal baseline and share an along-line position.
        pair = next(
            (
                (upper, lower)
                for upper in near
                if 0 < nominal.baseline - upper.baseline <= 0.8 * height
                and re.fullmatch(r"[+-]\d+(?:[.,]\d+)?", upper.text)
                for lower in near
                if 0 < lower.baseline - nominal.baseline <= 0.8 * height
                and abs(lower.start - upper.start) <= 0.45 * height
                and re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", lower.text)
            ),
            None,
        )
        if pair is None:
            continue
        upper, lower = pair
        parenthesized = nominal.text.endswith("(")
        nominal.append(upper, ("" if parenthesized else " ") + upper.text)
        nominal.append(lower, "/" + lower.text)
        spans.remove(upper)
        spans.remove(lower)
        if parenthesized:
            closing = next(
                (
                    span
                    for span in spans
                    if span.text == ")"
                    and span.angle == nominal.angle
                    and abs(span.baseline - nominal.baseline) <= 0.16 * height
                    and abs(span.start - nominal.end) <= 0.25 * height
                ),
                None,
            )
            if closing is not None:
                nominal.append(closing, closing.text)
                spans.remove(closing)


def _merge_radius_notes(spans: list[_Span]) -> None:
    """将紧邻半径尺寸的重复位置数量并入该标注。

    Attach a repeated-location count to the neighboring radius annotation.

    Args:
        spans: 用于查找半径和位置数量的文字段，将原地更新。 Spans for radius and location-count matching, updated in place.
    """
    for radius in spans[:]:
        if not re.fullmatch(r"R\d+(?:[.,]\d+)?", radius.text, re.IGNORECASE):
            continue
        count = next(
            (
                span
                for span in spans
                if re.fullmatch(r"\d+处", span.text)
                and span.angle == radius.angle
                and abs(span.start - radius.start) <= 0.5 * radius.height
                and 0 < span.baseline - radius.baseline <= 1.5 * radius.height
            ),
            None,
        )
        if count is not None:
            radius.append(count, " " + count.text)
            spans.remove(count)


def extract_native_text(source: Path) -> list[list[dict]]:
    """逐页输出原生文字标注、边界框和角度。

    Return native annotation text, bounding boxes, and angles for each page.

    Args:
        source: 原始矢量 PDF 路径。 Path to the original vector PDF.
    """
    pages = []
    with pdfplumber.open(source) as document:
        for page in document.pages:
            device = _TextRunAggregator(document.rsrcmgr, pageno=page.page_number)
            PDFPageInterpreter(document.rsrcmgr, device).process_page(page.page_obj)
            runs: dict[int, list[dict]] = defaultdict(list)
            for item in page.iter_layout_objects(list(device.get_result())):
                if item["object_type"] == "char":
                    runs[item["mcid"]].append(item)
            spans = _merge_adjacent(
                [_make_span(chars, page) for chars in runs.values() if any(char["text"].strip() for char in chars)]
            )
            _merge_tolerances(spans)
            _merge_radius_notes(spans)
            pages.append(
                [
                    {"text": span.text, "bbox": [round(value, 3) for value in span.bbox], "angle": span.angle}
                    for span in sorted(spans, key=lambda item: (item.bbox[1], item.bbox[0]))
                ]
            )
    return pages
