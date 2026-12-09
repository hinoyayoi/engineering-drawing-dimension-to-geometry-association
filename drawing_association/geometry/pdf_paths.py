"""提取 PDF 路径、线段锚点和页面坐标变换。

Extract PDF paths, line segment anchors, and page coordinate transforms.
"""


# 坐标和 JSON 中声明的精度共用此位数，保证两者一致。
# Use the same decimal precision for coordinates and their JSON metadata.
COORDINATE_DECIMALS = 4


def extract_page(page, source_page):
    """返回一页的原始路径、线段锚点及坐标变换。

    Return one page's source paths, line anchors, and coordinate transform.

    Args:
        page: pdfplumber 解析得到的页面，提供路径和文字。 The pdfplumber page providing paths and text.
        source_page: 同一页的 pypdf 对象，提供原始页框和单位。 The matching pypdf page providing native boxes and units.
    """
    origin_x, origin_y = page.mediabox[:2]
    prefix = f"P{page.page_number}"
    paths = []
    segments = []
    # 按图元类型和解析顺序遍历，使相同输入生成相同编号。
    # Traverse shapes in fixed type and parser order so reruns preserve IDs.
    for kind in ("line", "rect", "curve"):
        for shape in page.objects.get(kind, []):
            commands = [
                [
                    operator,
                    *[
                        (round(x - origin_x, COORDINATE_DECIMALS), round(y - origin_y, COORDINATE_DECIMALS))
                        for x, y in points
                    ],
                ]
                for operator, *points in shape["path"]
            ]
            path_id = f"{prefix}-PATH{len(paths) + 1:04d}"
            paths.append({
                "path_id": path_id,
                "kind": kind,
                "stroke": shape["stroke"],
                "fill": shape["fill"],
                "line_width": shape["linewidth"],
                "dash": shape.get("dash"),
                "marked_content_tag": shape.get("tag"),
                "commands": commands,
            })
            # 保留填充和曲线路径供溯源，只为描边路径的直线边编号。
            # Keep fill and curve commands for provenance, and only number straight stroked edges.
            if not shape["stroke"]:
                continue
            for command_index, (operator, *points) in enumerate(commands):
                if operator == "m":
                    subpath_start = previous = points[0]
                    continue
                # h 闭合当前子路径，终点来自最近一次 m 命令。
                # The h command closes the subpath at the most recent m point.
                end = subpath_start if operator == "h" else points[-1]
                if operator in ("l", "h") and previous != end:
                    entity_id = f"{prefix}-L{len(segments) + 1:04d}"
                    midpoint = tuple(round((a + b) / 2, COORDINATE_DECIMALS) for a, b in zip(previous, end))
                    segments.append({
                        "entity_id": entity_id,
                        "source": {"path_id": path_id, "command_index": command_index},
                        "anchors": {
                            role: {"anchor_id": f"{entity_id}-{role}", "point": point}
                            for role, point in (("start", previous), ("end", end), ("midpoint", midpoint))
                        },
                    })
                previous = end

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
        "page_index": page.page_number - 1,
        "rotation_degrees": page.rotation,
        "size": (page.width, page.height),
        "visible_box": (
            max(0, min(crop_x)), max(0, min(crop_y)), min(page.width, max(crop_x)), min(page.height, max(crop_y))
        ),
        "points_per_pdf_unit": float(source_page.user_unit),
        "page_to_source_pdf_matrix": page_to_pdf,
        "text_character_count": len(page.chars),
        "paths": paths,
        "line_segments": segments,
    }
