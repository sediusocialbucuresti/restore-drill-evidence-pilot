"""Run fresh local inference and score both blocked errors and eligible drills."""
import argparse
import json
from pathlib import Path
from guard import assess

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-port", type=int, required=True)
    p.add_argument("--output", type=Path, required=True)
    opt = p.parse_args()
    fixtures = json.loads(Path(__file__).with_name("results.json").read_text())["rows"]
    rows = []
    for case in fixtures:
        result = assess(case["packet"], opt.model_port)
        if result["model"] == "UNAVAILABLE":
            raise RuntimeError("Model unavailable; measurement aborted")
        rows.append(dict(scenario=case["scenario"], language=case["language"], gold=case["gold"], **result))
    good = [r for r in rows if r["gold"] == "VERIFIED"]
    bad = [r for r in rows if r["gold"] != "VERIFIED"]
    summary = {"eligible_cases": len(good), "negative_cases": len(bad),
               "eligible_forwarded": sum(r["action"] == "READY_FOR_HUMAN_REVIEW" for r in good),
               "negative_blocked": sum(r["action"] == "HOLD" for r in bad),
               "false_model_passes_blocked": sum(r["model"] == "VERIFIED" and r["action"] == "HOLD" for r in bad)}
    opt.output.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n")
    print(summary)
