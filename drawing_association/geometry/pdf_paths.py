"""提取 PDF 路径、线段锚点和页面坐标变换。

Extract PDF paths, line segment anchors, and page coordinate transforms.
"""

from drawing_association.geometry.page_coordinates import page_display_coordinates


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

    return {
        "page_index": page.page_number - 1,
        **page_display_coordinates(page, source_page),
        "text_character_count": len(page.chars),
        "paths": paths,
        "line_segments": segments,
    }
