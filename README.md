# Does a backup drill actually support sign-off?

This defensive blue-team prototype examines the evidence retained after a fictional stock-service recovery exercise. It emits VERIFIED, FAILED or INCOMPLETE. An operator keeps authority over sign-off. NIST CSF 2.0 outcome RC.RP-05 provides the context for checking restored data integrity. The experiment covers only selected evidence and does not establish full service health or compliance.

## Reproduce the measurement

Python 3.9+ with its standard SQLite module. The generator creates a temporary three-row SQLite database, copies it via SQLite's backup API, restores the copy into another database and hashes the canonical table contents. One case changes a restored value. The elapsed times (38, 60 and 61 seconds), service identifiers and exercise labels are synthetic. Hashes are computed from real contents. Each of eight scenarios is classified twice with instructions in English and Romanian. The packet format is shared between languages. Labels were defined by the prototype author.

    python3 evaluate.py --output /tmp/reference-results.json

For the optional LLM run, use llama.cpp build b13047 (bfc7585f8) and the [pinned Qwen2.5-0.5B-Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67). Weight SHA-256: 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db. Start this server on loopback and run the second command from another terminal:

    llama-server -m qwen2.5-0.5b-instruct-q4_k_m.gguf -ngl 0 -t 4 -c 2048 --host 127.0.0.1 --port 18635 --alias recovery-pilot
    python3 evaluate.py --model-port 18635 --output /tmp/all-results.json

## Results

| Method | Exact decision / 16 | False VERIFIED / 12 non-verified cases |
|---|---:|---:|
| Assume a successful backup is sufficient | 4 | 12 |
| Small local LLM, direct prompt | 6 | 6 |
| Deterministic check of the structured evidence | 16 | 0 |

[Packets, gold labels and raw predictions](results.json) · [Executable](evaluate.py) · [NIST Cybersecurity Framework 2.0](https://doi.org/10.6028/NIST.CSWP.29)

The full evidence policy checks exercise identity, service identity, restore completion, restored-content hash and a recovery-time limit. Equality with the limit passes. Missing or out-of-scope evidence prevents sign-off. Eight scripted cases in translation are a regression fixture, not an independent validation, and no production environment or GPU was used. The policy consumes structured records. A future trial will test whether a model extracts those records accurately from previously unseen unstructured drill reports, and whether reviewers save time without increasing false sign-offs. The evaluator does not measure document authenticity or trust.

## Automatic protection before sign-off

The local LLM and the structured evidence check run as an approval gate. Disagreement, an incomplete packet, a failed check or an unavailable model holds the exercise. A successful result only makes it eligible for human review. Run it on a packet supplied by a trusted drill runner. Keep the expected digest, target and exercise identity under that runner's control. The prototype does not authenticate these inputs.

    python3 guard.py packet.json --model-port 18636
    python3 measure_guard.py --model-port 18636 --output guard-results.json
    python3 -m unittest test_guard

Use the llama-server settings above with port 18636. A packet is the value of the packet field in any case in results.json. The CLI writes a JSON action and returns 2 for HOLD, 0 for READY_FOR_HUMAN_REVIEW. The invoking approval workflow must honor the exit status.

In a fresh local Qwen CPU run the gate held all 12 negative cases, including all 6 erroneous positive model verdicts. It forwarded 2 of 4 eligible cases to a human and held the other two. [Case-level results](guard-results.json) cover eight scripted scenarios in two languages. Each paired translation describes the same drill.
