"""验证切片过滤、标签合并和家具判定辅助函数。

Verify slicing filters, label merging, and furniture classification helpers.
"""

import unittest

from drawing_association.slicing.boxes import BBox
from drawing_association.slicing.config import SliceConfig
from drawing_association.slicing.pipeline import (
    _final_bbox,
    _flush_with_content_corner,
    _is_label_text,
    _is_technical_note,
    _merge_label_components,
    _mostly_inside,
)
from drawing_association.slicing.primitives import Primitive, TextLine
from drawing_association.slicing.segmentation import Component


def _component(label, bbox, index=0):
    """构造只含一条直线的组件。Build a component containing one line primitive.

    Args:
        label: 连通域标签。 The component label.
        bbox: 组件包围盒。 The component bounding box.
        index: 图元编号，默认 0。 Primitive index, defaulting to 0.
    """
    primitive = Primitive(
        index=index,
        kind="line",
        bbox=bbox,
        points=[(bbox.x0, bbox.y0), (bbox.x1, bbox.y1)],
    )
    return Component(label=label, primitives=[primitive])


class SlicingPipelineTest(unittest.TestCase):
    def test_padding_stops_at_prose_below_the_view(self):
        """缩小碰到说明的下方留白，保留视图和尺寸。

        Trim padding that hits prose below the view while retaining the dimension.
        """
        geom = BBox(20, 20, 110, 100)
        dimension = TextLine(BBox(32, 98, 75, 103), "55")
        prose = BBox(25, 105, 62, 115)
        final = _final_bbox(geom, [dimension], SliceConfig(), BBox(0, 0, 200, 200), None, [prose])
        self.assertEqual(final, BBox(12, 12, 118, 105))

    def test_label_text_patterns(self):
        """识别常见视图标签。Recognise common view labels."""
        self.assertTrue(_is_label_text("A-A"))
        self.assertTrue(_is_label_text("B-B"))
        self.assertTrue(_is_label_text("2:1"))
        self.assertTrue(_is_label_text("I"))
        self.assertTrue(_is_label_text("Ⅱ"))
        self.assertFalse(_is_label_text("52"))
        self.assertFalse(_is_label_text("2xØ5"))

    def test_label_component_merges_into_nearest_view(self):
        """把纯标签组件并入最近视图。Merge a label-only component into its nearest view."""
        view = _component(1, BBox(100, 0, 300, 200), index=0)
        label = _component(2, BBox(120, -30, 160, -5), index=1)
        texts = {1: [], 2: [TextLine(BBox(120, -30, 160, -5), "A-A")]}
        merged = _merge_label_components([view, label], texts, page_area=100000.0)
        self.assertEqual(merged, [view])
        self.assertEqual(len(view.primitives), 2)
        self.assertEqual(texts[1][0].text, "A-A")

    def test_technical_note_filter(self):
        """分组纯中文说明文字。Filter small CJK-only note components."""
        bbox = BBox(0, 0, 50, 20)
        texts = [TextLine(bbox, "技术要求"), TextLine(bbox, "未注明圆角为R1。")]
        self.assertTrue(_is_technical_note(bbox, texts, page_area=1000000.0))
        self.assertTrue(_is_technical_note(bbox, texts + [TextLine(bbox, "ISO 2768")], 1000000.0))
        self.assertFalse(_is_technical_note(bbox, [TextLine(bbox, "2×Ø8深6")], 1000000.0))
        self.assertFalse(_is_technical_note(BBox(0, 0, 400, 300), texts, 1000000.0))

    def test_corner_furniture(self):
        """识别贴住内图框角的家具盒。Detect furniture boxes hugging inner-frame corners."""
        content = BBox(10, 10, 990, 590)
        self.assertTrue(_flush_with_content_corner(BBox(10, 10, 200, 50), content))
        self.assertFalse(_flush_with_content_corner(BBox(50, 50, 200, 150), content))

    def test_mostly_inside(self):
        """判断组件是否主要落在说明框内。Check whether a box mostly lies inside a container."""
        container = BBox(0, 0, 100, 100)
        self.assertTrue(_mostly_inside(BBox(10, 10, 20, 20), container))
        self.assertFalse(_mostly_inside(BBox(90, 90, 110, 110), container))


if __name__ == "__main__":
    unittest.main()
