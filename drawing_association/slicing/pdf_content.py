"""用 pdfplumber 提取页面图元和文本行。

Extract page primitives and text lines with pdfplumber.
"""

from __future__ import annotations

from statistics import median

from .boxes import BBox
from .primitives import PageContent, Primitive, TextLine


def _is_dark(color) -> bool:
    """判断填充色是否足够深，可视为墨迹。Return whether a fill colour is dark enough to count as ink.

    Args:
        color: pdfplumber 提供的描边或填充颜色，可能为 None、数值或通道序列。
            A pdfplumber stroke/fill colour: None, a number, or a channel sequence.
    """
    if color is None:
        return True
    if isinstance(color, (int, float)):
        value = float(color)
        return value < 0.5 if value <= 1.0 else value < 128.0
    if isinstance(color, (tuple, list)) and color:
        values: list[float] = []
        for channel in color:
            try:
                value = float(channel)
            except (TypeError, ValueError):
                return True
            values.append(value / 255.0 if value > 1.0 else value)
        return (sum(values) / len(values)) < 0.5
    return True


def _object_points(obj: dict) -> list[tuple[float, float]]:
    """读取 pdfplumber 对象的点序列，缺失时回退到包围盒对角点。Read an object's points, falling back to its box corners.

    Args:
        obj: pdfplumber 的 line、rect 或 curve 对象。 A pdfplumber line, rect, or curve object.
    """
    raw = obj.get("pts") or []
    points = [(float(x), float(y)) for x, y in raw]
    if points:
        return points
    return [
        (float(obj["x0"]), float(obj["top"])),
        (float(obj["x1"]), float(obj["bottom"])),
    ]


def _split_text_line(line: dict) -> list[TextLine]:
    """按大间距拆分 pdfplumber 合并的文本行。Split a pdfplumber line where large horizontal gaps occur.

    pdfplumber 会把同一基线上相距很远、彼此无关的标签合并成一行，例如截面箭头和远处视图标签，或图纸两侧的分区字母。
    Splitting keeps annotation attachment local to one view.

    Args:
        line: pdfplumber 的文本行对象，需包含 chars。 A pdfplumber text line containing its chars.
    """
    chars = sorted(line.get("chars") or [], key=lambda c: float(c["x0"]))
    if not chars:
        text = (line.get("text") or "").strip()
        if not text:
            return []
        return [
            TextLine(
                bbox=BBox(
                    float(line["x0"]),
                    float(line["top"]),
                    float(line["x1"]),
                    float(line["bottom"]),
                ),
                text=text,
            )
        ]

    heights = [
        float(c.get("height") or (float(c["bottom"]) - float(c["top"])))
        for c in chars
    ]
    # 以字符高度为基准判断词间空格和跨块大间隙。
    # Use the character height to distinguish word spacing from separate blocks.
    char_height = median(heights) if heights else 12.0
    gap_threshold = max(1.5 * char_height, 8.0)

    groups: list[list[dict]] = []
    current = [chars[0]]
    for char in chars[1:]:
        gap = float(char["x0"]) - max(float(prev["x1"]) for prev in current)
        if gap > gap_threshold:
            groups.append(current)
            current = [char]
        else:
            current.append(char)
    groups.append(current)

    result: list[TextLine] = []
    for group in groups:
        x0 = min(float(c["x0"]) for c in group)
        y0 = min(float(c["top"]) for c in group)
        x1 = max(float(c["x1"]) for c in group)
        y1 = max(float(c["bottom"]) for c in group)
        parts: list[str] = []
        previous: dict | None = None
        for char in group:
            if previous is not None:
                gap = float(char["x0"]) - float(previous["x1"])
                if gap > 0.3 * char_height and parts and not parts[-1].endswith(" "):
                    parts.append(" ")
            parts.append(str(char.get("text") or ""))
            previous = char
        text = "".join(parts).strip()
        if text:
            result.append(TextLine(bbox=BBox(x0, y0, x1, y1), text=text))
    return result


def extract_page(page) -> PageContent:
    """把一页 pdfplumber 页面转换为图元和文本行。Convert one pdfplumber page into primitives and text lines.

    Args:
        page: pdfplumber 页面对象，提供 lines、rects、curves 和文本行。
            A pdfplumber page exposing lines, rects, curves, and text lines.
    """
    primitives: list[Primitive] = []
    index = 0
    # 按固定类型和解析顺序遍历，使相同输入的图元编号可复现。
    # Traverse in fixed type and parser order so reruns produce stable indices.
    for kind, objects in (
        ("line", page.lines),
        ("rect", page.rects),
        ("curve", page.curves),
    ):
        for obj in objects:
            points = _object_points(obj)
            x0 = float(obj["x0"])
            y0 = float(obj["top"])
            x1 = float(obj["x1"])
            y1 = float(obj["bottom"])
            bbox = BBox(x0, y0, x1, y1)
            if bbox.width == 0.0 and bbox.height == 0.0:
                bbox = BBox.from_points(points)
            primitives.append(
                Primitive(
                    index=index,
                    kind=kind,
                    bbox=bbox,
                    points=points,
                    filled=bool(obj.get("fill")) and _is_dark(obj.get("non_stroking_color")),
                    linewidth=float(obj.get("linewidth") or 1.0),
                )
            )
            index += 1

    text_lines: list[TextLine] = []
    for line in page.extract_text_lines(strip=True, return_chars=True):
        text_lines.extend(_split_text_line(line))

    return PageContent(
        width=float(page.width),
        height=float(page.height),
        primitives=primitives,
        text_lines=text_lines,
    )
