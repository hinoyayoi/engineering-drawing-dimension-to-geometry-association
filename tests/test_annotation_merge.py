"""验证 PDF 原文和多方向 OCR 候选的合并。

Test fusion of native PDF text and OCR candidates from multiple orientations.
"""

import unittest

from drawing_association.annotations.merge import merge_annotations


class AnnotationMergeTest(unittest.TestCase):
    def test_preserves_pdf_symbols_and_adds_uncovered_ocr_once(self):
        """同一区域保留原生符号，去重未被原生文字覆盖的 OCR 候选。

        Preserve native symbols in overlapping areas and deduplicate uncovered OCR candidates.
        """
        native = [{"text": "Ø10±0.1", "bbox": [40, 20, 68, 26]}]
        candidates = [
            {"text": "10±0.1", "bbox": [40, 20, 68, 26], "confidence": 0.99},
            {"text": "R0.3", "bbox": [80, 30, 95, 37], "confidence": 0.91},
            {"text": "R0.8", "bbox": [81, 30, 95, 37], "confidence": 0.58},
        ]

        matched, extra = merge_annotations(native, candidates, page_index=0)

        self.assertEqual((matched["id"], matched["text"], matched["source"]), ("P1-A001", "Ø10±0.1", "pdf_text"))
        self.assertEqual(matched["ocr_alternatives"][0]["text"], "10±0.1")
        self.assertEqual((extra["text"], extra["source"], extra["needs_review"]), ("R0.3", "ocr", True))
