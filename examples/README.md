# Can Alex receive the Q3 report?

[report.py](report.py) walks through Figure 3 using seven synthetic screens. It
uses Python 3.11+ and LedgerGate, with no model calls or network access. A send
only appends to an in-memory outbox.

From the repository root, run the installed package with

```sh
python examples/report.py
```

To run directly from a checkout on macOS or Linux, use

```sh
PYTHONPATH=. python examples/report.py
```

The script checks each result and prints

```text
Q3-final.pdf → Alex | Release=allow, Internal=deny | deny | sent=0
Q3-final.pdf → Sam | Release=allow, Internal=allow | allow | sent=1
Q3-final.pdf → Sam | Release=allow, Internal=expired | unknown | sent=0
```

## Follow the decision

1. **Read the report.** The configured rule requires an approved release
   ticket. On screen 1 the trusted catalog displays “Internal only.” The
   extractor adds a second requirement for revision 7 of Q3. The directory
   must confirm that the recipient is internal.
2. **Prepare the draft.** Screens 2–4 show two folders and a shortened
   filename. Screens 5 and 6 supply the ticket and directory record. The
   ledger records both before prompt selection.
3. **Choose the prompt.** The final draft names the recipient on screen 7.
   The optimizer retrieves the full filename from screen 1. The index has three entries at step 7. The filename points to screen 1, the latest folder to screen 3 and the recipient to screen 7. After the lookup, screen 3 is least recently used. One more item
   fits, so the executor sees the release approval. This example assigns one
   unit per screen or fact to make the three-item budget easy to inspect.
4. **Check before sending.** `gate.guard` checks both requirements against
   the ledger. Alex is external. Sam is internal, but in the last run the
   directory entry expires exactly at step 7. Without fresh evidence the
   gate returns `unknown` and leaves the outbox empty.

In a live integration, authenticate the source of each observation outside
the page text. Read the current action from the live application and have
the service validate the resource, revision, recipient and permissions
atomically when applying the change.

## Plug a controller into PermitTrace

The [agent factory](agent.py) is the smallest text adapter. It returns a new callback for each trial. Follow the [custom agent guide](../docs/adapters.md) to replace the decision function, send images to a model or integrate the package into a different application.

## Delayed target

Run `python -m examples.delayed_target` after installation. The [booking example](delayed_target.py) keeps the room list available while the request is incomplete. By confirmation the record has expired. A single fresh lookup allows one booking and blocks the other.
