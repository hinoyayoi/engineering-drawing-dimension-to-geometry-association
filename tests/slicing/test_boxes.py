"""验证包围盒的合并、裁剪和距离计算。

Verify bounding-box union, clipping, and distance calculations.
"""

import math
import unittest

from drawing_association.slicing.boxes import BBox, union_bboxes


class BBoxTest(unittest.TestCase):
    def test_union_and_padding(self):
        """验证合并与扩展后的边界。Check the bounds after union and padding."""
        first = BBox(0, 0, 10, 10)
        second = BBox(5, 5, 20, 15)
        self.assertEqual(first.union(second), BBox(0, 0, 20, 15))
        self.assertEqual(first.padded(2), BBox(-2, -2, 12, 12))
        self.assertEqual(union_bboxes([first, second]), BBox(0, 0, 20, 15))
        self.assertIsNone(union_bboxes([]))

    def test_clipping(self):
        """验证裁剪到边界和空结果。Check clipping to bounds and the empty result."""
        bounds = BBox(2, 2, 8, 8)
        self.assertEqual(BBox(0, 0, 10, 10).clipped(bounds), BBox(2, 2, 8, 8))
        self.assertIsNone(BBox(0, 0, 1, 1).clipped(bounds))

    def test_distance_between_boxes(self):
        """验证矩形间最短距离。Check the shortest gap between rectangles."""
        first = BBox(0, 0, 1, 1)
        second = BBox(3, 4, 5, 6)
        self.assertTrue(math.isclose(first.distance_to(second), 13 ** 0.5))
        self.assertEqual(first.distance_to(BBox(0.5, 0.5, 2, 2)), 0.0)

    def test_containment(self):
        """验证点与包围盒的包含关系。Check point and box containment."""
        outer = BBox(0, 0, 10, 10)
        self.assertTrue(outer.contains_bbox(BBox(1, 1, 9, 9)))
        self.assertFalse(outer.contains_bbox(BBox(-1, 1, 9, 9)))
        self.assertTrue(outer.contains_point(5, 5))
        self.assertFalse(outer.contains_point(11, 5))


if __name__ == "__main__":
    unittest.main()
