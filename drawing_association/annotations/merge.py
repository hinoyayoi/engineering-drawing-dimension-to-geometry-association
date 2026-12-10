"""在同一页坐标系中合并原生文字与 OCR 结果。

Fuse native text and OCR candidates in the same page coordinate system.
"""


def box_overlap(first: list[float], second: list[float]) -> float:
    """计算两个文本框相交的面积占较小文本框的比例。

    Return the intersection area as a fraction of the smaller text box.

    Args:
        first: 第一个页面文本框，顺序为左、上、右、下。 First page box as left, top, right, bottom.
        second: 第二个页面文本框，顺序相同。 Second page box in the same order.
    """
    width = min(first[2], second[2]) - max(first[0], second[0])
    height = min(first[3], second[3]) - max(first[1], second[1])
    if width <= 0 or height <= 0:
        return 0.0
    area = min((box[2] - box[0]) * (box[3] - box[1]) for box in (first, second))
    return width * height / area


def merge_annotations(native: list[dict], ocr: list[dict], page_index: int) -> list[dict]:
    """保留可提取的原生文字，以及额外的 OCR 候选。

    Keep extractable native text and additional OCR candidates.

    Args:
        native: 原生 PDF 文字记录，含文字和文本框。 Native PDF records with text and bounding boxes.
        ocr: 同一页、同一坐标系的 OCR 候选。 OCR candidates for the same page in the same coordinates.
        page_index: 从零开始的 PDF 页索引，用于编号。 Zero-based PDF page index used for IDs.
    """
    native_records = [dict(item, source="pdf_text", confidence=None) for item in native]
    extra_records = []
    for candidate in sorted(ocr, key=lambda item: item["confidence"], reverse=True):
        box = candidate["bbox"]
        # 同位置采用原生文字，避开 OCR 对直径符号和公差的误读，仍保留 OCR 读数供复核。
        # Preserve native symbols and tolerances in overlapping boxes, with OCR readings for review.
        match = max(native_records, key=lambda item: box_overlap(box, item["bbox"]), default=None)
        if match is not None and box_overlap(box, match["bbox"]) >= 0.5:
            alternatives = match.setdefault("ocr_alternatives", [])
            if all(item["text"] != candidate["text"] for item in alternatives):
                alternatives.append(candidate)
        elif not any(box_overlap(box, item["bbox"]) >= 0.65 for item in extra_records):
            extra_records.append(dict(candidate, source="ocr", needs_review=True))

    records = sorted(native_records + extra_records, key=lambda item: (item["bbox"][1], item["bbox"][0]))
    for index, record in enumerate(records, 1):
        record["id"] = f"P{page_index + 1}-A{index:03d}"
    return records
