"""枚举可重复运行的 PDF 案例输入。

Discover PDF inputs for repeatable case runs.
"""

from pathlib import Path


def read_cases(source: Path) -> dict[str, Path]:
    """读取一个 PDF 或递归读取目录下的 PDF，以相对路径作为案例名。

    Read one PDF or discover PDFs recursively, keyed by relative path.

    Args:
        source: 一张 PDF 或待递归扫描的目录。 A single PDF or a directory to scan recursively.
    """
    root = source if source.is_dir() else source.parent
    paths = source.rglob("*") if source.is_dir() else (source,)
    cases = {
        path.relative_to(root).as_posix(): path
        for path in paths
        if path.suffix.lower() == ".pdf" and path.is_file()
    }
    if not cases:
        raise ValueError(f"No PDF cases found in {source}")
    return dict(sorted(cases.items()))
