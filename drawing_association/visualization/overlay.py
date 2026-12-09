"""将线段编号叠加到工程图 PDF。

Merge line segment labels into an engineering drawing PDF.
"""

from io import BytesIO
from math import dist

from pypdf import PdfReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas


def add_overlay(pdf_page, page_data, page):
    """将可读的编号叠加到 PDF 页上，并返回显示的编号数量。

    Merge readable IDs onto the PDF page and return the number displayed.

    Args:
        pdf_page: 将在原地合并叠图的 pypdf 页面。 The pypdf page to receive the overlay in place.
        page_data: 提取出的线段、锚点和坐标变换。 Extracted segments, anchors, and coordinate transform.
        page: 同一页的 pdfplumber 对象，提供文字位置。 The matching pdfplumber page providing text positions.
    """
    width, height = page_data["size"]
    left, top, right, bottom = page_data["visible_box"]
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=(width, height))
    font_size = 5
    canvas.setFont("Helvetica", font_size)
    canvas.setLineWidth(0.6)
    origin_x, origin_y = page.mediabox[:2]
    occupied = [
        (char["x0"] - origin_x, char["top"] - origin_y, char["x1"] - origin_x, char["bottom"] - origin_y)
        for char in page.chars
    ]
    label_count = 0
    # 优先标记长线段，避免短碎线占满叠图空间。
    # Label longer segments first so short fragments do not crowd the overlay.
    segments = sorted(
        page_data["line_segments"],
        key=lambda segment: dist(segment["anchors"]["start"]["point"], segment["anchors"]["end"]["point"]),
        reverse=True,
    )
    for segment in segments:
        anchors = segment["anchors"]
        x, y = anchors["midpoint"]["point"]
        start_x, start_y = anchors["start"]["point"]
        end_x, end_y = anchors["end"]["point"]
        if dist((start_x, start_y), (end_x, end_y)) < 6:
            break
        label = segment["entity_id"].split("-", 1)[1]
        label_right = x + stringWidth(label, "Helvetica", font_size) + 4
        if not (left + 2 < x and label_right < right - 2 and top + 8 < y < bottom - 2):
            continue
        # shortcut: 中点上下各试一个位置以避开正文和已有编号，密集区评审时再细化。
        # Try above and below the midpoint to avoid text and existing labels. Revisit for dense-region overlays.
        for baseline in (y - 2, y + 7):
            label_top = baseline - font_size
            label_bottom = baseline + 1
            if label_top < top or label_bottom > bottom:
                continue
            if any(x < r and label_right > l and label_top < b and label_bottom > t for l, t, r, b in occupied):
                continue
            occupied.append((x, label_top, label_right, label_bottom))
            canvas.setStrokeColorRGB(0.12, 0.36, 0.85, alpha=0.65)
            canvas.line(start_x, height - start_y, end_x, height - end_y)
            canvas.setFillColorRGB(0.05, 0.21, 0.60)
            canvas.drawString(x + 2, height - baseline, label)
            label_count += 1
            break
    canvas.showPage()
    canvas.save()
    buffer.seek(0)
    # 合并叠图时先把 ReportLab 的左下原点换为页面左上原点，再映射到原 PDF。
    # When merging, flip ReportLab's bottom-left coordinates before mapping to the original PDF.
    a, b, c, d, e, f = page_data["page_to_source_pdf_matrix"]
    pdf_page.merge_transformed_page(
        PdfReader(buffer).pages[0], (a, b, -c, -d, e + c * height, f + d * height)
    )
    return label_count
