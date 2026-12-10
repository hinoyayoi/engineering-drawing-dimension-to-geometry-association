"""按文本和位置评估人工标注对照。Evaluate manual annotation references by text and position."""

import json
import math
from collections import defaultdict
from pathlib import Path


# 参考点与识别框中心允许的最大距离，单位为 PDF 点。
# Maximum distance from a reference point to a detected box center, in PDF points.
REFERENCE_RADIUS_PT = 12

# 仅统一全角 ASCII 和工程图中等价的直径字形，保留其余字符。
# Fold fullwidth ASCII and equivalent engineering diameter glyphs only.
TEXT_TRANSLATION = {
    **{code: code - 0xFEE0 for code in range(0xFF01, 0xFF5F)},
    **str.maketrans(dict.fromkeys("ø⌀Φφ∅", "Ø")),
}


def normalize_annotation_text(text: str) -> str:
    """统一可等价的字符并去掉排版空白。Fold equivalent glyphs and remove display whitespace.

    Args:
        text: 原始标注文字。 Original annotation text.
    """
    return "".join(text.translate(TEXT_TRANSLATION).split())


def evaluate_annotations(pages: list[list[dict]], reference_path: Path) -> dict:
    """逐页进行文字和坐标的一对一核对。Match exact normalized text and position one-to-one per page.

    Args:
        pages: 按页排列的识别结果，框位于左上原点的显示坐标系，单位为 PDF 点。
            Recognized candidates per page with top-left display boxes in PDF points.
        reference_path: 人工对照 JSON 文件，含文字、参考点和可选的零基页码。
            Manual reference JSON with text, points, and optional zero-based page indices.
    """
    references = json.loads(reference_path.read_text(encoding="utf-8"))
    candidates = defaultdict(list)
    for page_index, annotations in enumerate(pages):
        for index, annotation in enumerate(annotations):
            x0, y0, x1, y1 = annotation["bbox"]
            center = ((x0 + x1) / 2, (y0 + y1) / 2)
            candidates[page_index, normalize_annotation_text(annotation["text"])].append((index, center))

    choices = []
    for reference in references:
        page_index = reference.get("page_index", 0)
        label = normalize_annotation_text(reference["text"])
        nearby = []
        for index, center in candidates[page_index, label]:
            distance = math.dist(reference["point"], center)
            if distance <= REFERENCE_RADIUS_PT:
                nearby.append((distance, (page_index, index)))
        choices.append(sorted(nearby))

    owners = {}

    def assign(reference_index: int, seen: set[tuple[int, int]]) -> bool:
        """为参考项选择可用候选，必要时改派已有配对。Find a candidate, rerouting occupied matches when needed.

        Args:
            reference_index: 当前参考项在列表中的位置。 Index of the current reference entry.
            seen: 当前匹配尝试已访问的页码与候选索引。 Candidate page and index pairs already visited in this attempt.
        """
        for distance, key in choices[reference_index]:
            if key in seen:
                continue
            seen.add(key)
            if key not in owners or assign(owners[key][0], seen):
                owners[key] = (reference_index, distance)
                return True
        return False

    # 优先处理候选少的参考点，通过改派避免相同尺寸因位置相近而漏计。
    # Start with the most constrained points and reroute matches so nearby duplicate labels are not undercounted.
    for index in sorted(range(len(references)), key=lambda index: len(choices[index])):
        assign(index, set())

    entries = [
        dict(reference, page_index=reference.get("page_index", 0), matched_id=None, matched_source=None, distance_pt=None)
        for reference in references
    ]
    for (page_index, candidate_index), (reference_index, distance) in owners.items():
        annotation = pages[page_index][candidate_index]
        entries[reference_index].update(
            matched_id=annotation["id"], matched_source=annotation["source"], distance_pt=round(distance, 2)
        )
    return {
        "expected_count": len(entries),
        "matched_count": len(owners),
        "missing": [entry for entry in entries if entry["matched_id"] is None],
        "entries": entries,
    }
