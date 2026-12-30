"""Run from a checkout with python -m pactbench."""

import argparse
import json
from pathlib import Path

from . import evaluate, load, predictions, prompts, save


def main():
    parser = argparse.ArgumentParser(description="PACTBench • public development slice")
    cmds = parser.add_subparsers(dest="cmd", required=True)
    cmds.add_parser(
        "prompts", help="Print 3,000 JSONL prompts without reference answers"
    )
    replay = cmds.add_parser("replay", help="Replay the four recorded models")
    score = cmds.add_parser("score", help="Evaluate a single external model")
    score.add_argument("file", type=Path)
    for cmd in (replay, score):
        cmd.add_argument(
            "--out", type=Path, help="Write JSON and CSV reports to an empty directory"
        )
    args = parser.parse_args()
    try:
        cases, run = load()
        if args.cmd == "prompts":
            for row in prompts(cases, run["prompt"]):
                print(json.dumps(row))
            return
        external = None
        if args.cmd == "score":
            with args.file.open(encoding="utf-8") as f:
                external = predictions(f, cases)
        results, errors = evaluate(cases, external)
        if args.out:
            if args.out.exists() and any(args.out.iterdir()):
                parser.error("Choose an empty directory for --out")
            save(args.out, results, errors)
        print(
            f"{'view':<8} {'rule':<18} {'accepted':>9} {'wrong':>6} {'coverage':>10} {'risk':>9}"
        )
        for row in results:
            risk = "—" if row["risk"] is None else f"{row['risk']:.2%}"
            print(
                f"{row['view']:<8} {row['rule']:<18} {row['accepted']:9} {row['wrong']:6} {row['coverage']:10.2%} {risk:>9}"
            )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
