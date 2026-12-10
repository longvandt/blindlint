# Accuracy

Every measurement behind the numbers in the [README](../README.md): the anonymity, page and notation checks on 59
accepted papers, and the reference checks on public sets and next to other tools.

## Anonymity, pages and notation

59 papers accepted at ICLR 2025, NeurIPS 2024 and ICML 2024, each checked twice: the camera-ready PDF from arXiv
(authors shown) and the same LaTeX source rebuilt in review mode. Every finding on the review-mode builds was
labelled by hand. The numbers are precision, not leak rates: camera-ready sources often gained acknowledgements and
code links after acceptance.

| Check | Result |
|---|---|
| Author block on page 1 (ANON008) | caught on 59 of 59 camera-ready PDFs, 0 false alarms on the 59 anonymous builds |
| Author in PDF metadata (ANON001) | 0 false alarms on the anonymous builds |
| Acknowledgements and funding (ANON002) | 113 findings, all correct |
| Identifying links (ANON003) | 42 findings, 34 correct (81%); the rest are links to other people's code or published projects |
| Emails (ANON005) | 1 finding, correct |
| Self-citation (ANON004) | 0 findings, so no false alarms but recall is untested |
| End of main text (PAGE001) | found on 59 of 59 camera-ready PDFs and 58 of 59 anonymous builds |

In 52 of the 59 review-mode builds at least one such item remained, so switching to review mode does not remove
them by itself. This does not show that real submissions leaked, since these items are often added at
camera-ready. [`eval/openreview_scan.py`](../eval/openreview_scan.py) runs the checks on real anonymous OpenReview
submissions; its results will be added here once measured.

The notation checks were measured on the LaTeX sources of the same 60 papers plus three PhD theses (the largest:
10 files, 1 MB of LaTeX). Every warning was labelled by hand; "unsure" counts as half.

| Notation check | Warnings | Precision |
|---|---|---|
| Used before defined (NOT001) | 67 | 63% (30 real, 13 false, 24 unsure) |
| One symbol, two meanings (NOT003) | 8 | 50% (3 real, 3 false, 2 unsure) |
| One meaning, two symbols (NOT004) | 2 | 2 of 2 real |
| Mixed styles (NOT005) | 23 | 91% (19 real, 4 unsure) |
| Mixed transpose (NOT006) | 5 | 5 of 5 real |
| `\mathbf` on Greek (NOT008) | 4 | 4 of 4 real |

The style checks are reliable. The two that read meaning from prose find real problems (a symbol used three
sections before it is introduced, `\lambda_{\max}` meaning an eigenvalue in one chapter and a search bound in
another), but about a third is noise, mostly assumptions such as "$\|\nabla F\| \le G$" that introduce a constant
silently. Treat them as a reading list, not a verdict.
Details: [eval/notation_results.md](../eval/notation_results.md).

Method, per-paper results and the labels: [eval/](../eval/results.md). To rerun it: `python eval/evaluate.py collect`,
`build`, then `run` (needs TeX Live; downloads about 2 GB of PDFs and sources from arXiv, which is not committed).

## Reference checks on public sets

Measured with [`eval/references.py`](../eval/references.py) on the public sets other reference checkers report, code
frozen before the final runs (one run each, 2026-12-06, cloud machine, no API keys). Development used only
HALLMARK's dev split and the nine papers below; GPTZero's list and HALLMARK's test split were unseen.

| Set | Invented references flagged | Correct references flagged |
|---|---|---|
| [GPTZero's list](https://gptzero.me/news/neurips/): 151 invented references found in NeurIPS 2025 papers and [ICLR 2026](https://gptzero.me/news/iclr-2026/) submissions, as printed | 143 (94.7%) | (all invented) |
| [HALLMARK](https://github.com/rpatrik96/hallmark) v1.2.3 test split: 831 BibTeX entries, 14 kinds of invention | 488 of 519 (94.0%) | 11 of 312 (3.5%), as HALLMARK labels them |
| Bibliographies of 9 papers accepted at ICLR, NeurIPS and ICML (494 references checked, every flag read by hand) | (none invented) | 7 flags: 5 real errors in the papers, 2 false alarms |

- **HALLMARK's "correct" entries are not all correct.** At least 4 of the 11 are errors blindlint was right to flag,
  each checkable with one lookup: two DOIs that belong to other papers (Mip-NeRF, ICCV 2021; Masked Autoencoders, CVPR 2022), LLaMA cited as an
  ICLR paper, and MiniGPT-4 cited as CVPR (it appeared at ICLR 2024). The figure above counts them as false alarms.
- **The real errors in published papers:** an author's name misspelt, two entries that drop an author without
  "and others", "Attention Is All You Need" credited to Vaswani alone, and an ICCV paper cited as CVPR. The two
  false alarms: a model card no database indexes, and a title with "Action" for "Actions". These nine papers were
  also used to find the false alarms fixed during development, so this row is optimistic.
- **Misses** on HALLMARK are mostly venues that do not exist, cited for real papers whose venue the databases do
  not list (15), and titles changed by a word or two that still pass as the same paper (7). On GPTZero's list, 4
  misses were matched to a real paper and 4 rest on author lists from Semantic Scholar or OpenAlex alone, which
  blindlint reports as notes because those two databases sometimes drop authors.
- **Not measured:** non-English references, books, and how often databases being down changes the answer (61 of
  the 831 test references had at least one database that did not answer; Semantic Scholar without a key often
  refuses).

Every run, with each reference's outcome, is in [`eval/references_runs/`](../eval/references_runs/); the labels for
the nine papers are in [`eval/references_real_labels.csv`](../eval/references_real_labels.csv). To rerun:
`python eval/references.py fetch`, then `run gptzero`, `run hallmark-test`, `run badalova` and `run real` (about 95 minutes,
answers cached for a month).

## Next to other tools

[Badalova & Mayr (2026)](https://doi.org/10.5281/zenodo.21457492) checked 104 references from three documents by
hand (71 verified, 33 problematic) and ran five reference checkers on them; their data is public (CC BY 4.0).
[paper-preflight](https://github.com/amos689/paper-preflight) published its own run on the same references, as
BibTeX ([`evals/badalova_mayr.bib`](https://github.com/amos689/paper-preflight/blob/e3c490b97fa1088558b91cf414765c69fb34980a/evals/badalova_mayr.bib), MIT).
blindlint read that same file on 2026-12-06. A reference counts as flagged on a warning or an error, the rule
paper-preflight uses. Disclosure: the first run, with code frozen before blindlint had seen these references, exposed
one bug (arXiv IDs left as placeholders in BibTeX, `eprint = {2305.XXXX}`, were skipped instead of flagged); the row
above is after the general fix, so it is not fully held out. The first run ([`badalova-frozen.json`](../eval/references_runs/badalova-frozen.json))
had recall 81.8% with the same 5 false flags.

| Tool | Flagged | Problematic flagged | Verified flagged | Precision [95% CI] | Recall | False flags per 100 verified | Source of the numbers |
|---|---|---|---|---|---|---|---|
| CheckIfExist | 65 | 31 | 34 | 47.7% [36.0, 59.6] | 93.9% | 47.9 | the study |
| HalluCiteChecker | 38 | 18 | 20 | 47.4% [32.5, 62.7] | 54.5% | 28.2 | the study |
| Hallucinator | 57 | 29 | 28 | 50.9% [38.3, 63.4] | 87.9% | 39.4 | the study |
| HalRef | 77 | 24 | 53 | 31.2% [21.9, 42.2] | 72.7% | 74.6 | the study |
| RefChecker | 68 | 32 | 36 | 47.1% [35.7, 58.8] | **97.0%** | 50.7 | the study |
| paper-preflight 0.1.2 candidate | 40 | 29 | 11 | 72.5% [57.2, 83.9] | 87.9% | 15.5 | [its own run](https://github.com/amos689/paper-preflight/blob/e3c490b97fa1088558b91cf414765c69fb34980a/evals/results/badalova-mayr.md), 2026-10-03 |
| **blindlint** | 36 | 31 | 5 | **86.1% [71.3, 93.9]** | 93.9% | **7.0** | [`badalova.json`](../eval/references_runs/badalova.json) |

The study labels a reference verified when the work exists, even if the reference gets it wrong. paper-preflight's
write-up moves 5 such references with a real error (a wrong author, a dropped title word, a broken DOI) to
problematic. With that same correction, blindlint with the fix flags 33 of 38 problematic and 3 of 66 verified:
precision 91.7% [78.2, 97.1], recall 86.8%, 4.5 false flags per 100 verified (paper-preflight reports 85.0%, 89.5%
and 9.1).

- **Where others do better.** RefChecker (97.0%) catches more of the problematic references, at seven times
  blindlint's false flags; CheckIfExist matches blindlint's recall. blindlint's two misses matched a real paper.
- **blindlint's 5 flags on verified references:** two are real errors the study counts as verified (a DOI missing
  its leading "1", "TriviaQA" without "Dataset"), one cites three authors who are not on the paper ("Ensemble
  Distribution Distillation", ICLR 2020), and two are false alarms (a Zenodo DOI and a NeurIPS workshop paper in PMLR).
- **Limits.** 104 references, chosen to contain problems, so recall here is not typical. One run from a cloud
  machine without API keys; Semantic Scholar refused requests for 1 reference. The five tools' numbers are the study's,
  measured earlier with their versions at the time; paper-preflight's are its own. blindlint did not run any of them.

On the sets above, paper-preflight reports [142 of 151 on GPTZero's list](https://github.com/amos689/paper-preflight)
(blindlint 143) and, on HALLMARK's test split, recall 93.5% with 1.9% false alarms (blindlint 94.0% and 3.5%, of
which at least 4 are HALLMARK label errors).

**How these numbers stay honest.** GPTZero's list and HALLMARK's test split were each measured once, after the code
was frozen; since their misses have now been read, later versions rerun them only to catch regressions, reported
apart from the figures above. New rules are written against new development data, and each release is scored on a
held-out set gathered after its code is frozen (for example, references from papers posted after that date),
printed as totals only.
