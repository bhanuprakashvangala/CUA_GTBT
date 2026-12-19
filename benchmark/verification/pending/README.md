# Revised reference workload

The actor here is a deterministic controller. The revised selector keeps the record available while the target is unknown if it fits. The [CSV](workload.csv) aggregates [all serialized prompt lengths](lengths.jsonl). B0, B1 and B3 remain controls. B4 uses 55,232 tokens over 416 prompts. The earlier indexed rule used 45,456 on this controller.

Replay with `python -m benchmark.verification.workload --adaptive pending`. Add `--model "$SMALL"` to retokenize the inputs with the pinned GGUF. Compare with the [original measurement](../workload.md) and the [model-driven runs](../comparison.csv).
