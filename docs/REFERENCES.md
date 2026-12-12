# Checking references

The full guide to `--online`. Summary and accuracy: [README](../README.md#checking-references); measurements:
[ACCURACY.md](ACCURACY.md#reference-checks-on-public-sets).

Ghost citations (a reference to a paper that was never written, for example one invented by a language model) and
miscited references are easy to miss. `--online` checks each reference:

1. An identifier that was never filled in (`arXiv:2401.xxxxx`, `10.xxxx/…`, `example.com`) is reported at once.
2. A DOI must be registered (asked at doi.org, so DataCite DOIs such as arXiv's count too; a version suffix such as
   `…v1` on an arXiv DOI is dropped) and Crossref's record for it must have the same title.
3. An arXiv ID must exist on arXiv and be the same paper, in the version cited (titles change between versions).
4. Otherwise the title is searched in NIST's publication lists (TREC and TRECVID papers, which NIST publishes
   without DOIs and no database indexes: the TREC browser, and up to 2023 the TRECVID workshop pages), Crossref (with the whole citation), dblp (through its SPARQL endpoint, since
   its search API answers scripts with a bot wall), Semantic Scholar, OpenAlex and arXiv. A record matches when the
   title is at least 88% similar.
5. Every version found (preprint, proceedings, journal, in every database) is then compared with the reference:
   each cited author must be on one of them (CITE003), a BibTeX entry must not leave authors out without
   `and others` (CITE010), its title must be one a version has, apart from case, punctuation or a subtitle
   (CITE011), the year must be within one of a version's (CITE004), and the venue must be one the paper appeared at
   (CITE012). The check stops early only when the first record agrees on all of these.
6. A web page, repository or dataset that no database knows is checked by its link: a Hugging Face model or
   dataset (`huggingface.co/org/name`, or "model card: org/name") through the Hugging Face API, a GitHub repository
   through the GitHub API, any other page by fetching it. A page whose title is the cited title (or, for a reference
   without a quoted title, whose title appears in the reference) counts as verified; a 404 or 410 is reported
   (CITE013); a page with another title proves nothing either way.

```text
$ blindlint check refs.bib --online
refs.bib
  error   CITE001  line 26, @article{baddoi}  DOI 10.9999/this.does.not.exist.2020 is not registered anywhere
  warning CITE002  line 14, @inproceedings{fake2024}  Reference not found in Crossref, Semantic Scholar, OpenAlex, arXiv
  warning CITE003  line 20, @article{wrongauthors}  “Deep Residual Learning for Image Recognition” (He et al., 2016, Crossref)
                                      exists, but none of its authors (Kaiming He, Xiangyu Zhang, Shaoqing Ren, Jian Sun) are in this reference
```


## Inputs

- A LaTeX project: only entries you `\cite`, from `\bibliography{}`/`\addbibresource{}` or `thebibliography`
- A `.bib` file
- A reference list in a `.txt` file (numbered, or one per paragraph)
- A PDF's References section (numbered and author–year styles; a heuristic, so LaTeX source is most precise)

Web pages, software and `@misc` entries without a DOI, arXiv ID or link are skipped.

## Theses and books

A thesis, dissertation or book is not reviewed double-blind and has no venue page limit, so blindlint checks only
its references. It decides from the front matter (`src/blindlint/doctype.py`):

- **Thesis**: a title-page phrase on pages 1 to 5 ("Master's thesis", "submitted in partial fulfilment",
  "Doctor of Philosophy", "Luận văn thạc sĩ", "Luận án tiến sĩ", "Khóa luận", "Tesis doctoral", "Thèse de
  doctorat", "Dissertation zur Erlangung", "Proefschrift", 学位论文 and others) in a document of 40 pages or more,
  or with a supervisor, declaration, contents page or chapters. Without such a phrase, 60 pages or more with at
  least three of: a supervisor, a declaration, acknowledgements before the text, a contents page, three chapters
  (one of them a supervisor or declaration).
- **Book**: 60 pages or more, three chapters or more, and an ISBN on pages 1 to 8 or a preface on pages 1 to 15.
- **LaTeX**: a thesis document class (`thesis`, `dissertation`, `luanvan`, ...), or a thesis phrase with chapters,
  a supervisor or a declaration; a `book` or `memoir` class with three chapters is a book.
- Everything else is a paper. A long technical report with a contents page is still a paper: the words on its
  title page decide, not its length.

Tested on 41 PDFs, all classified correctly: 30 conference papers, six long arXiv reports (26 to 100 pages, among
them GPT-3, GPT-4 and Llama 3), seven theses (two Vietnamese, German, Catalan, Bulgarian, Spanish, Dutch) and one
471-page book.

The report says what it decided and why. To override: `--as paper|thesis|book`, `document = "paper"` in
`blindlint.toml`, `document` in the MCP tool, or one click in the web page. JSON output lists the decision under
`document_types`.

## Speed, cache and settings

- Several references are looked up at once, while each database gets one request at a time at the pace it asks
  for (one per second for Crossref, one every three seconds for arXiv), retried politely on HTTP 429.
- Answers are cached for 30 days in `~/.cache/blindlint/http` (`--no-cache` to skip): a 50-reference paper takes
  about a minute the first time, seconds after.
- `SEMANTIC_SCHOLAR_API_KEY` and `OPENALEX_API_KEY` are used when set; without a key both share a small anonymous
  quota (a free Semantic Scholar key makes its answers reliable).
- "Not found" is a reason to look, not proof: very new preprints, books and workshop papers are sometimes in no
  database.
- **In the web page**, "Check my references online" (step 2) is on by default. It asks Crossref, dblp, Semantic
  Scholar, OpenAlex, doi.org, the TREC browser and Hugging Face from your browser. arXiv, the TRECVID workshop pages
  (up to 2023) and most other web pages block requests from other websites, so links other than Hugging Face and
  GitHub are not checked there and the command line checks a little more. Answers are kept in your browser for a month, so
  checking the same paper again after an edit only asks about references that changed.

Optional settings in `blindlint.toml`:

```toml
online = true                    # same as --online
contact = "you@example.org"      # joins Crossref's faster "polite" pool; only sent if you set it
ignore_refs = ["smith2020book"]  # keys or title fragments that are genuine but not indexed
citation_sources = ["nist", "crossref", "dblp", "semanticscholar", "openalex", "arxiv"]
```

## Retracted references (CITE006, CITE007)

- The DOIs of found references are checked against Crossref, whose metadata includes the
  [Retraction Watch](https://retractionwatch.com/) database since 2023 and publishers' own notices (one request per
  40 references). OpenAlex's retraction flag covers DOIs Crossref does not hold.
- Retractions, withdrawals and removals are errors (CITE006); an expression of concern is a warning (CITE007). The
  message names the year and links the notice.
- arXiv preprints carry no retraction notices and are not checked.

```text
  error   CITE006  line 1, @article{wakefield1998}  This reference was retracted: a retraction was issued in 2010
                   (Retraction Watch); notice: https://doi.org/10.1016/s0140-6736(10)60175-4
```

## Related work you may have missed (CITE008)

From the found references, OpenAlex gives two signals, and the top five papers you do not cite yet are listed with
their reason:

- **Co-citation**: papers many of your references cite (the foundations of your topic)
- **Coupling**: papers that cite many of them (often recent work on the same problem)

```text
  info    CITE008  references  Related work you may have missed: “Visual Prompt Tuning” (Jia et al., 2022),
                   cited by 7 of your 54 references and cites 10 of them
```

- Only your references' identifiers are sent, never the paper. Papers citing nearly all your references (usually
  your own preprint) and other versions of papers you cite are left out.
- How good: `eval/related.py` hides each reference of the 59 eval papers in turn and checks whether the others
  bring it back: 10.4% come back in the top 5 and 15.1% in the top 10 (co-citation alone: 9.2% and 13.4%). For a
  50-reference paper, about 5 would have been suggested had the authors forgotten them
  ([eval/related.md](../eval/related.md)).
- Suggestions lean towards well-known papers; that is the point (reviewers know them too), but read them as
  suggestions.

## Self-citation (CITE009)

With your names in `--identity` (or `identity` in `blindlint.toml`, or the web UI's names field), references listing
one of you are counted, in the forms reference lists use ("Jane Doe", "J. Doe", "Doe, J.", "Doe J"). Affiliations
and handles are ignored here. Runs offline. The norm comes from `eval/selfcite.py`, the same matching on published
papers' reference lists from OpenAlex ([eval/selfcite.md](../eval/selfcite.md)):

| sample | median | 90th percentile | 95th percentile |
|---|---|---|---|
| 59 ICLR 2025, NeurIPS 2024, ICML 2024 papers | 6.6% | 16.7% | 25.4% |
| 395 random computer-science papers, 2023-2024 | 3.4% | 18.8% | 26.7% |

- Above the ML papers' 95th percentile (and at least 4 self-citations): a warning. Above the 90th: a note with the
  hint. Otherwise a note gives your rate next to the median.
- Common family names matched by initial ("W. Zhang") may be someone else, so the finding lists the references it
  counted.
