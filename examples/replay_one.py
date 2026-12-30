"""Exercise the external submission format using the archived Gemma responses."""

import json
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "data" / "demo.json"
for case in json.loads(path.read_bytes())["cases"]:
    for view, models in case["replies"].items():
        print(
            json.dumps({"id": case["id"], "view": view, "reply": models["gemma3:1b"]})
        )
