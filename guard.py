"""Block restore sign-off until a human can review matching drill evidence."""
import argparse
import json
import math
import re
import sys
from pathlib import Path
from urllib.error import URLError

from evaluate import check, classify

DIGEST = re.compile(r"[0-9a-f]{64}")


def seconds(value):
    return (type(value) is int and value >= 0) or (type(value) is float and math.isfinite(value) and value >= 0)


def validate(packet):
    if not isinstance(packet, dict):
        raise ValueError("packet must be an object")
    for key in ("service", "drill"):
        if not isinstance(packet.get(key), str) or not packet[key].strip():
            raise ValueError("missing exercise identity")
    if packet.get("language") not in ("en", "ro"):
        raise ValueError("unsupported report language")
    if not DIGEST.fullmatch(str(packet.get("expected_digest", ""))) or not seconds(packet.get("target_seconds")):
        raise ValueError("invalid reference digest or time objective")
    if not isinstance(packet.get("records"), list):
        raise ValueError("missing evidence records")
    seen = set()
    for rec in packet["records"]:
        if not isinstance(rec, dict) or not all(isinstance(rec.get(k), str) and rec[k].strip()
                                                for k in ("kind", "service", "drill")):
            raise ValueError("invalid evidence record")
        if (rec["service"], rec["drill"]) != (packet["service"], packet["drill"]):
            continue
        key = rec["kind"]
        if key in seen:
            raise ValueError("ambiguous duplicate evidence: " + key)
        seen.add(key)
        value = rec.get("value")
        if key == "elapsed" and not seconds(value):
            raise ValueError("invalid exercise duration")
        if key == "digest" and not DIGEST.fullmatch(str(value)):
            raise ValueError("invalid restored-content digest")
        if key in ("backup", "restore") and value not in ("ok", "failed"):
            raise ValueError("invalid operation status")


def assess(packet, port, predict=classify):
    try:
        validate(packet)
        policy = check(packet)
    except ValueError as exc:
        return {"action": "HOLD", "reason": str(exc), "model": None, "policy": "INVALID"}
    try:
        model = predict(packet, port)
    except (OSError, URLError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        model = "UNAVAILABLE"
    if policy != "VERIFIED":
        action, reason = "HOLD", "Missing or failing restore evidence"
    elif model != "VERIFIED":
        action, reason = "HOLD", "Model disagreement or unavailable verdict"
    else:
        action, reason = "READY_FOR_HUMAN_REVIEW", "Policy and model agree on eligible evidence"
    return {"action": action, "reason": reason, "model": model, "policy": policy}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("--model-port", type=int, required=True)
    opt = parser.parse_args()
    try:
        packet = json.loads(opt.packet.read_text())
        result = assess(packet, opt.model_port)
    except (OSError, ValueError) as exc:
        result = {"action": "HOLD", "reason": str(exc)}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["action"] == "READY_FOR_HUMAN_REVIEW" else 2


if __name__ == "__main__":
    sys.exit(main())
