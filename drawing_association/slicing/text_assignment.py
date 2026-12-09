"""把文本行归属到视图或参数说明切片。

Assign text lines to views or parameter-note slices.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .primitives import TextLine
from .segmentation import Component

# 匹配形如 "a=56mm, b=28mm" 的赋值；出现至少两次才视为参数说明。
# Match assignments like "a=56mm, b=28mm"; two or more occurrences mark a parameter note.
_PARAMETER_ASSIGNMENT = re.compile(r"[A-Za-z]\s*=\s*[-+]?\d")


def is_parameter_note(text: str) -> bool:
    """判断文本是否为参数说明。Return whether the text is a parameter note.

    Args:
        text: 待判断的文本行。 The text line to inspect.
    """
    return len(_PARAMETER_ASSIGNMENT.findall(text)) >= 2


@dataclass
class TextAssignment:
    """一页文本行的归属结果。Text-line assignment result for one page."""

    component_texts: dict[int, list[TextLine]] = field(default_factory=dict)
    parameter_notes: list[TextLine] = field(default_factory=list)
    dropped: list[TextLine] = field(default_factory=list)


def assign_text_lines(
    text_lines: list[TextLine],
    components: list[Component],
    attach_pt: float,
) -> TextAssignment:
    """把文字吸附到最近视图，参数说明单独保留。Attach text to the nearest view and keep parameter notes separate.

    Args:
        text_lines: 绘图区域内的文本行。 Text lines inside the drawing area.
        components: 视图候选组件。 The candidate view components.
        attach_pt: 文字与视图包围盒的最大吸附距离，单位为 PDF 点。
            Maximum attachment distance between text and a view box, in PDF points.
    """
    result = TextAssignment(
        component_texts={component.label: [] for component in components}
    )

    for line in text_lines:
        if is_parameter_note(line.text):
            result.parameter_notes.append(line)
            continue

        best: Component | None = None
        best_distance = float("inf")
        for component in components:
            distance = line.bbox.distance_to(component.bbox)
            if distance < best_distance:
                best_distance = distance
                best = component

        if best is not None and best_distance <= attach_pt:
            result.component_texts[best.label].append(line)
        else:
            result.dropped.append(line)

    return result
