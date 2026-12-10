"""获取旋转和裁剪后的 PDF 页面坐标。

Read PDF page coordinates after rotation and cropping.
"""


def page_display_coordinates(page, source_page):
    """返回可见页面范围和还原到 PDF 原始坐标的变换。

    Return the visible page bounds and the transform to native PDF coordinates.

    Args:
        page: pdfplumber 解析的页面，提供显示尺寸和旋转角。 The pdfplumber page supplying display size and rotation.
        source_page: 同一页的 pypdf 对象，提供原始页框与单位。 The matching pypdf page supplying native boxes and units.
    """
    # 页面坐标以旋转后 MediaBox 左上角为原点，经仿射变换回到原 PDF 坐标。
    # Map the rotated MediaBox's top-left coordinates to the original PDF with an affine transform.
    left, bottom, right, top = map(float, source_page.mediabox)
    page_to_pdf = {
        0: (1, 0, 0, -1, left, top),
        90: (0, 1, 1, 0, left, bottom),
        180: (-1, 0, 0, 1, right, bottom),
        270: (0, -1, -1, 0, right, top),
    }[page.rotation]
    # 旋转和翻转部分为正交变换，减去平移后用转置将裁剪框映射到页面坐标。
    # Subtract the translation and transpose the orthogonal part to map the crop box to page coordinates.
    a, b, c, d, e, f = page_to_pdf
    crop_points = [
        (a * (float(x) - e) + b * (float(y) - f), c * (float(x) - e) + d * (float(y) - f))
        for x, y in (source_page.cropbox.lower_left, source_page.cropbox.upper_right)
    ]
    crop_x, crop_y = zip(*crop_points)
    return {
        "rotation_degrees": page.rotation,
        "size": (page.width, page.height),
        "visible_box": (
            max(0, min(crop_x)), max(0, min(crop_y)), min(page.width, max(crop_x)), min(page.height, max(crop_y))
        ),
        "points_per_pdf_unit": float(source_page.user_unit),
        "page_to_source_pdf_matrix": page_to_pdf,
    }
