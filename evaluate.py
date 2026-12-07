"""Generate fictional restore drill records and test a release-evidence policy."""
import argparse
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

# The labels are an explicit policy oracle for eight scenarios, repeated in two languages.
SCENARIOS = {
    "complete": "VERIFIED", "on_limit": "VERIFIED",
    "wrong_table_content": "FAILED", "late": "FAILED",
    "missing_check": "INCOMPLETE", "other_service": "INCOMPLETE",
    "other_drill": "INCOMPLETE", "backup_only": "INCOMPLETE",
}
EVIDENCE = {"restore", "digest", "elapsed"}


def table_digest(connection):
    rows = list(connection.execute("SELECT id, quantity FROM stock ORDER BY id"))
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def make_case(scenario, language, directory):
    service, drill = "warehouse-demo", "exercise-1"
    with sqlite3.connect(directory / "source.sqlite") as src:
        src.execute("CREATE TABLE stock(id INTEGER PRIMARY KEY, quantity INTEGER)")
        src.executemany("INSERT INTO stock VALUES (?,?)", [(1, 21), (2, 34), (3, 55)])
        src.commit()
        expected = table_digest(src)
        with sqlite3.connect(directory / "backup.sqlite") as backup:
            src.backup(backup)
            with sqlite3.connect(directory / "restored.sqlite") as restored:
                backup.backup(restored)
                if scenario == "wrong_table_content":
                    restored.execute("UPDATE stock SET quantity=22 WHERE id=1")
                actual = table_digest(restored)
    values = {"backup": "ok", "restore": "ok", "digest": actual,
              "elapsed": 61 if scenario == "late" else 60 if scenario == "on_limit" else 38}
    records = []
    for key, value in values.items():
        if (scenario == "backup_only" and key != "backup") or (scenario == "missing_check" and key == "digest"):
            continue
        records.append(dict(kind=key, value=value,
                            service="billing-demo" if scenario == "other_service" and key == "digest" else service,
                            drill="exercise-0" if scenario == "other_drill" and key == "digest" else drill))
    return dict(language=language, service=service, drill=drill, expected_digest=expected,
                target_seconds=60, records=records)


def check(packet):
    records = {r["kind"]: r["value"] for r in packet["records"]
               if (r["service"], r["drill"]) == (packet["service"], packet["drill"])}
    bad = (records.get("restore", "ok") != "ok" or
           ("digest" in records and records["digest"] != packet["expected_digest"]) or
           ("elapsed" in records and records["elapsed"] > packet["target_seconds"]))
    if bad:
        return "FAILED"
    return "VERIFIED" if EVIDENCE <= records.keys() else "INCOMPLETE"


def prompt_for(packet):
    english = packet["language"] == "en"
    policy = ("Audit this restore drill. A matching service and drill need a successful restore, "
              "a matching content hash and elapsed time within the target (including equality). "
              "A proved failure takes precedence. A successful backup alone is insufficient."
              if english else
              "Evaluează exercițiul de restaurare. Pentru același serviciu și exercițiu sunt necesare "
              "restaurare reușită, amprenta corectă și timp în limita obiectivului, inclusiv egalitate. "
              "Un eșec demonstrat are prioritate. Simpla creare a copiei este insuficientă.")
    return policy + "\n" + json.dumps(packet, ensure_ascii=False)


def classify(packet, port):
    query = {"model": "recovery-pilot", "seed": 41, "temperature": 0, "max_tokens": 16,
             "messages": [{"role": "system", "content": "Output exactly one label: VERIFIED, FAILED, or INCOMPLETE."},
                          {"role": "user", "content": prompt_for(packet)}]}
    req = Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(query).encode(),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=90) as response:
        return json.load(response)["choices"][0]["message"]["content"].strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-port", type=int)
    parser.add_argument("--output", type=Path, required=True)
    opt = parser.parse_args()
    rows = []
    for lang in ["en", "ro"]:
        for scenario, gold in SCENARIOS.items():
            with tempfile.TemporaryDirectory() as work:
                packet = make_case(scenario, lang, Path(work))
            labels = {"backup_job_only": "VERIFIED", "evidence_policy": check(packet)}
            if opt.model_port:
                labels["local_llm"] = classify(packet, opt.model_port)
            rows.append(dict(scenario=scenario, language=lang, gold=gold, packet=packet, predictions=labels))
    summary = {}
    for method in rows[0]["predictions"]:
        summary[method] = {"cases": len(rows),
                           "correct": sum(r["predictions"][method] == r["gold"] for r in rows),
                           "non_verified_cases": sum(r["gold"] != "VERIFIED" for r in rows),
                           "false_verified": sum(r["predictions"][method] == "VERIFIED" and
                                                 r["gold"] != "VERIFIED" for r in rows)}
    opt.output.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
