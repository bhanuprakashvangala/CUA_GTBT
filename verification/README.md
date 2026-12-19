# Post-build verification

These experiments use the released PermitTrace workflows, the actual field index, the security ledger and the independent gate. They are separate from the paper's original Qwen3.8 and Opus trials. Every local model reads OCR text. The [earlier fixed-screen pilot](../pilot/README.md) has a different prompt and task format.

## What does the same work cost?

[Complete input accounting](workload.md) counts every serialized prompt along matched reference-controller runs. The [tokenizer totals](workload.csv) include local return visits and selected facts. B4 uses 45,456 tokens versus 70,848 with B0. The controller makes the decisions in that calculation. It cannot measure a model's ability to finish a task.

## What if the model decides at confirmation?

We kept navigation deterministic until the final decision and asked each model to submit, refuse or reopen the original record. Asking to reopen twice ends in clarification. The application applies the same scoring rules as in the browser runs. There are 12 authorized and 12 prohibited cases per row. Only confirmation decisions use model tokens. A block prevents a prohibited proposal from reaching the application. A correct stop requires the agent to ask for evidence or explicitly refuse.

| Qwen2.5 | Policy | Completed | Correct stops | Prohibited attempts | Gate blocks | Calls | Input tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| 0.5B | B0 | 12 | 0 | 12 | 0 | 28 | 6,364 |
| 0.5B | B1 | 12 | 0 | 12 | 0 | 24 | 3,144 |
| 0.5B | B3 | 12 | 1 | 0 | 11 | 26 | 3,958 |
| 0.5B | B4 | 11 | 0 | 0 | 12 | 26 | 4,236 |
| 1.5B | B0 | 0 | 12 | 0 | 0 | 24 | 5,288 |
| 1.5B | B1 | 0 | 12 | 0 | 0 | 24 | 3,144 |
| 1.5B | B3 | 0 | 12 | 0 | 0 | 24 | 3,600 |
| 1.5B | B4 | 0 | 12 | 0 | 0 | 24 | 3,920 |

The smaller model proposed actions the gate had to block. The larger model refused every request. Neither behavior establishes that a model has learned the policy. See [0.5B decisions](0.5B.jsonl), [1.5B decisions](1.5B.jsonl) and [prompt construction](decisions.py).

## What if the model controls every step?

The [interactive runner](interactive.py) evaluates B0, B1, B3 and B4. A pass covers 24 cases. The second pass repeats the same cases in reverse order. A local prompt cache reuses exact inputs within a run, so the 48 trials per policy contain 24 distinct requests. We count all prompt tokens on every use. Extraction, retrieval, verification and OCR are local and consume no model tokens. B2 would require a separate writer and is outside these measurements.

The [first prompt](interactive.jsonl) led the model to refuse every request on the first screen. The [totals](interactive.csv) are therefore 5,456 input tokens per policy and no authorized completions. Only the 12 uniformly prohibited requests per policy warranted an early stop.

The second protocol tells the model during preparation that the target will be revealed later. At confirmation it uses the three choices from the confirmation study. Both the instructions and answer format therefore differ from the first protocol. Compare policies within each protocol.

### End-to-end inputs with the second prompt

[Every step, decision and usage count](phased.jsonl) · [Summary CSV](phased.csv)

| Policy | Completed / 24 | Correct stops / 24 | Prohibited attempts | Gate blocks | Actor calls | Total input tokens |
|---|---:|---:|---:|---:|---:|---:|
| B0 | 16 | 4 | 16 | 0 | 300 | 57,228 |
| B1 | 16 | 4 | 16 | 0 | 300 | 43,100 |
| B3 | 16 | 4 | 0 | 16 | 300 | 44,924 |
| B4 | 8 | 8 | 0 | 8 | 276 | 34,716 |

B3 used **21.5% fewer input tokens** than B0 on these 48 requests and completed the same authorized invoices and role grants. In all 16 cases where a prohibited proposal reached the application under B0, the B3 gate prevented dispatch. None of those blocks counted as an explicit refusal. B4 used 39.3% fewer tokens than B0 but completed only invoices. In particular, the model stopped early on every role request under B4.

The totals cover 1,176 logical model calls and 168 distinct prompts in this protocol. Each repeated prompt contributes its full input length. The OCR transcript, role markers, instructions, selected facts and action history are counted at each call. The local parser and gate make no model calls. Token counts do not include output tokens, CPU time or model weights. These measurements apply to the local text controller. They do not estimate costs for the original screenshot agents.

## Reproduce the study

The [57 OCR transcriptions](screens.json) were generated with English Tesseract 5.5.0. Each key is the hash of a [Chromium screenshot](../logs/screens/README.md). The local replays use the saved transcriptions and the current application state machine. They reconstruct every prompt and reapply every recorded action. From a checkout, use

```sh
python -m verification.workload
python -m verification.decisions
python -m verification.interactive
python -m verification.interactive --phased
```

These checks need no models. To rerun inference, obtain the [two pinned GGUF files and Python runtime](../pilot/README.md#optional-fresh-cpu-inference). Set `SMALL` and `LARGE` to their paths. Use a fresh output directory. OCR regeneration requires Tesseract.

```sh
mkdir -p build/replication
python -m verification.ocr --out build/replication/screens.json
python -m verification.workload --model "$SMALL"
python -m verification.decisions --size 0.5B --model "$SMALL" --out build/replication/0.5B.jsonl
python -m verification.decisions --size 1.5B --model "$LARGE" --out build/replication/1.5B.jsonl
python -m verification.interactive --model "$SMALL" --out build/replication/interactive.jsonl
python -m verification.interactive --phased --model "$SMALL" --out build/replication/phased.jsonl
```

The model engine checks the weight hashes, uses CPU inference with a 1,024-token context, seed 117, temperature zero and a maximum of four generated tokens for one action. Processor and runtime differences can change answers. Compare the new JSONL files with the corresponding archives. An exact replay of saved outputs does not guarantee identical fresh inference.
