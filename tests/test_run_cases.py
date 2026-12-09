"""验证批量样图对比和单个坏文件的隔离行为。

Test batch comparisons and isolation of a broken case.
"""

import tempfile
import unittest
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

from drawing_association.workflows.run_cases import run_cases


def write_case(path: Path, y: int = 40) -> None:
    """写入带一条直线的合成矢量 PDF。

    Write a synthetic vector PDF with one line segment.

    Args:
        path: 写入测试 PDF 的路径。 The destination path for the test PDF.
        y: 线段距页面底部的距离，默认 40 pt。 The line's height above the page bottom, defaulting to 40 pt.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(str(path), pagesize=(200, 160))
    canvas.line(20, y, 140, y)
    canvas.save()


class RunCasesTest(unittest.TestCase):
    def test_compares_pages_and_reports_each_case(self):
        """覆盖相同、移动、新增、移除和解析失败的样图。

        Cover unchanged, moved, added, removed, and invalid PDF cases.
        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before = root / "before"
            after = root / "after"
            baseline = root / "baseline"
            current = root / "current"
            nested = "nested/room & #1.pdf"
            for name in (nested, "moved.pdf", "removed.pdf"):
                write_case(before / name)
            write_case(after / nested)
            # 只移动线段的位置，验证数量相同的几何变更也能检出。
            # Move a line without changing the count to test geometry comparison.
            write_case(after / "moved.pdf", y=60)
            write_case(after / "added.pdf")
            (after / "bad.pdf").write_bytes(b"not a PDF")

            run_cases(before, baseline)
            result = {record["case"]: record for record in run_cases(after, current, baseline)}

            self.assertEqual(result[nested]["comparison"], "unchanged")
            self.assertEqual(result["moved.pdf"]["comparison"], "changed")
            self.assertEqual(result["moved.pdf"]["segments"], result["moved.pdf"]["previous_segments"])
            self.assertEqual(result["added.pdf"]["comparison"], "new")
            self.assertEqual(result["removed.pdf"]["comparison"], "removed")
            self.assertEqual(result["bad.pdf"]["status"], "error")
            for preview in result[nested]["previews"][0]:
                self.assertTrue((current / "cases" / nested / preview).is_file())
            report = (current / "report.html").read_text(encoding="utf-8")
            self.assertIn("room &amp; #1.pdf", report)
            self.assertIn("room%20%26%20%231.pdf", report)
