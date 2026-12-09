"""验证几何编号和叠图的坐标回投。

Verify line numbering and the overlay's coordinate mapping.
"""

import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

import pdfplumber
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.pdfgen.canvas import Canvas

from drawing_association.workflows.number_drawing import number_drawing


class NumberDrawingTest(unittest.TestCase):
    def test_rotated_cropped_drawing_preserves_ids_and_overlay_coordinates(self):
        """确认旋转后的编号可复现，叠加线与原线重合。

        Check that IDs are repeatable and the overlay matches the rotated source line.
        """
        buffer = BytesIO()
        canvas = Canvas(buffer, pagesize=(220, 150))
        canvas.line(30, 65, 150, 65)
        canvas.save()
        writer = PdfWriter(clone_from=PdfReader(buffer))
        page = writer.pages[0]
        # 用偏移且不对称的裁剪框，覆盖叠图错位最容易发生的情况。
        # Use offset, asymmetric boxes to expose rotation and translation mistakes.
        page.mediabox = RectangleObject((10, 15, 190, 140))
        page.cropbox = RectangleObject((21, 30, 167, 130))
        page.rotate(270)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "rotation.pdf"
            writer.write(source)
            number_drawing(source, root / "first")
            number_drawing(source, root / "second")
            drawing = (root / "first/drawing.json").read_bytes()
            self.assertEqual(drawing, (root / "second/drawing.json").read_bytes())
            page_data = json.loads(drawing)["pages"][0]
            self.assertEqual(page_data["visible_box"], [10, 23, 110, 169])
            segment, = page_data["line_segments"]
            self.assertEqual(segment["entity_id"], "P1-L0001")
            self.assertEqual(segment["anchors"]["start"]["point"], [75, 160])
            self.assertEqual(segment["anchors"]["end"]["point"], [75, 40])

            with pdfplumber.open(root / "first/overlay.pdf") as overlay:
                page = overlay.pages[0]
                self.assertEqual(page.rotation, 270)
                self.assertEqual(len(page.lines), 2)
                self.assertEqual(page.lines[0]["pts"], page.lines[1]["pts"])
