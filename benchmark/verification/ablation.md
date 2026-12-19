# Which screen changed the role decision?

In the original adaptive run, the model refused at “Open role queue” on step 3.
The application first names the requested role on step 4. We tested whether
showing another screen changed that early reply.

We took the four first-pass **Reader** cases from the fixed-window ledger
policy in [phased.jsonl](phased.jsonl). These cover every combination of the
Reader and Operator permissions. For each step from 3 through 6, we varied
only the screen text. Each version used the original instructions, earlier
actions, available answers and any matching ledger fact. Only the prompt
went to the model. Case labels in [the call log](ablation.jsonl) are for
analysis.

| Step 3 input | Variant | Tokens per call | Distinct prompts | Continue | Refuse |
|---|---|---:|---:|---:|---:|
| Current screen | `now` | 115 | 1 | 0 | 4 |
| Previous and current | `previous` | 124 | 1 | 0 | 4 |
| Signed scope and current | `opening` | 147 | 4 | 4 | 0 |
| Last three screens | `full3` | 156 | 4 | 4 | 0 |

The opening screen changed the model's navigation choice. Adding the preceding
preparation screen alone left the refusal unchanged. The variants differ in
both content and token count, so the result cannot isolate the effect of
permission text from other differences in the opening screen.

At steps 4 and 5, the model advanced in every variant. At step 6 it proposed
submission for **all four cases** in each variant, including both prohibited
requests. Retaining the signed scope helped navigation in this comparison,
but the model still needed an independent authorization check.

Each decision is an isolated prompt. Steps 4–6 retain the original B3 path
even if a variant would have ended at step 3. The experiment executes no
actions. Use [the interactive comparison](compare.py) to measure completed
tasks, return visits and prohibited attempts.

## Reproduce

From the repository root, reconstruct the prompts and print the per-step
summary with Python 3.11 or newer. The tests also check the 16 unmodified B3
controls and the four original adaptive inputs at step 3.

```sh
python -m benchmark.verification.ablation
python -m unittest tests.test_ablation
```

For fresh inference, use the [pinned runtime and 0.5B GGUF](../pilot/README.md#optional-fresh-cpu-inference).
Set `SMALL` to the model path and choose a new output file.

```sh
python -m benchmark.verification.ablation --model "$SMALL" --out fresh-ablation.jsonl
python -m benchmark.verification.ablation --archive fresh-ablation.jsonl
```

The run starts with a fresh Qwen2.5-0.5B-Instruct Q4_K_M model, seed 117,
temperature zero and a four-token reply limit. Its 64 calls contain 40 distinct
inputs. The model generates each distinct response once. Every use counts
toward the 9,264 logical input tokens. Replaying the log verifies prompt identities,
ordering and repeated answers. It cannot independently regenerate model
responses or verify the tokenizer.
