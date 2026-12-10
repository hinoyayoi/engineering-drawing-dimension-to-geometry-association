"""验证单图切片、重复运行一致性和批量失败隔离。

Verify single-drawing slicing, repeatability, and batch failure isolation.
"""

import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.pdfgen.canvas import Canvas

from drawing_association.slicing.boxes import BBox
from drawing_association.slicing.config import SliceConfig
from drawing_association.workflows.slice_drawing import parse_pages, slice_cases, slice_drawing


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
    def test_page_spec_rejects_zero_and_descending_ranges(self):
        """验证合法组合页码，并拒绝零页和倒序区间。

        Accept mixed page selections and reject zero and descending ranges.
        """
        self.assertEqual(parse_pages("1,3-4"), {1, 3, 4})
        for value in ("1,0", "3-1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_pages(value)

    def test_missing_requested_page_is_rejected_before_export(self):
        """包含超出文档页数的选择必须在导出前报错。

        Reject selections containing a missing page before writing any slices.
        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "drawing.pdf"
            output = root / "output"
            write_drawing(source)

            with self.assertRaises(ValueError):
                slice_drawing(source, output, SliceConfig(dpi=72), pages={1, 999})
            self.assertFalse(output.exists())

    def test_rotated_crop_box_keeps_all_four_sides(self):
        """检查偏移的旋转裁剪框能导出完整轮廓。

        Verify that an offset CropBox on a rotated page retains the full outline.
        """
        buffer = BytesIO()
        canvas = Canvas(buffer, pagesize=(220, 165))
        canvas.rect(50, 55, 100, 35)
        canvas.save()
        writer = PdfWriter(clone_from=PdfReader(buffer))
        page = writer.pages[0]
        page.mediabox = RectangleObject((10, 15, 190, 140))
        page.cropbox = RectangleObject((21, 30, 167, 130))
        page.rotate(270)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "rotated.pdf"
            output = root / "output"
            writer.write(source)
            manifest = slice_drawing(source, output, SliceConfig(dpi=72))
            result, = manifest["pages"]
            self.assertEqual(result["visible_bbox_pt"], [10, 23, 110, 169])
            region, = result["slices"]
            self.assertEqual(region["bbox_pt"], [42, 32, 93, 148])
            with Image.open(output / region["png"]) as image:
                self.assertEqual(image.size, (51, 116))
                ink = image.convert("L").point(lambda value: 255 if value < 128 else 0)
                self.assertIsNotNone(ink.getbbox())
                for actual, expected in zip(ink.getbbox(), (8, 8, 43, 108)):
                    self.assertAlmostEqual(actual, expected, delta=2)

    def test_rectangular_inner_frame_keeps_views_separate(self):
        """单个矩形内框不会把内部视图并为一张。

        Keep two views separate when the inner frame is one rectangle.
        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "rect-frame.pdf"
            canvas = Canvas(str(source), pagesize=(800, 500))
            canvas.rect(30, 20, 740, 460)
            for x in (110, 430):
                canvas.rect(x, 185, 150, 110)
                canvas.line(x + 20, 205, x + 55, 255)
            canvas.save()
            manifest = slice_drawing(source, root / "output", SliceConfig(dpi=72))

            page, = manifest["pages"]
            self.assertEqual(page["content_bbox_pt"], [30, 20, 770, 480])
            self.assertEqual(
                [item["geom_bbox_pt"] for item in page["slices"]],
                [[110, 205, 260, 315], [430, 205, 580, 315]],
            )
            self.assertEqual([item["n_primitives"] for item in page["slices"]], [2, 2])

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
