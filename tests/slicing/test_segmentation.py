"""验证圆盘膨胀及连通域编号。

Verify disk dilation and connected-component numbering.
"""

import unittest

import numpy as np

from drawing_association.slicing.segmentation import _label_components, dilate_and_label


class SegmentationTest(unittest.TestCase):
    """固定切片掩膜的几何语义。Pin down the slicing mask geometry."""

    def test_disk_dilation_stops_at_page_edges(self):
        """验证圆形膨胀裁在页内。Keep disk dilation within the page."""
        mask = np.zeros((5, 7), dtype=bool)
        mask[0, 0] = mask[4, 6] = True
        np.testing.assert_array_equal(
            dilate_and_label(mask, dilation_pt=2, cell_pt=1),
            [
                [1, 1, 1, 0, 0, 0, 0],
                [1, 1, 0, 0, 0, 0, 0],
                [1, 0, 0, 0, 0, 0, 2],
                [0, 0, 0, 0, 0, 2, 2],
                [0, 0, 0, 0, 2, 2, 2],
            ],
        )

    def test_diagonal_bridges_merge_labels_in_scan_order(self):
        """验证对角连接和紧凑编号。Merge diagonal neighbors and keep compact labels."""
        mask = np.array([
            [1, 0, 1, 0, 0, 0, 1],
            [0, 1, 0, 1, 0, 0, 0],
            [0, 0, 0, 0, 0, 1, 0],
        ], dtype=bool)
        np.testing.assert_array_equal(
            _label_components(mask),
            [
                [1, 0, 1, 0, 0, 0, 2],
                [0, 1, 0, 1, 0, 0, 0],
                [0, 0, 0, 0, 0, 3, 0],
            ],
        )

    def test_ring_runs_share_a_label_and_keep_the_hole(self):
        """验证同一行的环边相连，环内孤点独立。Join ring sides across rows and keep the island separate."""
        mask = np.array([
            [1, 1, 1, 1, 1, 0, 1],
            [1, 0, 0, 0, 1, 0, 0],
            [1, 0, 1, 0, 1, 0, 0],
            [1, 0, 0, 0, 1, 0, 0],
            [1, 1, 1, 1, 1, 0, 0],
        ], dtype=bool)
        np.testing.assert_array_equal(
            _label_components(mask),
            [
                [1, 1, 1, 1, 1, 0, 2],
                [1, 0, 0, 0, 1, 0, 0],
                [1, 0, 3, 0, 1, 0, 0],
                [1, 0, 0, 0, 1, 0, 0],
                [1, 1, 1, 1, 1, 0, 0],
            ],
        )
