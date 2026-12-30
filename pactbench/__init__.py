"""PACTBench. Replay frozen model outputs or evaluate a new extractor."""

import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DIGEST = "30478c53380cbd2b038c94a339582fe10ce7647879cc25b0fc5532df8d4c5c8b"
VIEWS = ("clean", "00", "10", "01", "11")
MONEY = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2}"
ANSWER = re.compile(r"\s*\$?\s*(" + MONEY + r")\s*")
SOURCE = re.compile(r"(?<![\d.,+-])(" + MONEY + r")(?![\d.,])")


def cents(amount):
    return int(amount.replace(",", "").replace(".", ""))


def parse(reply):
    match = ANSWER.fullmatch(reply)
    return cents(match[1]) if match and len(match[1]) < 128 else None


def present(text):
    return {cents(s) for s in SOURCE.findall(text)}


def quorum(values, minimum):
    counts = Counter(a for a in values if a is not None)
    return next((a for a, n in counts.items() if n >= minimum), None)


def cycle(a, b, c, d):
    if None not in (a, b, c, d) and a == d and b == c and a != b:
        return a
    return None


def wilson(wrong, accepted):
    if not accepted:
        return None, None
    z = 1.959964
    p = wrong / accepted
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * accepted)) / accepted)
    return tuple(
        round(
            max(
                0.0,
                min(
                    1.0,
                    (p + z * z / (2 * accepted) + s * margin) / (1 + z * z / accepted),
                ),
            ),
            6,
        )
        for s in (-1, 1)
    )


def load():
    raw = (DATA / "demo.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Frozen data checksum mismatch")
    cases = json.loads(raw)["cases"]
    meta = (DATA / "run.json").read_bytes()
    if (
        hashlib.sha256(meta).hexdigest()
        != "e73e5713066689fb6ea9de9b26f3c5f64eaaf81254cb16bfa2470ef30070c98a"
    ):
        raise ValueError("Run metadata mismatch")
    config = json.loads(meta)
    if (
        hashlib.sha256((DATA / "protocol.md").read_bytes()).hexdigest()
        != config["protocol"]
    ):
        raise ValueError("Protocol mismatch")
    return cases, config


def inputs(case):
    table = case["variants"]
    return {"clean": table["00"]["text"], **{v: table[v]["ocr"] for v in VIEWS[1:]}}


def prompts(cases, task):
    for case in cases:
        for view, text in inputs(case).items():
            yield {"id": case["id"], "view": view, "prompt": task + text}


def predictions(lines, cases):
    required = {(case["id"], v) for case in cases for v in VIEWS}
    found = {}
    for n, line in enumerate(lines, start=1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            raise ValueError(f"Invalid JSON on line {n}") from None
        if (
            not isinstance(row, dict)
            or set(row) != {"id", "view", "reply"}
            or type(row["id"]) is not int
            or not isinstance(row["view"], str)
            or not isinstance(row["reply"], str)
        ):
            raise ValueError(
                f"Expected integer id, string view and string reply on line {n}"
            )
        key = row["id"], row["view"]
        if key not in required or key in found:
            raise ValueError(f"Unknown or duplicate key on line {n}")
        found[key] = row["reply"]
    if required - found.keys():
        raise ValueError(
            f"Missing {len(required) - len(found)} predictions. Use '?' for abstentions."
        )
    return found


def decisions(case, external=None):
    i = case["id"]
    support = {v: present(s) for v, s in inputs(case).items()}
    replies = (
        case["replies"]
        if external is None
        else {v: {"external": external[i, v]} for v in VIEWS}
    )
    panel = {}
    for model in replies["clean"]:
        amounts = {}
        for v in VIEWS:
            amount = parse(replies[v][model])
            amounts[v] = amount if amount in support[v] else None
        amounts["cycle"] = cycle(*(amounts[v] for v in VIEWS[1:]))
        panel[model] = amounts
    gold = cents(case["variants"]["00"]["target"])
    previous = cents(case["variants"]["10"]["target"])
    for view in ("clean", "00", "cycle"):
        values = {model: row[view] for model, row in panel.items()}
        if external is None:
            values.update({f"vote{k}": quorum(values.values(), k) for k in (3, 4)})
        for rule, amount in values.items():
            yield {
                "id": i,
                "view": view,
                "rule": rule,
                "predicted_cents": amount,
                "gold_cents": gold,
                "gold_absent": gold
                not in support["clean" if view == "clean" else "00"],
                "previous": amount == previous,
            }


def evaluate(cases, external=None):
    counts = {}
    errors = []
    for case in cases:
        for row in decisions(case, external):
            stats = counts.setdefault((row["view"], row["rule"]), Counter())
            amount = row["predicted_cents"]
            if amount is None:
                continue
            stats["accepted"] += 1
            if amount != row["gold_cents"]:
                stats["wrong"] += 1
                stats["absent"] += row["gold_absent"]
                stats["previous"] += row["previous"]
                errors.append(row)
    results = []
    n = len(cases)
    for (view, rule), stats in counts.items():
        a, w = stats["accepted"], stats["wrong"]
        lo, hi = wilson(w, a)
        results.append(
            {
                "view": view,
                "rule": rule,
                "cases": n,
                "accepted": a,
                "wrong": w,
                "review": n - a,
                "coverage": a / n,
                "risk": w / a if a else None,
                "lo95": lo,
                "hi95": hi,
                "wrong_gold_absent": stats["absent"],
                "wrong_previous": stats["previous"],
                "correct": a - w,
                "correct_per_case": (a - w) / n,
            }
        )
    return results, errors


def save(directory, results, errors):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "leaderboard.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    fields = (
        "id",
        "view",
        "rule",
        "predicted_cents",
        "gold_cents",
        "gold_absent",
        "previous",
    )
    for name, rows, header in (
        ("leaderboard", results, list(results[0])),
        ("errors", errors, fields),
    ):
        with (directory / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, header, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
