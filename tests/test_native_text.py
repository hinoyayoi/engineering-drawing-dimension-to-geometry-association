"""检查旋转文字、拆分片段与上下公差的提取。

Check rotated native text, split fragments, and stacked tolerance extraction.
"""

import tempfile
import unittest
from pathlib import Path

from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from drawing_association.annotations.native_text import extract_native_text


class NativeTextTest(unittest.TestCase):
    def test_groups_rotated_fragments_and_stacked_tolerances(self):
        """使用合成的矢量 PDF 检验两类工程标注。

        Verify both annotation patterns on a synthetic vector PDF.
        """
        with tempfile.TemporaryDirectory() as name:
            pdf_path = Path(name) / "native.pdf"
            canvas = Canvas(str(pdf_path), pagesize=(300, 220))
            canvas.saveState()
            canvas.translate(55, 160)
            canvas.rotate(31)
            canvas.setFont("Helvetica", 10)
            canvas.drawString(0, 0, "Ø")
            canvas.drawString(stringWidth("Ø", "Helvetica", 10), 0, "10")
            canvas.restoreState()

            nominal = "4×Ø5H9("
            canvas.setFont("Helvetica", 10)
            canvas.drawString(30, 90, nominal)
            stack_x = 30 + stringWidth(nominal, "Helvetica", 10)
            canvas.setFont("Helvetica", 7)
            canvas.drawString(stack_x, 93, "+0.03")
            canvas.drawString(stack_x, 88, "0")
            closing_x = stack_x + stringWidth("+0.03", "Helvetica", 7)
            canvas.setFont("Helvetica", 10)
            canvas.drawString(closing_x, 90, ")")
            canvas.save()

            page = extract_native_text(pdf_path)[0]
            self.assertEqual([item["text"] for item in page], ["Ø10", "4×Ø5H9(+0.03/0)"])
            self.assertAlmostEqual(page[0]["angle"], -31, places=1)
            self.assertGreater(page[1]["bbox"][3] - page[1]["bbox"][1], 8)
