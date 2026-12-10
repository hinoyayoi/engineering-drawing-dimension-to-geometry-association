"""从命令行运行单张矢量 PDF 视图切片。

Run view slicing for a single vector PDF from the command line.
"""

import argparse
import sys
from pathlib import Path

# 直接执行此脚本时，Python 从 tools/ 查找模块。加入仓库根目录以保留原命令。
# Direct execution starts module lookup in tools/. Add the repo root for the existing command.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from drawing_association.slicing.config import SliceConfig
from drawing_association.workflows.slice_drawing import parse_pages, slice_drawing


def main() -> int:
    """从命令行读取输入 PDF、输出目录和切片参数。Read the source PDF, output directory, and slicing options from the command line."""
    parser = argparse.ArgumentParser(description="Slice a vector PDF into per-view PNG crops.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--dpi", type=int, default=300, help="PNG resolution.")
    parser.add_argument("--padding", type=float, default=8.0, help="Fixed padding in PDF points.")
    parser.add_argument("--pages", type=str, help="1-based pages, e.g. 1,3 or 2-4. Defaults to all pages.")
    args = parser.parse_args()
    config = SliceConfig(dpi=args.dpi, padding_pt=args.padding)
    manifest = slice_drawing(args.source, args.output_dir, config, parse_pages(args.pages))
    slices = sum(len(page["slices"]) for page in manifest["pages"])
    print(f"{len(manifest['pages'])} page(s), {slices} slice(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
