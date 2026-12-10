"""验证统一入口仍以两个独立工作流生成结果。

Verify that the combined entry point runs two independent workflows.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from drawing_association.workflows.run_all import run_all


class RunAllTest(unittest.TestCase):
    def test_keeps_stage_arguments_and_embeds_independent_reports(self):
        """基线和人工参考各发给对应阶段，统一页面引用两份阶段报告。

        Route validation inputs to their own stages and embed both stage reports.
        """
        source = Path("data/example.pdf")
        baseline = Path("outputs/baseline")
        reference = Path("data/reference.json")
        geometry = [{"case": "example.pdf", "status": "ok", "segments": 3, "labels": 2, "comparison": "unchanged"}]
        ocr = [{
            "case": "example.pdf",
            "status": "ok",
            "pdf_text_count": 4,
            "ocr_only_count": 1,
            "evaluation": {"matched_count": 4, "expected_count": 4},
        }]

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            with (
                patch("drawing_association.workflows.run_all.run_cases", return_value=geometry) as geometry_run,
                patch("drawing_association.workflows.run_all.run_annotation_cases", return_value=ocr) as ocr_run,
            ):
                stages = run_all(source, output, baseline, reference)

            geometry_run.assert_called_once_with(source, output / "geometry", baseline)
            ocr_run.assert_called_once_with(source, output / "ocr", reference)
            self.assertEqual(stages, {"geometry": geometry, "ocr": ocr})
            report = (output / "report.html").read_text(encoding="utf-8")
            self.assertIn('src="geometry/report.html"', report)
            self.assertIn('src="ocr/report.html"', report)
