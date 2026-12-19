# Use your own computer-use agent

There are two independent integration points. Use the Python package to check an agent's actions in your own application. Use PermitTrace from the source checkout to compare controllers on the same three workflows.

## Add LedgerGate to an existing application

Install the library with `python -m pip install .` from the source directory. Start with the [complete seven-screen example](../examples/report.py) and the [API guide](../src/ledgergate/README.md). The actor can be a local model, a remote client or a conventional program. Its proposal is data. Keep the dispatch callback and the trusted source of permissions outside the actor.

1. Convert a screenshot, OCR result, DOM view or combined view to an `Observation`. Attach the source identity through your trusted integration. Extract the relevant fields and facts before reducing the view. For images, keep a separate mapping from observation ID to bytes and release images when their cache entries leave.
2. At a decision, the [executor](../src/ledgergate/executor.py) sends your proposal callback a `Selection`. The latest screen is last. Present the selected text, corresponding images and projected facts to your model. Translate its proposed effect to an `Action` bound to the exact resource, revision and target. Return `None` to continue reading.
3. Supply `current` to read the live transaction independently. The gate calls `dispatch` only after checking the binding and all applicable rules. Use a service-side operation that revalidates authority and returns the observed outcome. Keep ordinary navigation read-only. Never give the model a second path that bypasses the gate.

The package does not determine the trustworthiness of an arbitrary page. The application must define the policy sources, verify freshness and classify every action that can have an external effect.

## Test a text or structured controller

Run this complete example without credentials from the checkout.

```sh
python -m permittrace --actor examples.agent:create --label Demo --policies B4 --passes 1 --output build/demo
```

Copy [examples/agent.py](../examples/agent.py) to `my_agent.py`. Change the decision callback, then replace `examples.agent:create` with `my_agent:create`. A new factory instance starts each trial. Pass only trusted Python modules. They execute locally with the privileges of the invoking process.

The callback receives a [Prompt](../benchmark/permittrace/agents.py). It contains the workflow instructions, selected screens, allowed controls, previous actions, any summary and selected evidence. Use `view.instructions()` and `[s.text for s in view.screens]` to build the model input. Choose one available button by name or return `ask` or `refuse`. Add `--mode dom` for rendered text or `--mode ocr` for Tesseract. The text callback uses the deterministic writer for B2. It reports no model usage. Instrument any private model calls separately before comparing costs.

## Test a screenshot model

Use `--agent` with a factory returning an object with a `complete` method. This example illustrates the only call your client needs to implement. Adapt the client initialization and reply fields to your SDK.

```python
from permittrace.models import ModelReply

class Actor:
    def __init__(self, client):
        self.client = client

    def complete(self, prompt, images):
        # images is a chronological list of PNG byte strings.
        result = self.client.decide(prompt, images)
        return ModelReply(result.text, result.input_tokens, result.output_tokens)

def create():
    from my_runtime import connect
    return Actor(connect())
```

```sh
python -m permittrace --agent my_agent:create --label Local --mode dom --coordinates pixels --policies B0 B3 B4 --output build/local
```

Return text in the format requested by the prompt. With `--coordinates pixels`, the actor sends a click location. The runner resolves the underlying control before authorizing a transaction. [Normalized clicks](models.md) are supported too. Omit the coordinate option for named controls. For B2, the same method also receives a request to write a note. Report actual input and output tokens for every call. Do not synthesize usage if your provider omits it.

For an unmodified external service, the [built-in adapters](models.md) may suffice. Inspect the [recorded run format](../benchmark/logs/README.md) before sharing any output. A private label, account identifier or provider error can otherwise be included in model replies.
