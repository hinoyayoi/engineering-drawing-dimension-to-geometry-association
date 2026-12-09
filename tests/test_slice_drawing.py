"""验证单图切片、重复运行一致性和批量失败隔离。

Verify single-drawing slicing, repeatability, and batch failure isolation.
"""

import tempfile
import unittest
from pathlib import Path

from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from drawing_association.slicing.boxes import BBox
from drawing_association.slicing.config import SliceConfig
from drawing_association.workflows.slice_drawing import slice_cases, slice_drawing


def write_drawing(path: Path) -> None:
    """写入含两个视图、参数说明和标题栏的合成 PDF。Write a synthetic PDF with two views, a parameter note, and a title block.

    Args:
        path: 测试 PDF 的输出路径。 Destination path for the test PDF.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(str(path), pagesize=(800, 500))
    # 内图框用四条长直线绘制，匹配 CAD 导出的常见形式。
    # Draw the inner frame as four long lines, matching common CAD exports.
    canvas.line(30, 20, 770, 20)
    canvas.line(30, 480, 770, 480)
    canvas.line(30, 20, 30, 480)
    canvas.line(770, 20, 770, 480)
    for y in range(20, 151, 20):
        canvas.line(520, y, 770, y)
    for x in range(520, 771, 50):
        canvas.line(x, 20, x, 150)
    canvas.drawString(540, 60, "TITLE")
    canvas.drawString(540, 100, "REV")
    # 两个带尺寸文字的视图。Two views with dimension text.
    canvas.rect(100, 200, 200, 180)
    canvas.circle(200, 290, 40)
    canvas.drawString(180, 385, "52")
    canvas.rect(560, 200, 140, 180)
    canvas.circle(630, 290, 35)
    canvas.drawString(615, 385, "40")
    # 独立的参数说明。A standalone parameter note.
    canvas.drawString(320, 450, "a=56mm, b=28mm")
    canvas.save()


class SliceDrawingTest(unittest.TestCase):
    def test_synthetic_drawing_produces_views_and_note(self):
        """确认两个视图、参数说明、标题栏排除和重复运行一致。Check two views, the note, title-block exclusion, and rerun stability."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "drawing.pdf"
            write_drawing(source)
            config = SliceConfig(dpi=72, padding_pt=8)

            manifest = slice_drawing(source, root / "first", config)
            page = manifest["pages"][0]
            kinds = [record["kind"] for record in page["slices"]]
            self.assertEqual(kinds.count("view"), 2)
            self.assertEqual(kinds.count("parameter_note"), 1)

            note = next(record for record in page["slices"] if record["kind"] == "parameter_note")
            self.assertIn("a=56mm", " ".join(note["texts"]))

            title_block = BBox(*page["title_block_bbox_pt"])
            for record in page["slices"]:
                self.assertFalse(BBox(*record["bbox_pt"]).intersects(title_block))
                png = root / "first" / record["png"]
                self.assertTrue(png.is_file())
                with Image.open(png) as image:
                    self.assertGreater(image.width, 0)
                    self.assertGreater(image.height, 0)

            repeated = slice_drawing(source, root / "second", config)
            self.assertEqual(manifest, repeated)

    def test_batch_isolates_bad_pdf(self):
        """确认坏文件只影响自身状态。Check that one bad PDF only affects its own record."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inputs = root / "inputs"
            write_drawing(inputs / "good.pdf")
            (inputs / "bad.pdf").write_bytes(b"not a PDF")
            records = slice_cases(
                inputs, root / "output", SliceConfig(dpi=72, padding_pt=8)
            )
            by_case = {record["case"]: record for record in records}
            self.assertEqual(by_case["good.pdf"]["status"], "ok")
            self.assertGreaterEqual(by_case["good.pdf"]["slices"], 3)
            self.assertEqual(by_case["bad.pdf"]["status"], "error")
            self.assertTrue((root / "output" / "results.json").is_file())


if __name__ == "__main__":
    unittest.main()
