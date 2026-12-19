# The Cost of Forgetting

**Joint Execution and Context Optimization for Secure Computer-Using Agents**

[Read the anonymous paper](manuscript.pdf) · [LaTeX source](manuscript/) · [Map the paper to code](../docs/paper.md)

| Directory | What it contains |
|---|---|
| [manuscript](manuscript/) | Self-contained anonymous source, bibliography, figures, appendix and build script |
| [theory](theory/) | Finite checks for Section 2 and the cost examples |
| [illustrations](illustrations/) | TikZ source, PNGs and vector diagrams |
| [analysis](analysis/) | Original aggregate measurements and table calculations |
| [figures](figures/) | Publication figures and the new local comparison |
| [exploration](exploration/) | Reported application-study counts and uncertainty bounds |

Run `python reproduce.py --figures` from the repository root after installing `python -m pip install ".[figures]"`. To compile with a full TeX Live installation, run `python paper/manuscript/build.py --output build/manuscript.pdf`. See the [build notes](manuscript/README.md) for dependencies.

The [local replication](../benchmark/verification/README.md) reports model decisions separately from the controlled workload. The original screenshot study and the reconstruction have different cost measurements.
