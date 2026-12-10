"""验证内图框、标题栏和页边家具的识别。Verify detection of the inner frame, title block, and margin furniture."""

import unittest

from drawing_association.slicing.boxes import BBox
from drawing_association.slicing.furniture import (
    Furniture,
    detect_content_bbox,
    detect_title_block,
    is_frame_primitive,
    select_page_content,
)
from drawing_association.slicing.primitives import PageContent, Primitive, TextLine


def _line(x0, y0, x1, y1, index=0):
    """构造一条直线图元。Build one line primitive.

    Args:
        x0: 起点 x 坐标。 Start x coordinate.
        y0: 起点 y 坐标。 Start y coordinate.
        x1: 终点 x 坐标。 End x coordinate.
        y1: 终点 y 坐标。 End y coordinate.
        index: 图元编号，默认 0。 Primitive index, defaulting to 0.
    """
    return Primitive(
        index=index,
        kind="line",
        bbox=BBox(x0, y0, x1, y1),
        points=[(x0, y0), (x1, y1)],
    )


class FurnitureTest(unittest.TestCase):
    def test_detect_content_bbox_from_long_frame_lines(self):
        """由跨页长直线推断内图框。Infer the inner frame from page-spanning long lines."""
        primitives = [
            _line(0, 0, 1000, 0),
            _line(0, 600, 1000, 600),
            _line(0, 30, 1000, 30),
            _line(0, 570, 1000, 570),
            _line(0, 20, 0, 580),
            _line(60, 20, 60, 580),
            _line(990, 20, 990, 580),
            _line(1000, 20, 1000, 580),
        ]
        page = PageContent(width=1000, height=600, primitives=primitives)
        self.assertEqual(detect_content_bbox(page), BBox(60, 30, 990, 570))

    def test_title_block_detection(self):
        """识别由薄矩形组成的空标题栏。Detect a blank title block made of narrow rectangles."""
        primitives = []
        for index, y in enumerate(range(500, 571, 10)):
            primitives.append(_line(600, y, 990, y, index))
        for index, x in enumerate(range(600, 991, 50), start=100):
            primitives.append(_line(x, 500, x, 570, index))
        for primitive in primitives:
            primitive.kind = "rect"
        page = PageContent(width=1000, height=600, primitives=primitives)
        title = detect_title_block(page, BBox(60, 30, 990, 570))
        self.assertIsNotNone(title)
        self.assertEqual(title.x0, 600)
        self.assertEqual(title.y0, 500)

    def test_frame_from_vector_strips(self):
        """将 CAD 填充条识别为图框，剔除围住内框的矩形。Recognize CAD strips and remove the outer frame rectangle."""
        sides = [
            BBox(80, 45, 910, 46),
            BBox(80, 555, 910, 556),
            BBox(80, 45, 81, 556),
            BBox(909, 45, 910, 556),
        ]
        strips = [
            Primitive(index, "curve", side, [])
            for index, side in enumerate(sides)
        ]
        outer_border = Primitive(4, "rect", BBox(40, 20, 950, 580), [])
        page = PageContent(width=1000, height=600, primitives=[*strips, outer_border])
        frame = detect_content_bbox(page)
        self.assertEqual(frame, BBox(80, 45, 909, 555))
        self.assertTrue(is_frame_primitive(outer_border, frame))

    def test_select_page_content_drops_margin_and_title_block(self):
        """排除页边和标题栏内的图元与文字。Drop primitives and text in margins and the title block."""
        primitives = [
            _line(0, 100, 20, 100),
            _line(300, 300, 400, 300),
            _line(700, 520, 800, 520),
        ]
        texts = [
            TextLine(BBox(0, 100, 20, 110), "margin"),
            TextLine(BBox(300, 300, 400, 310), "keep"),
            TextLine(BBox(700, 520, 800, 530), "title"),
        ]
        page = PageContent(width=1000, height=600, primitives=primitives, text_lines=texts)
        furniture = Furniture(
            content_bbox=BBox(60, 30, 990, 570),
            title_block_bbox=BBox(600, 500, 990, 570),
        )
        kept_primitives, kept_texts = select_page_content(page, furniture)
        self.assertEqual(len(kept_primitives), 1)
        self.assertEqual([text.text for text in kept_texts], ["keep"])

    def test_frame_primitive_on_border(self):
        """识别落在内图框边线上的长直线。Detect long lines on inner-frame borders."""
        content = BBox(60, 30, 990, 570)
        self.assertTrue(is_frame_primitive(_line(60, 30, 990, 30), content))
        self.assertTrue(is_frame_primitive(_line(60, 30, 60, 570), content))
        self.assertFalse(is_frame_primitive(_line(300, 300, 400, 300), content))


if __name__ == "__main__":
    unittest.main()
