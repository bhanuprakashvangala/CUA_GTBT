# Anonymous manuscript

[Main document](main.tex) · [Section index](sections/README.md) · [Figures and tables](sections/figs/README.md) · [References](refs.bib)

The manuscript includes the full paper, bibliography and technical appendices. All LaTeX inputs and figures needed to build it are in this directory. The review copy identifies the supporting software by its directory names in the accompanying artifact.

## Build

From the repository root, run

```sh
python paper/manuscript/build.py --output paper/manuscript.pdf
```

From this directory, `python build.py` writes the same file one level up. The script uses a temporary directory for intermediate files, runs pdfLaTeX with shell escapes disabled, runs BibTeX, and resolves citations and cross-references. It checks the final log for unresolved references, duplicate destinations and overfull boxes. It only replaces the output PDF after the checks pass.

Use Python 3.11 or newer and a recent full TeX Live installation with `pdflatex` and `bibtex` on the command path. The build uses the Python standard library. The manuscript uses the article class, newtxtext, Helvetica, Courier, TikZ, fontawesome5, algorithm, algorithmic, natbib, plainnat and hyperref. The remaining package declarations are in [main.tex](main.tex). The tested environment used Python 3.12, pdfTeX 1.40.26 and BibTeX 0.99d.

For a TeX editor, select `main.tex` as the root document and run pdfLaTeX, BibTeX and three more pdfLaTeX passes.

## Reading the measurements

The [protocol](sections/4-method.tex) and [results](sections/results.tex) distinguish the original screenshot trials, the local workload with fixed actions and the model choosing its own actions from OCR text. Each comparison uses its own denominator. The [appendix](sections/appendix.tex) records the counting conventions, missing outcomes and limitations of the exploratory application study.

The build typesets the recorded results. It makes no model calls or browser requests. To revise a measurement, update the supporting records first, check the corresponding tables and claims in the manuscript, and rebuild the PDF. Keep the benchmark names, policy labels and measurement units consistent across the abstract, methods, results and appendices.
