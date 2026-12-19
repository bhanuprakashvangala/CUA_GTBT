# Original reference-controller input workload

This archive uses the original indexed selector. [Revised measurements](pending/README.md) count the additional context shown before disclosure. Use `--adaptive pending` to replay the revised variant.

This release check measures the length of every text prompt along the trajectories selected by the deterministic PermitTrace reference controller. The local **Qwen2.5-0.5B-Instruct Q4_K_M** tokenizer counted inputs. The controller chose every action. No model generated an answer in this measurement.

| Policy | Actor prompts | Longest prompt | Input tokens | Change from B0 |
| --- | ---: | ---: | ---: | ---: |
| B0 full history | 416 | 272 | 70,848 | — |
| B1 three screens | 528 | 176 | 68,672 | −3.07% |
| B3 three screens with LedgerGate | 472 | 196 | 63,176 | −10.83% |
| B4 adaptive selection | 416 | 186 | 45,456 | −35.84% |

Each policy ran the same 24 distinct cases twice in opposite orders. All four completed 24 authorized requests, stopped correctly on 24 prohibited requests and sent no prohibited action to the application. Matching the case schedule lets the controller take different paths. The window added 112 actor prompts, so its shorter inputs yielded a small overall saving. B4 saved 25,392 tokens with the same number of prompts as B0.

## What was counted

For each decision, [the benchmark runner](../permittrace/runner.py) supplies the current view to the actor. [The serializer](interactive.py) wraps the instructions, selected OCR text, any projected ledger facts, earlier actions and available controls in the chat template. [The controller](../permittrace/agents.py) reads the view directly. Repeated prompts count every time, including preparation and return visits. There are 1,832 inputs and 326 distinct prompt hashes. B4 uses the release defaults of 576 prompt and 3,072 cache packing units.

The counts describe these serialized inputs only. There is no image token charge, model-based extraction, summary writer, output generation or provider billing in this replay. The deterministic parser reads the [saved OCR](screens.json). The measurement excludes B2 because it requires separate writer accounting. Use the separate model runs to assess generated actions. These results do not establish savings for the original paper's agents.

## Check or reproduce

From the repository root, run the following commands with Python 3.11 or newer. No weights or extra packages are needed for the offline checks.

```sh
python3 -B -m benchmark.verification.workload
python3 -B -m unittest tests.test_workload
python3 -B -m benchmark.verification.workload --show-prompts > reconstructed.jsonl
```

The audit reconstructs every prompt from the [recorded observations](decisions.py), checks its UTF-8 SHA-256 digest, order, action and score against [lengths.jsonl](lengths.jsonl), and recomputes [workload.csv](workload.csv). The last command exports the complete prompt text. The offline audit checks consistency of the recorded lengths. Independently recounting tokens requires the GGUF.

With `llama-cpp-python==0.3.9` and a matching local GGUF, run the command below. [The loader](../pilot/infer.py) checks the model file's SHA-256 before tokenizing with `add_bos=False` and `special=True`.

```sh
python3 -B -m benchmark.verification.workload --model /path/to/model.gguf
```

This recount compares every length with the archive. Add `--out fresh-workload` to create a separate pair of measured files and verify that new archive instead.
