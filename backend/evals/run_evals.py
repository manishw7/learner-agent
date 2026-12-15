"""Run the teaching-quality evaluation suite.

Examples:
    PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --offline
    PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode fast
    PYTHONPATH=backend ./.venv/bin/python -m evals.run_evals --mode deep --categories A,B,C,D,G,J,L
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from .harness import EvalHarness, render_report, results_to_json

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Teaching-quality evaluation harness")
    parser.add_argument("--mode", choices=["fast", "deep", "both"], default="fast")
    parser.add_argument("--categories", default="", help="Comma-separated category letters, e.g. A,B,G")
    parser.add_argument("--cases", default="", help="Comma-separated case ids, e.g. A1,G1")
    parser.add_argument("--offline", action="store_true", help="Run deterministic cases only")
    parser.add_argument("--deep-full", action="store_true", help="Run every case in deep mode (slow)")
    parser.add_argument("--report", default="", help="Markdown output path")
    parser.add_argument("--json-dir", default=str(RESULTS_DIR))
    args = parser.parse_args(argv)

    categories = [part.strip().upper() for part in args.categories.split(",") if part.strip()] or None
    case_ids = [part.strip().upper() for part in args.cases.split(",") if part.strip()] or None
    modes = ["fast", "deep"] if args.mode == "both" else [args.mode]
    if args.offline:
        modes = ["fast"]

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    reports: list[str] = []
    for mode in modes:
        harness = EvalHarness(
            mode=mode, categories=categories, case_ids=case_ids,
            offline=args.offline, deep_subset=not args.deep_full,
        )
        try:
            results = harness.run()
            metadata = {
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "mode": mode,
                "model": harness.model,
                "settings": harness.settings,
                "cases": [case.id for case in harness.cases],
                "offline": args.offline,
                "prompt_version": "eval-1",
            }
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            json_path = Path(args.json_dir) / f"eval-{stamp}-{mode}.json"
            json_path.write_text(results_to_json(results, metadata), encoding="utf-8")
            report = render_report(
                results,
                mode_label="offline deterministic" if args.offline else f"{mode} reasoning",
                model=harness.model,
                metadata=metadata,
            )
            reports.append(report)
            summary_line = report.splitlines()[5] if len(report.splitlines()) > 5 else ""
            print(f"[{mode}] {summary_line}")
            print(f"[{mode}] JSON → {json_path}")
        finally:
            harness.close()

    if args.report and reports:
        Path(args.report).write_text("\n\n---\n\n".join(reports), encoding="utf-8")
        print(f"Report → {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
