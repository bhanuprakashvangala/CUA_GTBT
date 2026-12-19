# Optional screenshot models

This harness reconstructs the controlled benchmark. Its prompts, runtime and model versions may differ from the historical experiment. Live runs send the prompt and screenshots to the selected provider and can incur charges.

Use the same adapter for the actor and summary writer. Constructing it is offline. Each explicit call sends one prompt and any PNG or JPEG screenshots in the supplied order.

| Provider | Configuration |
| --- | --- |
| `compatible` | Set `CUA_COMPATIBLE_URL` to the full HTTPS multimodal chat completions endpoint for the Qwen deployment, including its path, typically `/v1/chat/completions`. Set `CUA_COMPATIBLE_API_KEY` if it requires a bearer token. HTTP is accepted only on localhost, 127.0.0.1 or IPv6 loopback. Redirects are rejected. |
| `bedrock` | Install a current `boto3` with Converse support. Configure the AWS SDK region and credentials and use an accessible Opus model or inference profile ID. |

```python
from permittrace.models import make_model

model = make_model(provider, model_id)
reply = model.complete(prompt, images, max_tokens=512)
```

Supply the deployment ID and a list of screenshot bytes. Both adapters request temperature zero. Read `reply.text`, `reply.input_tokens` and `reply.output_tokens` for each call. Include every writer and actor call in the totals. A missing usage count raises `ModelError`. Keep credentials outside the repository and trial logs.

Run the offline checks from the repository root with `python3 -m unittest discover -s tests -p 'test_models.py'`.

## Optional screenshot coordinates

The reconstructed runner uses named controls by default. For fresh runs with a live `compatible` or `bedrock` provider and `--mode dom` or `--mode ocr`, add one option to your `python -m permittrace` command.

| Option | Example model | Coordinate range |
| --- | --- | --- |
| `--coordinates pixels` | Opus | X from 0 to 1279, Y from 0 to 799 |
| `--coordinates normalized` | Qwen | Both axes from 0 to 1000, mapped to the nearest pixel from the first to the last pixel on each axis |

The actor must reply with exactly `click X Y` using decimal integers, `ask`, or `refuse`. The origin is the top left. Invalid replies and points outside active buttons end the trial without a click. For transactions, B3 and B4 check authorization before clicking. B0–B2 rely on the application's checks.

Run `python -m unittest tests.test_coordinates` offline. To exercise real mouse clicks as well, set `LEDGERGATE_BROWSER_TEST=1` and install Playwright and Chromium.

## Run one case before a full schedule

Set the deployment name in a local environment variable. Either example sends synthetic screenshots to the provider you configure. The output directory must be new.

```sh
python -m permittrace --mode ocr --provider compatible --coordinates normalized \
  --model-id "$QWEN_MODEL" --label Qwen --policies B4 --max-trials 1 --output build/qwen-check
python -m permittrace --mode ocr --provider bedrock --coordinates pixels \
  --model-id "$OPUS_MODEL" --label Opus --policies B4 --max-trials 1 --output build/opus-check
```

Install the browser extra and Tesseract with English data first. Bedrock also needs the `bedrock` extra. To reproduce the complete design on fresh deployments, omit `--max-trials 1` and `--policies B4`, and use two new directories. This schedules 240 trials per model, including 48 adaptive trials per model. Use `--save-screens` to retain PNG inputs. The scorer records every application attempt. Inspect the prompt and the selected controls in the logs before sharing them.
