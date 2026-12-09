"""从命令行批量运行矢量 PDF 视图切片。

Run vector PDF view slicing for a file or directory from the command line.
"""

import argparse
from pathlib import Path

from drawing_association.slicing.config import SliceConfig
from drawing_association.workflows.slice_drawing import parse_pages, slice_cases


def main() -> int:
    """处理命令行参数，输出切片结果位置和失败数量。Parse CLI arguments and print the output path and failure count."""
    parser = argparse.ArgumentParser(description="Slice vector engineering drawings into per-view PNG crops.")
    parser.add_argument("--input", type=Path, default=Path("data"), help="One PDF or a directory of PDFs.")
    parser.add_argument("--output", type=Path, default=Path("outputs/slices"), help="Directory for the new run.")
    parser.add_argument("--dpi", type=int, default=300, help="PNG resolution.")
    parser.add_argument("--padding", type=float, default=8.0, help="Fixed padding in PDF points.")
    parser.add_argument("--pages", type=str, help="1-based pages, e.g. 1,3 or 2-4. Defaults to all pages.")
    args = parser.parse_args()
    config = SliceConfig(dpi=args.dpi, padding_pt=args.padding)
    try:
        records = slice_cases(args.input, args.output, config, parse_pages(args.pages))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    passed = sum(record["status"] == "ok" for record in records)
    failed = sum(record["status"] == "error" for record in records)
    print(f"{passed} passed, {failed} failed. Results: {(args.output / 'results.json').resolve()}")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
