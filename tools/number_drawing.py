"""从命令行运行单张工程图编号。

Run numbering for a single drawing from the command line.
"""

import argparse
import sys
from pathlib import Path

# 直接执行此脚本时，Python 从 tools/ 查找模块。加入仓库根目录以保留原命令。
# Direct execution starts module lookup in tools/. Add the repo root for the existing command.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from drawing_association.workflows.number_drawing import number_drawing


def main():
    """从命令行读取输入 PDF 和输出目录。

    Read the source PDF and output directory from the command line.
    """
    parser = argparse.ArgumentParser(description="Number vector PDF line segments and overlay selected IDs.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    pages = number_drawing(args.source, args.output_dir)["pages"]
    print(f"{len(pages)} page(s), {sum(len(page['line_segments']) for page in pages)} line segments")


if __name__ == "__main__":
    main()
