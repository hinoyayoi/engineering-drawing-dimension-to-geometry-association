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
        # CMYK 的全零值是白色底图。 All-zero CMYK is a white background.
        if len(values) == 4:
            cyan, magenta, yellow, black = values
            return (1.0 - (cyan + magenta + yellow) / 3.0) * (1.0 - black) < 0.5
        return (sum(values) / len(values)) < 0.5
    return True


def _split_text_line(line: dict, origin: tuple[float, float]) -> list[TextLine]:
    """按大间距拆分 pdfplumber 合并的文本行。Split a pdfplumber line where large horizontal gaps occur.

    pdfplumber 会把同一基线上相距很远、彼此无关的标签合并成一行，例如截面箭头和远处视图标签，或图纸两侧的分区字母。
    Splitting keeps annotation attachment local to one view.

    Args:
        line: pdfplumber 带非空字符列表的文本行。 A pdfplumber text line with a nonempty char list.
        origin: 旋转后 MediaBox 的左上坐标，单位为 PDF 点。 The rotated MediaBox top-left in PDF points.
    """
    chars = sorted(line["chars"], key=lambda c: c["x0"])
    # 以字符高度为基准判断词间空格和跨块大间隙。
    # Use the character height to distinguish word spacing from separate blocks.
    char_height = median(c["height"] for c in chars)
    gap_threshold = max(1.5 * char_height, 8.0)

    groups: list[list[dict]] = []
    current = [chars[0]]
    right = chars[0]["x1"]
    for char in chars[1:]:
        if char["x0"] - right > gap_threshold:
            groups.append(current)
            current = []
            right = char["x1"]
        else:
            right = max(right, char["x1"])
        current.append(char)
    groups.append(current)

    origin_x, origin_y = origin
    result: list[TextLine] = []
    for group in groups:
        x0 = min(c["x0"] for c in group) - origin_x
        y0 = min(c["top"] for c in group) - origin_y
        x1 = max(c["x1"] for c in group) - origin_x
        y1 = max(c["bottom"] for c in group) - origin_y
        parts: list[str] = []
        previous: dict | None = None
        for char in group:
            if previous is not None:
                gap = char["x0"] - previous["x1"]
                if gap > 0.3 * char_height and not parts[-1].endswith(" "):
                    parts.append(" ")
            parts.append(char["text"])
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
    # 和编号流程共用旋转后 MediaBox 左上相对坐标。
    # Use rotated MediaBox-relative coordinates, as line numbering does.
    origin_x, origin_y = page.mediabox[:2]
    primitives: list[Primitive] = []
    index = -1
    # 按固定类型和解析顺序遍历，使相同输入的图元编号可复现。
    # Traverse in fixed type and parser order so reruns produce stable indices.
    for kind, objects in (
        ("line", page.lines),
        ("rect", page.rects),
        ("curve", page.curves),
    ):
        for obj in objects:
            index += 1
            filled = bool(obj["fill"]) and _is_dark(obj["non_stroking_color"])
            # 无描边的浅色填充不可进入聚类，否则白底边缘会连接视图。
            # Unstroked light fills would connect views through their background edges.
            if not obj["stroke"] and not filled:
                continue
            primitives.append(
                Primitive(
                    index=index,
                    kind=kind,
                    bbox=BBox(
                        obj["x0"] - origin_x, obj["top"] - origin_y,
                        obj["x1"] - origin_x, obj["bottom"] - origin_y,
                    ),
                    points=[(x - origin_x, y - origin_y) for x, y in obj["pts"]],
                    filled=filled,
                    linewidth=obj["linewidth"] or 1.0,
                )
            )

    text_lines: list[TextLine] = []
    for line in page.extract_text_lines(strip=True, return_chars=True):
        text_lines.extend(_split_text_line(line, (origin_x, origin_y)))

    return PageContent(
        width=float(page.width),
        height=float(page.height),
        primitives=primitives,
        text_lines=text_lines,
    )
