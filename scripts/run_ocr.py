"""从命令行独立识别并验收标注文字。

Recognize and evaluate annotation text independently from the command line.
"""

import argparse
from pathlib import Path

from drawing_association.workflows.recognize_annotations import run_annotation_cases


def main() -> int:
    """处理 OCR 参数，报告人工参考命中数及报告路径。

    Parse OCR arguments and report reference matches and the report path.
    """
    parser = argparse.ArgumentParser(description="Run annotation OCR and optional manual-reference evaluation.")
    parser.add_argument("--input", type=Path, default=Path("data"), help="One PDF or a directory of PDFs.")
    parser.add_argument("--output", type=Path, default=Path("outputs/annotation-ocr"), help="Directory for the OCR run.")
    parser.add_argument("--reference", type=Path, help="Manual annotation reference JSON for a single PDF.")
    args = parser.parse_args()
    try:
        records = run_annotation_cases(args.input, args.output, args.reference)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for record in records:
        if evaluation := record.get("evaluation"):
            matched, expected = evaluation["matched_count"], evaluation["expected_count"]
            print(f"{record['case']}: {matched}/{expected} reference labels matched")
    passed = sum(record["status"] == "ok" for record in records)
    failed = sum(record["status"] == "error" for record in records)
    print(f"{passed} passed, {failed} failed. Report: {(args.output / 'report.html').resolve()}")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
