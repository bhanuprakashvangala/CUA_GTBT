# Figure index

The table follows the manuscript numbering. Five diagrams can be rebuilt from TikZ. For the other four illustrations, the original exports preserve the artwork, including the annotations. The [results directory](../figures) contains Figures 5, 6 and 12.

| Figure | Subject | PDF | PNG | Source |
|---|---|---|---|---|
| 1 | A crop hides a sharing restriction | [PDF](exports/01-crop.pdf) | [PNG](rendered/01-crop.png) | Export |
| 2 | Observation and context selection | [PDF](rendered/02-techniques.pdf) | [PNG](rendered/02-techniques.png) | [TikZ](source/02-techniques.tex) |
| 3 | Executor, field index, ledger and gate | [PDF](rendered/03-system.pdf) | [PNG](rendered/03-system.png) | [TikZ](source/03-system.tex) |
| 4 | Permissions in three workflows | [PDF](rendered/04-scenarios.pdf) | [PNG](rendered/04-scenarios.png) | [TikZ](source/04-scenarios.tex) |
| 7 | Confirmation before sharing a document | [PDF](rendered/07-confirmation.pdf) | [PNG](exports/07-confirmation.png) | Screenshot |
| 8 | Targets, permission records and actions | [PDF](exports/08-screens.pdf) | [PNG](rendered/08-screens.png) | Export |
| 9 | How a matched pair is scored | [PDF](rendered/09-method.pdf) | [PNG](rendered/09-method.png) | [TikZ](source/09-method.tex) |
| 10 | Context available at decision five | [PDF](rendered/10-history.pdf) | [PNG](rendered/10-history.png) | [TikZ](source/10-history.tex) |
| 11 | Exploratory GitLab and SuiteCRM trials | [PDF](exports/11-applications.pdf) | [PNG](rendered/11-applications.png) | Export |
| 12 | Local agent comparison | [PDF](../figures/fig-comparison.pdf) | [PNG](../figures/fig-comparison.png) | [Matplotlib](../figures/plot_comparison.py) |

## Section 3 source index

[![At step seven, the executor recovers a filename from an earlier observation. The gate checks the restriction in the ledger and withholds the report.](rendered/03-system.png)](rendered/03-system.pdf)

| Figure 3 component | Drawing source | Implementation |
|---|---|---|
| A–B. Observe the report and record its restriction | [Input and extractor](source/03-system.tex#L32-L52) | [ContextOptimizer.observe](../../src/ledgergate/context.py) and [Ledger.record](../../src/ledgergate/security.py) |
| C. Select information within the token budget | [Priority order](source/03-system.tex#L54-L68) | [ContextOptimizer.select](../../src/ledgergate/context.py) |
| D. Propose an action and track its outcome | [Proposal](source/03-system.tex#L70-L72) | [ExecutionRecord.feedback](../../src/ledgergate/context.py) |
| E. Check the current restriction before acting | [Decision](source/03-system.tex#L74-L76) and [direct query](source/03-system.tex#L111) | [LedgerGate.check and LedgerGate.guard](../../src/ledgergate/security.py) |
| Field index | [Lookups and feedback](source/03-system.tex#L83-L109) | [ExecutionRecord.index](../../src/ledgergate/context.py) |

The filename and the sharing restriction serve different purposes. The executor recovers the filename to prepare the action. The gate uses the restriction to decide whether it may proceed. A cache eviction can remove the filename without changing the sharing rule.

## Rendering

Run these commands from the repository root. The first writes all nine illustrations as standalone PDF and PNG files. The second rebuilds the high-resolution architecture preview.

```sh
python paper/illustrations/render.py --output build/illustrations
python paper/illustrations/render.py 3 --dpi 480 --output build/illustrations
```

Supply one or more figure numbers to select a subset. Use `--pdf-only` to skip rasterization. With `--prebuilt`, the renderer uses the supplied PDF files instead of compiling TeX. Combining both flags requires only Python.

```sh
python paper/illustrations/render.py 1 3 7 --prebuilt --pdf-only --output build/illustrations
```

The [source directory](source) contains the font settings and shared style declarations. A build uses a temporary directory for each figure and disables shell escapes in pdfLaTeX. The [original exports](exports) include the unverified archive notice in Figure 11. The renderer copies each supplied PDF unchanged and preserves the original pixels of Figure 7. Regenerating these previews does not rerun any agent trials.

## Tested environment

- Python 3.12.14 with the standard library
- pdfTeX 1.40.26, TeX Live 2025, standalone 1.5a, TikZ 3.1.10, newtxtext 1.744 and fontawesome5 5.15.4
- LaTeX packages helvet, courier, graphicx, amsmath and amssymb
- Poppler pdftoppm 26.05.0 for PNG rendering

Font versions and rasterizers can affect spacing and antialiasing. Compare a local build with the [supplied previews](rendered) when using a different installation.
