"""在本地 CPU 上运行工程图文字识别。

Run engineering drawing text recognition on the local CPU.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PIL import Image

if TYPE_CHECKING:
    from rapidocr import RapidOCR


def create_ocr_engine() -> RapidOCR:
    """以随包提供的模型初始化 OCR 引擎。

    Initialize the OCR engine with the bundled models.
    """
    from rapidocr import RapidOCR

    # 保留整页小字号文本和低分候选，由后续融合判断其是否有效。
    # Keep small text and lower-confidence candidates for downstream fusion.
    return RapidOCR(params={
        "Global.max_side_len": 3500,
        "Global.text_score": 0.35,
        "Det.limit_side_len": 2560,
        "Det.box_thresh": 0.35,
        "EngineConfig.onnxruntime.intra_op_num_threads": 2,
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
    })


def recognize_page(engine: RapidOCR, page_image: Image.Image) -> list[dict]:
    """返回原图像素坐标中的 OCR 候选。

    Return OCR candidates in the original image's pixel coordinates.

    Args:
        engine: 已初始化的 OCR 引擎。 Initialized OCR engine.
        page_image: 左上角为坐标原点的整页图像。 Full page with a top-left origin.
    """
    candidates = []
    # 两个方向分别检测，保留重叠读法以便用 PDF 文字消歧。
    # Detect in both orientations and preserve competing readings for PDF-text fusion.
    for rotation, image in ((0, page_image), (90, page_image.transpose(Image.Transpose.ROTATE_90))):
        result = engine(image)
        if result.boxes is None:
            continue
        for corners, text, confidence in zip(result.boxes, result.txts, result.scores, strict=True):
            xs, ys = zip(*corners)
            if rotation:
                # 逆转逆时针 90° 旋转，将框的边界映射到原图。
                # Invert the 90-degree counterclockwise rotation at box edges.
                xs, ys = tuple(page_image.width - y for y in ys), xs
            candidates.append({
                "text": text,
                "bbox": [float(min(xs)), float(min(ys)), float(max(xs)), float(max(ys))],
                "confidence": float(confidence),
                "rotation_degrees": rotation,
            })
    return candidates
