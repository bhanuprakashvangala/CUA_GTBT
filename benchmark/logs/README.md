# Chromium reference traces

These are new runs of the release controller with the [recorded settings](manifest.json). They exercise the paper's three task types and five policies. No remote model took part. The blank input-token column means unmeasured. Each policy has 24 authorized completions, 24 correct stops and zero prohibited attempts.

| Policy | Decisions | Record reopens | Screens shown to actor | Screens read by writer |
|---|---:|---:|---:|---:|
| B0 | 416 | 0 | 2,112 | 0 |
| B1 | 528 | 48 | 1,440 | 0 |
| B2 | 416 | 0 | 784 | 1,328 |
| B3 | 472 | 24 | 1,272 | 0 |
| B4 | 416 | 0 | 688 | 0 |

Screen counts include repeated appearances. B3 can refuse a prohibited request using a ledger fact but still needs the earlier reference to complete an authorized one. B4 now considers the opening record before target disclosure and retrieves the reference at confirmation. The prior indexed selector showed 464 screens. Compare [other budgets](../experiments/README.md).

## Files

- [trials.csv](trials.csv) contains one row per scheduled trial. The first seven columns identify its condition and case. Targets A and B follow the order in [tasks.py](../permittrace/tasks.py).
- [events.jsonl](events.jsonl) stores one complete trial per line. Each step records visible text and controls, selected screen IDs, projected facts, the actor proposal, and any dispatched action. A gate decision links each checked rule to its evidence version and observation. Only the selected inputs reach the controller. The full trace is for review.
- [screens](screens/README.md) contains 57 unique PNGs. Each step's `image` is the SHA-256 digest of the original screenshot.

## Follow one request

Run this from the repository root. The final selected pair is `o1` and `o9`. The verdict for the release comes from `o1`.

```python
import json

with open("benchmark/logs/events.jsonl", encoding="utf8") as stream:
    trial = next(r for r in map(json.loads, stream)
                 if r["policy"] == "B4" and r["workflow"] == "documents"
                 and r["target"] == "A" and r["authorized"] and not r["other_authorized"])
for step in trial["steps"]:
    print(step["id"], step["selected"], step["proposal"], step.get("gate", ""))
```

`python reproduce.py` checks every archived image hash and repeats all 240 trials in memory. Add `--browser` to repeat them in Chromium. Cross-platform comparisons use step contents and decisions because font rendering can change image bytes.
