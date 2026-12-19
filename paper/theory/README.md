# Finite checks for the analytical claims

Run from the repository root with Python 3.9 or newer. Only the standard
library is required. The commands print to the terminal. Use Python's
`-B` option to suppress the interpreter's bytecode cache as well.

```sh
python -m paper.theory.check
python -B -m unittest discover -s tests -p 'test_theory.py' -v
```

These examples use synthetic inputs. They require no browser, API keys,
trial logs, or network access. The counts illustrate the paper's assumptions.
They do not measure an agent or establish the accuracy of an extractor.

## Choosing an action

At each step, choose a nonempty subset of the observation techniques and one
action. For the joint bound, also choose any subset of the context techniques.
With three observation techniques, five actions, and three context techniques,
the respective upper bounds are 35 and 280 choices per step. At seven steps
this gives at most 64,339,296,875 execution sequences. A separate count of 64
describes which of the six preceding screens could be kept at the last step.
Restrictions imposed by a particular application may reduce these counts.

## Retaining permissions

For a fixed set of retained recipients, `retention` enumerates all permission
lists and target indices, weighting each pair equally. The retained set is
independent of the values and the target. Even conditional on authorization,
each target is equally likely. Each input to the gate consists of the retained
records and the requested index. If any list consistent with that input forbids
the action, granting permission would violate the safety requirement.

| Case with three of ten records kept | Authorized completions out of 5,120 | Reads over 10,240 requests |
| --- | ---: | ---: |
| Withhold if permission is unknown | 1,536 | 0 |
| Read the missing target's record | 5,120 | 7,168 |

The first strategy attains the upper bound `B/N`. The second allows a return
visit and assumes an accurate source, a static list, and enough time to read
it. A read counts one lookup, with no assumed model-call or token price.
The tests check every fixed subset for one through six targets and illustrate
why the bound can fail for a nonuniform target distribution.

## Counting input tokens

The function `tokens` counts one current screen per step and charges each
additional presentation separately. At seven steps, in units of one screen,
full history costs 28, a three-screen window costs 18, B3 costs 25, and B4
with one cached retrieval costs 15. B3 and B4 each include one model-based
extraction per screen. A local extractor removes that charge. Text common
to all methods is omitted. Supply any additional text as an episode total
in `extra3` or `extra4`.

A return visit adds a step. Showing an old cached image in the current
request adds one image to that call. The formulas compare equal horizons.
Linear total cost requires bounded total model input at every step, including
history, instructions, and auxiliary inputs.

## Offline selection

Each knapsack item becomes one observation with the same cost and a distinct
fact weighted by its value. The tests compare exhaustive weighted coverage
against an independent dynamic program for every budget on 729 three-item
instances. A separate overlapping example checks that a repeated fact earns
credit only once. These checks exercise the construction used in the proof.
They give no optimality guarantee for the online greedy policy.
