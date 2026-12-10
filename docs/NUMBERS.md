# Numbers that match your results

Experiments keep running while the paper is drafted: the table gets the new numbers and the abstract keeps the
old ones, or 0.9215 is typed as 92.1. blindlint checks each number against the result file it came from.

**1. Define two commands** in your preamble (`blindlint numbers latex` prints them). They change nothing in the
PDF:

```latex
\providecommand{\pfnum}[3][]{#3}
\providecommand{\pfresults}[2][]{}
```

**2. Point at your result files** and **mark the numbers** you print:

```latex
\pfresults{results/main.json}      % paths are relative to the main .tex file; folders work too
\pfresults{results/history.csv}

Our model reaches \pfnum[scale=100]{test.acc}{93.4}\% accuracy and an F1 of \pfnum{test.f1}{0.881}.
```

`\pfnum[options]{key}{value}` prints `value`. blindlint looks `key` up, multiplies by `scale` (`scale=100` when
the file stores 0.934 and the paper prints 93.4), rounds to the printed decimals, and compares: `93.4` must be
what 93.449 rounds to; `93.40` would ask for two decimals. Options: `scale=100` (or `percent`) and `tol=0.05` for
an extra absolute tolerance.

**3. Run the check** as usual; CI fails when the paper drifts from the results:

```text
$ blindlint check examples/numbers/main.tex
examples/numbers/main.tex
  error   NUM001  line 18            test.f1: the paper says 0.89, but results/main.json has 0.8812, which rounds to 0.88
  error   NUM001  line 21            test.acc: the paper says 93.6, but results/main.json has 0.93449 × 100 = 93.449, which rounds to 93.4
  warning NUM006  line 14            The abstract says 93.5%, but the paper reports 93.42 (which rounds to 93.4) and never 93.5%
  warning NUM004  line 21            test.acc is printed as 93.6 here but as 93.4 at main.tex line 18
  warning NUM003  line 30            roberta.acc: 92.1 cuts off 92.15 instead of rounding it to 92.2
  warning NUM005  line 31            Table has 2 number(s) not traced to a result file: 93.42, 88.12
```

(Snippets and hints trimmed. The project is in [`examples/numbers/`](../examples/numbers/).)

## Result files and keys

| File | Keys |
|---|---|
| JSON, e.g. `results.json` or W&B `wandb-summary.json` | nested objects become dotted keys: `{"test": {"acc": 0.93}}` → `results.test.acc`. Lists of objects with a `name`, `id`, `model`, `method` or `run` field are keyed by it: `results.baselines.bert.acc` |
| JSON Lines (`.jsonl`), one record per step | `loss` is the last value; `loss.max`, `loss.min`, `loss.first`, `loss.last` |
| CSV/TSV with a `step` or `epoch` column (W&B history export) | same as JSON Lines, per column: `history.val/acc.max` |
| TensorBoard "Download CSV" (`Wall time,Step,Value`) | the file name is the key: `run1`, `run1.max` |
| other CSV tables (W&B runs export, your own tables) | `<first column or Name>.<column>`: `runs.ours.acc` |
| two-column CSV `key,value` | the key as written |
| TensorBoard event files (`events.out.tfevents.*`), read without TensorFlow | each scalar tag: `seed1.eval/acc`, `seed1.eval/acc.max`; the prefix is the run folder |

Every file's keys start with its name (`results.json` → `results.`). The prefix can be left out when the rest is
unique: `\pfnum{test.acc}{…}` works if only one file has `test.acc`, and so does a unique ending such as
`bert.acc`. To see what blindlint reads:

```bash
blindlint numbers keys results/ --grep acc
```

Result files can also come from the command line (`--results runs/`) or the config file, which is handy in CI:

```toml
[numbers]
results = ["results/main.json", { path = "runs/", prefix = "runs" }]
tolerance = 0.0          # extra absolute tolerance on top of rounding
require_tables = false   # true: flag untraced table numbers even in a paper without \pfnum
```

In the web UI, drop the `.tex` file and add result files in the "Result files" field; `\pfresults` paths are
matched by file name.

## Without any setup

Two checks run on every paper, measured on the 59 papers of the [accuracy test](ACCURACY.md#anonymity-pages-and-notation):

- **NUM006** warns when the abstract has, say, 93.5 and the body (PDF or LaTeX) only 93.42. It ignores relative
  claims ("by 2.3 points", "4.7x faster") and numbers under three digits. It found 15 abstract numbers worth
  checking, matched all of them in the body and raised no warnings.
- **NUM007** warns when a LaTeX table column of two-decimal numbers has one with a single decimal, usually a dropped
  trailing zero or a number copied from another table; header rows and hyperparameter tables are skipped. It raised
  17 warnings in 10 of the 59 LaTeX sources; read by hand, each is a real mixed-precision value such as 48.8 in a
  column of 60.61, 54.51, 28.83.
