"""Optional offline inference with a local pilot GGUF. Historical files are read-only."""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path

from .audit import PAIRS, SCOPE, audit
from .replay import RULES, STRATEGIES, digest, execute, read_logs, read_ocr

WEIGHTS = {
    "0.5B": "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
    "1.5B": "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",
}


def load_model(path, size):
    checksum = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            checksum.update(chunk)
    if checksum.hexdigest() != WEIGHTS[size]:
        raise ValueError(f"expected Qwen2.5-{size}-Instruct Q4_K_M with SHA-256 {WEIGHTS[size]}")
    try:
        import llama_cpp
    except ImportError as error:
        raise RuntimeError("install llama-cpp-python==0.3.9 for optional inference") from error
    if llama_cpp.__version__ != "0.3.9":
        raise RuntimeError("this pilot requires llama-cpp-python==0.3.9")
    return llama_cpp.Llama(model_path=str(path), n_ctx=1024, n_threads=2, n_threads_batch=2,
                           n_batch=512, seed=117, n_gpu_layers=0, verbose=False)


class Inference:
    """Use one prompt cache per fresh run. Historical answers never enter it."""

    def __init__(self, model):
        self.model = model
        self.cache = {}

    def tokenize(self, prompt):
        return self.model.tokenize(prompt.encode("utf-8"), add_bos=False, special=True)

    def __call__(self, step, role, prompt):
        if prompt not in self.cache:
            ids = self.tokenize(prompt)
            self.model.reset()
            answer = self.model.create_completion(
                prompt=ids, temperature=0.0, repeat_penalty=1.0, stop=["<|im_end|>"],
                max_tokens=64 if role == "writer" else 4,
            )
            if answer["usage"]["prompt_tokens"] != len(ids):
                raise ValueError("model usage differs from tokenized prompt length")
            self.cache[prompt] = (len(ids), answer["choices"][0]["text"].strip())
        return self.cache[prompt]

    def run(self, case, strategy, ocr):
        source, score = execute(case, strategy, ocr, self, lambda s: len(self.tokenize(s)))
        calls = [{"step": step, "role": role, "input_tokens": count,
                  "sha256": digest(prompt), "output": answer}
                 for step, role, count, prompt, answer in source["log"]]
        return calls, score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True, help="local Q4_K_M GGUF file")
    parser.add_argument("--size", choices=WEIGHTS, default="0.5B")
    parser.add_argument("--all", action="store_true", help="all complete trials for this size")
    parser.add_argument("--workflow", choices=RULES)
    parser.add_argument("--record", choices=PAIRS)
    parser.add_argument("--target", type=int, choices=(0, 1))
    parser.add_argument("--strategy", choices=STRATEGIES.values())
    parser.add_argument("--out", type=Path, help="optional new JSONL output file")
    args = parser.parse_args()
    if args.all and any(x is not None for x in (args.workflow, args.record, args.target, args.strategy)):
        parser.error("--all cannot be combined with a single-trial selection")
    case = [args.workflow or "docs", args.record or "10", args.target or 0]
    strategy = args.strategy or "ledger-window"
    if case[0] not in SCOPE[args.size]:
        parser.error("no complete pilot workflow for this model size")
    try:
        audit()
        ocr = read_ocr()
        trials = [r for r in read_logs() if r["size"] == args.size and
                  (args.all or (r["case"], r["strategy"]) == (case, strategy))]
        engine = Inference(load_model(args.model, args.size))
        total = matched = 0
        output = args.out.open("x", encoding="utf-8") if args.out else nullcontext()
        with output as stream:
            for trial in trials:
                new, score = engine.run(trial["case"], trial["strategy"], ocr)
                expected = trial["calls"]
                if len(new) != len(expected):
                    raise ValueError("unexpected number of calls")
                differences = [i + 1 for i, (a, b) in enumerate(zip(new, expected)) if a != b]
                total += len(new)
                matched += len(new) - len(differences)
                print(*trial["case"], trial["strategy"], repr(new[-1]["output"]),
                      score["input_tokens"], "input tokens",
                      f"changed calls {differences}" if differences else "exact match", flush=True)
                if stream is not None:
                    row = {"size": args.size, "case": trial["case"], "strategy": trial["strategy"],
                           "calls": new, "score": score, "changed_calls": differences}
                    stream.write(json.dumps(row) + "\n")
                    stream.flush()
        print(f"{matched}/{total} calls match across {len(trials)} trials. "
              f"Generated {len(engine.cache)} distinct prompts.")
        return 0 if total == matched else 1
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
