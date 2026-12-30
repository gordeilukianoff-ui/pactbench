"""Export the deterministic public slice from a local run, opening SQLite read-only."""

import hashlib
import itertools
import json
import sqlite3
import sys
from pathlib import Path

from pactbench import DATA, DIGEST


def freeze(root):
    run = json.loads((DATA / "run.json").read_text())
    if json.loads((root / "run.json").read_text()) != run:
        raise ValueError("Run metadata mismatch")
    if (
        hashlib.sha256((DATA / "protocol.md").read_bytes()).hexdigest()
        != run["protocol"]
    ):
        raise ValueError("Protocol mismatch")
    with (root / "documents.jsonl").open(encoding="utf-8") as f:
        docs = [json.loads(line) for line in itertools.islice(f, 600)]
    db = sqlite3.connect((root / "study.db").resolve().as_uri() + "?mode=ro", uri=True)
    rows = {
        (i, view, model): (reply, digest)
        for i, view, model, reply, digest in db.execute(
            "SELECT id,view,model,reply,prompt_hash FROM replies WHERE id BETWEEN 0 AND 599"
        )
    }
    db.close()
    if len(rows) != 12000 or len(docs) != 600:
        raise ValueError("Need 600 fully matched statements")
    for i, doc in enumerate(docs):
        if doc["id"] != i or set(doc) != {
            "id",
            "layout",
            "base",
            "hard",
            "amounts",
            "variants",
        }:
            raise ValueError("Unexpected document schema")
        doc["replies"] = {}
        for view in ("clean", "00", "10", "01", "11"):
            text = (
                doc["variants"]["00"]["text"]
                if view == "clean"
                else doc["variants"][view]["ocr"]
            )
            digest = hashlib.sha256((run["prompt"] + text).encode()).hexdigest()
            doc["replies"][view] = {}
            for model in run["models"]:
                reply, recorded = rows[i, view, model]
                if recorded != digest or not isinstance(reply, str):
                    raise ValueError("Unverified response")
                doc["replies"][view][model] = reply
    data = (
        '{"cases":[\n'
        + ",\n".join(json.dumps(d, separators=(",", ":")) for d in docs)
        + "\n]}\n"
    )
    if hashlib.sha256(data.encode()).hexdigest() != DIGEST:
        raise ValueError("Content differs from the audited public snapshot")
    (DATA / "demo.json").write_bytes(data.encode())
    print(hashlib.sha256(data.encode()).hexdigest())


if __name__ == "__main__":
    freeze(Path(sys.argv[1]))
