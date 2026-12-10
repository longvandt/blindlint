# Math notation checks

The notation checks (NOT…) read LaTeX, since a PDF keeps no math structure; for a PDF only NOT003 and NOT004 run,
from explicit sentences such as "let d denote the dimension".

- **Input**: the main file or project folder. `\input`, `\include`, `\subfile` and `\import` are followed in
  reading order, and your macros (`\newcommand{\vx}{\bm{x}}`, also from a local `.sty` or ICLR's
  `math_commands.tex`) are expanded first. A 1 MB, 10-chapter PhD thesis takes under three seconds.
- **Defined by** sentences such as "let $x$ denote the input", "where $\eta$ is the learning rate", "we denote the
  loss by $L$", "the learning rate $\eta$", "$x \in \mathbb{R}^d$", `x := …`, a display equation `L = …`, a row of a
  notation table, or `\nomenclature{$x$}{…}`. A definition right after an equation ("…, where $x$ is …") is on time.
- **Not counted as uses**: index letters (`x_i`), symbols bound in the same formula (`\sum_i`, `\max_\theta`,
  `\forall x`, `dx`), `$k$-means`-style names and upright labels (`\mathrm{s}`).

```bash
blindlint notation thesis/ --format latex -o notation.tex   # a longtable to \input into your thesis
blindlint notation paper/ --format markdown --all          # also list symbols nobody defines
blindlint notation paper/ --sort appearance --format csv   # in reading order, for a spreadsheet
```

The table groups symbols as Latin, Greek, bold, calligraphic and blackboard, with each meaning cut from the
sentence that introduces it (a phrase from your text, not a summary, so read it before use). In the web UI, drop a
`.zip` of your LaTeX project to get the checks and the table.
