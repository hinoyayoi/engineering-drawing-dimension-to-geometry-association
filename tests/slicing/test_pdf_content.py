"""验证文本行按大间距拆分。Verify text-line splitting at large gaps."""

import unittest
from io import BytesIO

import pdfplumber
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

from drawing_association.slicing.boxes import BBox
from drawing_association.slicing.pdf_content import _split_text_line, extract_page


def _char(text, x0, x1, height=15.0):
    """构造 pdfplumber 风格的字符字典。Build a pdfplumber-style character mapping.

    Args:
        text: 字符内容。 The character text.
        x0: 字符左边界。 The character's left edge.
        x1: 字符右边界。 The character's right edge.
        height: 字符高度，默认 15 pt。 The character height, defaulting to 15 pt.
    """
    return {
        "text": text,
        "x0": x0,
        "x1": x1,
        "top": 100.0,
        "bottom": 100.0 + height,
        "height": height,
    }


class TextLineSplitTest(unittest.TestCase):
    def test_split_on_large_gap(self):
        """确认远距离同基线标签被拆成两行。Check that distant same-baseline labels split into two lines."""
        line = {
            "text": "A A",
            "x0": 0,
            "x1": 600,
            "top": 100,
            "bottom": 115,
            "chars": [_char("A", 0, 10), _char("A", 590, 600)],
        }
        segments = _split_text_line(line, (0, 0))
        self.assertEqual([segment.text for segment in segments], ["A", "A"])
        self.assertEqual(segments[0].bbox.x0, 0)
        self.assertEqual(segments[1].bbox.x0, 590)

    def test_contiguous_label_stays_whole(self):
        """确认连续标签保持为一整行。Check that a contiguous label stays as one line."""
        line = {
            "text": "A-A",
            "x0": 0,
            "x1": 30,
            "top": 100,
            "bottom": 115,
            "chars": [_char("A", 0, 10), _char("-", 10, 20), _char("A", 20, 30)],
        }
        segments = _split_text_line(line, (0, 0))
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0].text, "A-A")

    def test_keeps_only_useful_ink_and_normalizes_offset_rotated_page(self):
        """检查浅色填充过滤和旋转偏移坐标。Check filtering and coordinates on an offset rotated page."""
        source = BytesIO()
        canvas = Canvas(source, pagesize=(420, 340))
        canvas.setFillColorRGB(1, 1, 1)
        canvas.rect(25, 45, 300, 220, stroke=0, fill=1)
        canvas.setFillColorCMYK(0, 0, 0, 0)
        canvas.rect(30, 50, 280, 210, stroke=0, fill=1)
        canvas.setFillColorRGB(0, 0, 0)
        canvas.rect(60, 80, 20, 30, stroke=0, fill=1)
        canvas.line(100, 130, 160, 130)
        canvas.drawString(100, 165, "A")
        canvas.save()

        writer = PdfWriter()
        page = writer.add_page(PdfReader(source).pages[0])
        page.mediabox.lower_left = (20, 40)
        page.mediabox.upper_right = (420, 340)
        page.rotate(90)
        pdf_bytes = BytesIO()
        writer.write(pdf_bytes)
        pdf_bytes.seek(0)
        with pdfplumber.open(pdf_bytes) as pdf:
            page_content = extract_page(pdf.pages[0])

        stroke, ink = page_content.primitives
        self.assertEqual(stroke.points, [(90, 80), (90, 140)])
        self.assertEqual(ink.bbox, BBox(40, 40, 70, 60))
        self.assertTrue(ink.filled)
        self.assertEqual(page_content.text_lines[0].text, "A")
        self.assertAlmostEqual(page_content.text_lines[0].bbox.y0, 80)


if __name__ == "__main__":
    unittest.main()
