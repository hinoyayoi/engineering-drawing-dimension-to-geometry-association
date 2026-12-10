"""从命令行运行两条独立流程并写出统一报告。

Run both workflows and produce one combined report from the command line.
"""

import argparse
from pathlib import Path

from drawing_association.workflows.run_all import run_all


def main() -> int:
    """处理两阶段参数，报告各阶段状态和统一报告路径。

    Parse arguments for both stages and report their statuses and the combined report path.
    """
    parser = argparse.ArgumentParser(description="Run line numbering and annotation OCR with one combined report.")
    parser.add_argument("--input", type=Path, default=Path("data"), help="One PDF or a directory of PDFs.")
    parser.add_argument("--output", type=Path, default=Path("outputs/all"), help="Directory for the combined run.")
    parser.add_argument("--baseline", type=Path, help="Previous geometry run directory for comparison.")
    parser.add_argument("--reference", type=Path, help="Manual annotation reference JSON for a single PDF.")
    args = parser.parse_args()
    try:
        stages = run_all(args.input, args.output, args.baseline, args.reference)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    failures = 0
    for stage, records in stages.items():
        passed = sum(record["status"] == "ok" for record in records)
        failed = sum(record["status"] == "error" for record in records)
        failures += failed
        print(f"{stage}: {passed} passed, {failed} failed")
    print(f"Report: {(args.output / 'report.html').resolve()}")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
