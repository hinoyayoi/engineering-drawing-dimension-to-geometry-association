"""从命令行运行线段编号和基线对比。

Run line numbering and baseline comparison from the command line.
"""

import argparse
from pathlib import Path

from drawing_association.workflows.run_cases import run_cases


def main() -> int:
    """处理命令行参数，输出报告位置和失败数量。

    Handle CLI arguments and print the report path and failure count.
    """
    parser = argparse.ArgumentParser(description="Number vector PDF lines and compare geometry with a baseline.")
    parser.add_argument("--input", type=Path, default=Path("data"), help="One PDF or a directory of PDFs.")
    parser.add_argument("--output", type=Path, default=Path("outputs/cases"), help="Directory for the new run.")
    parser.add_argument("--baseline", type=Path, help="Previous geometry run directory for comparison.")
    args = parser.parse_args()
    try:
        records = run_cases(args.input, args.output, args.baseline)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    passed = sum(record["status"] == "ok" for record in records)
    failed = sum(record["status"] == "error" for record in records)
    print(f"{passed} passed, {failed} failed. Report: {(args.output / 'report.html').resolve()}")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
