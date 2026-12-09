"""验证文本行按大间距拆分。Verify text-line splitting at large gaps."""

import unittest

from drawing_association.slicing.pdf_content import _split_text_line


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
        segments = _split_text_line(line)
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
        segments = _split_text_line(line)
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0].text, "A-A")


if __name__ == "__main__":
    unittest.main()
