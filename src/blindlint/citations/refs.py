"""Find the references of a paper: from .bib files, LaTeX \\bibitem lists, or the References section of a PDF."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from ..model import Document, Location
from .bibtex import BibEntry, latex_to_text, parse_bibtex, split_authors

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>{}]+)", re.IGNORECASE)
ARXIV_RE = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf)/|arxiv[\s:,]*(?:preprint[\s:,]*)?(?:arxiv[\s:]*)?|10\.48550/arxiv\.|corr[\s,]*abs/)"
    r"(\d{4}\.\d{4,5}|[a-z\-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?",
    re.IGNORECASE,
)
# The label in front of a printed reference: "[12]", "12.", or an alphabetic label such as "[ADG+16]" or "[Kin14a]"
_LABEL_PREFIX = re.compile(r"^\s*(?:\[\d+\]|\[[A-Z][A-Za-z]*\+?\d{2}[a-z]?\]|\d{1,3}\.)\s*")
YEAR_RE = re.compile(r"(?<![\d.])(19[5-9]\d|20[0-4]\d)(?![\d])")

# Entry types that are usually not indexed by bibliographic databases; they are only checked when they carry an ID.
UNINDEXED_TYPES = {"online", "software", "manual", "dataset", "electronic", "www", "webpage", "misc", "unpublished"}
# Entry types where "not found" is weak evidence (books, theses, reports are patchily indexed).
WEAK_TYPES = {
    "book",
    "inbook",
    "incollection",
    "techreport",
    "report",
    "phdthesis",
    "mastersthesis",
    "thesis",
    "booklet",
    "proceedings",
}


@dataclass
class Reference:
    raw: str  # the reference as printed (PDF, \bibitem) or a one-line summary (BibTeX)
    location: Location
    label: str  # "[12]", a BibTeX key, or "reference 12"
    title: str | None = None
    authors: list[str] = field(default_factory=list)  # family names, when known
    year: int | None = None
    doi: str | None = None
    arxiv: str | None = None
    venue: str | None = None
    kind: str = "pdf"  # BibTeX entry type, or "pdf"/"bibitem"
    author_text: str = ""  # the author list as written (BibTeX), for self-citation matching
    author_names: list[str] = field(default_factory=list)  # each author as written, for naming the ones not on the paper
    et_al: bool = False  # the author list ends with "et al." or "and others"
    links: str = ""  # the DOI, eprint and URL fields as written (BibTeX), to spot placeholders like arXiv:2401.xxxxx

    @property
    def arxiv_version(self) -> str | None:
        """The arXiv version cited ("v1"), if the reference names one: a paper can be retitled between versions."""
        if not self.arxiv:
            return None
        m = re.search(re.escape(self.arxiv) + r"(v\d+)\b", f"{self.links} {self.raw}", re.IGNORECASE)
        return m.group(1).lower() if m else None

    @property
    def weak(self) -> bool:
        return self.kind in WEAK_TYPES

    def query_text(self) -> str:
        """A free-text citation string for bibliographic search engines."""
        if self.kind in ("pdf", "bibitem"):
            return _LABEL_PREFIX.sub("", self.raw)[:300]
        parts = [", ".join(self.authors[:3]), self.title or "", str(self.year or ""), self.venue or ""]
        return " ".join(p for p in parts if p)[:300]

    def describe(self) -> str:
        who = ""
        if self.authors:
            who = self.authors[0] + (
                " et al." if len(self.authors) > 2 else f" and {self.authors[1]}" if len(self.authors) == 2 else ""
            )
        head = f"{who} ({self.year})" if who and self.year else who or (str(self.year) if self.year else "")
        if self.title:
            return f"{head}: {self.title}" if head else self.title
        return head or self.raw[:160]


# ------------------------------------------------------------------ identifiers


def clean_doi(doi: str) -> str:
    """Lower-case, without a resolver prefix or trailing punctuation. arXiv DOIs are registered without a version
    ("10.48550/arXiv.2602.12204", not "...v1"), so a version suffix is dropped instead of reported as a fake DOI."""
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi.strip(), flags=re.I).rstrip(".,;:)]}'\"").lower()
    doi = doi.replace("\\_", "_")
    if doi.startswith("10.48550/arxiv."):
        doi = re.sub(r"v\d+$", "", doi)
    return doi


# "10 . 21437 / Interspeech.2022-218": biblatex lets the line break anywhere in a DOI, and pypdf then puts a space on
# both sides of every dot and slash
_SPACED_DOI = re.compile(r"\b10 \. ?\d{4,9} ?/ ?\S+(?: [./_\-] [A-Za-z0-9]\S*)*|\b10\.\d{4,9} / \S+(?: [./_\-] [A-Za-z0-9]\S*)*")


def find_doi(text: str) -> str | None:
    text = _SPACED_DOI.sub(lambda m: m.group(0).replace(" ", ""), text)
    m = DOI_RE.search(text)
    if not m:
        return None
    return clean_doi(m.group(1))


def find_arxiv(text: str) -> str | None:
    m = ARXIV_RE.search(text)
    return m.group(1) if m else None


def find_year(text: str) -> int | None:
    cleaned = DOI_RE.sub(" ", text)
    cleaned = ARXIV_RE.sub(" ", cleaned)
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    m = YEAR_RE.search(cleaned)
    return int(m.group(1)) if m else None


_PLACEHOLDER = re.compile(
    r"\b(?:arxiv[\s:]*(?:preprint[\s:]*)?(?:arxiv[\s:]*)?\d{4}\.\d{0,3}[x?]{2,5}\b|10\.(?:[x?]{4,}|\d{4,9}/[^\s]*[x?]{4,})"
    r"|(?:www\.)?example\.(?:com|org|net)\b|doi\.org/10\.x+)",
    re.IGNORECASE,
)


def placeholder(ref: Reference) -> str | None:
    """An identifier or link that was never filled in: arXiv:2401.xxxxx, 10.xxxx/..., https://example.com/..."""
    m = _PLACEHOLDER.search(f"{ref.raw} {ref.links}")
    return m.group(0) if m else None


_URL = re.compile(r"https?://[^\s<>\"{}|\\^`]+", re.IGNORECASE)


def web_link(ref: Reference) -> str | None:
    """The first link of a reference that is not a DOI or arXiv link, for checking that the page exists."""
    for m in _URL.finditer(f"{ref.links} {ref.raw}"):
        url = m.group(0).rstrip(".,;:)]}'")
        host = url.split("/")[2].lower() if url.count("/") >= 2 else ""
        if not host or any(h in host for h in ("doi.org", "arxiv.org", "example.")):
            continue
        return url
    return None


_HUB_URL = re.compile(r"huggingface\s?\.\s?co\s?/\s?(?:datasets\s?/\s?)?([\w.\-]+)\s?/\s?([\w.\-]+)", re.IGNORECASE)
_HUB_CARD = re.compile(
    r"(?:Hugging\s?Face|HF)\b[^:\n]{0,40}?(?:card|model|dataset|Hub)[^:\n]{0,20}:\s*([\w.\-]+)/([\w.\-]+)", re.I
)
_GITHUB = re.compile(r"github\.com/([\w.\-]+)/([\w.\-]+)", re.IGNORECASE)


def hub_id(ref: Reference) -> str | None:
    """ "org/name" of a Hugging Face model or dataset the reference points to, by link or as "model card: org/name"."""
    text = f"{ref.links} {ref.raw}"
    m = _HUB_URL.search(text) or _HUB_CARD.search(text)
    if not m or m.group(1).lower() in ("docs", "blog", "spaces", "papers", "api"):
        return None
    return f"{m.group(1)}/{m.group(2).rstrip('.,;:')}"


def github_repo(ref: Reference) -> str | None:
    m = _GITHUB.search(f"{ref.links} {ref.raw}")
    if not m or m.group(1).lower() in ("orgs", "topics", "features", "about", "sponsors"):
        return None
    name = re.sub(r"(?:\.git)?[.,;:]*$", "", m.group(2))
    return f"{m.group(1)}/{name}"


# ------------------------------------------------------------------ BibTeX


def from_bib_entry(e: BibEntry, file: str) -> Reference:
    blob = " ".join(e.fields.values())
    doi = e.get("doi") or None
    if doi:
        doi = clean_doi(doi)
    else:
        doi = find_doi(e.get("url"))
    arxiv = None
    eprint = e.get("eprint")
    if eprint and (e.get("archiveprefix", "arxiv").lower() == "arxiv" or re.fullmatch(r"\d{4}\.\d{4,5}(v\d+)?", eprint)):
        # "1312.6114", "1312.6114v10", "arXiv:1312.6114" or "http://arxiv.org/abs/1312.6114v10"
        m = re.search(r"(\d{4}\.\d{4,5}|[a-z\-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", eprint.strip())
        arxiv = m.group(1) if m else None
    arxiv = arxiv or find_arxiv(blob)
    if doi and doi.startswith("10.48550/arxiv."):
        arxiv = arxiv or doi.split("arxiv.", 1)[1]
    year = None
    ym = re.search(r"(?<!\d)(1[5-9]\d{2}|20\d{2})(?!\d)", e.get("year") or e.get("date"))  # a year field: any era
    if ym:
        year = int(ym.group(1))
    authors = split_authors(e.get("author") or e.get("editor"))
    title = re.sub(r",\s*(19|20)\d{2}\s*$", "", e.get("title")) or None  # "Title, 2023" in some exported entries
    venue = e.get("journal") or e.get("booktitle") or None
    ref = Reference(
        raw="",
        location=Location(file, line=e.line, where=f"@{e.type}{{{e.key}}}"),
        label=e.key,
        title=title,
        authors=authors,
        year=year,
        doi=doi,
        arxiv=arxiv,
        venue=venue,
        kind=e.type,
        author_text=" and ".join(_bib_names(e.get("author") or e.get("editor"))),
        author_names=_bib_names(e.get("author") or e.get("editor")),
        links=" ".join(
            # eprint = {2305.XXXX} with archivePrefix = {arXiv}: written as arXiv:... so a placeholder is recognised
            (f"arXiv:{e.get(k)}" if k == "eprint" and e.get("archiveprefix", "arxiv").lower() == "arxiv" else e.get(k))
            for k in ("doi", "eprint", "url", "howpublished", "note")
            if e.get(k)
        ),
        et_al=bool(re.search(r"\band\s+others\s*$", (e.get("author") or e.get("editor")).strip(), re.I)),
    )
    ref.raw = ref.describe()
    return ref


def _bib_names(field_value: str) -> list[str]:
    """Full names from a BibTeX author field, in "First Last" or "Last, First" form as written."""
    names = re.split(r"\s+and\s+", latex_to_text(field_value).strip())
    names = [re.sub(r"\s+and$", "", n.strip()) for n in names]
    return [n for n in names if n and n.lower() != "others"]


def should_check(ref: Reference) -> bool:
    if ref.doi or ref.arxiv or placeholder(ref):
        return True
    if ref.kind in ("pdf", "bibitem"):
        return ref.year is not None and len(ref.raw) >= 25
    if not ref.title:
        return False
    if ref.kind in UNINDEXED_TYPES:
        return False
    return True


# ------------------------------------------------------------------ LaTeX

_CITE_RE = re.compile(r"\\(?:no)?cite[a-zA-Z]*\*?\s*(?:\[[^\]]*\]\s*){0,2}\{([^}]*)\}")
_BIB_RE = re.compile(r"\\(?:bibliography|addbibresource|addglobalbib)\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")
_BIBITEM_RE = re.compile(r"\\bibitem\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")


def tex_references(doc: Document) -> list[Reference]:
    root = doc.path if doc.path.is_dir() else doc.path.parent
    cited: set[str] = set()
    cite_all = False
    bib_names: list[str] = []
    bibitems: list[Reference] = []
    for rel, src in doc.tex_files.items():
        for m in _CITE_RE.finditer(src):
            for key in m.group(1).split(","):
                key = key.strip()
                if key == "*":
                    cite_all = True
                elif key:
                    cited.add(key)
        for m in _BIB_RE.finditer(src):
            bib_names.extend(n.strip() for n in m.group(1).split(",") if n.strip())
        bibitems.extend(_bibitems(rel, src))

    refs: list[Reference] = []
    seen_files = set()
    for name in bib_names:
        for cand in (root / name, root / f"{name}.bib"):
            if cand.is_file() and cand.suffix == ".bib" and cand not in seen_files:
                seen_files.add(cand)
                try:
                    rel = str(cand.relative_to(root))
                except ValueError:
                    rel = str(cand)
                text = cand.read_text(encoding="utf-8", errors="replace")
                for e in parse_bibtex(text):
                    if cite_all or not cited or e.key in cited:
                        refs.append(from_bib_entry(e, rel))
                break
    seen_keys = {r.label for r in refs}
    refs.extend(b for b in bibitems if b.label not in seen_keys and (cite_all or not cited or b.label in cited))
    return refs


def _bibitems(rel: str, src: str) -> list[Reference]:
    out = []
    matches = list(_BIBITEM_RE.finditer(src))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(src)
        body = src[m.end() : end]
        body = body.split("\\end{thebibliography}")[0]
        text = latex_to_text(re.sub(r"\\newblock", " ", body))
        line = src.count("\n", 0, m.start()) + 1
        ref = _from_text(text, Location(rel, line=line, where=f"\\bibitem{{{m.group(1)}}}"), m.group(1))
        ref.kind = "bibitem"
        out.append(ref)
    return out


def bib_references(doc: Document) -> list[Reference]:
    refs = []
    for rel, src in doc.tex_files.items():
        refs.extend(from_bib_entry(e, rel) for e in parse_bibtex(src))
    return refs


# ------------------------------------------------------------------ PDF

# The heading of a reference list, in English and in the languages theses are often written in: "TÀI LIỆU THAM KHẢO"
# (Vietnamese), "Literaturverzeichnis", "Références", "Referencias", "Referências", "Daftar Pustaka", "参考文献"...
_REF_WORDS = (
    r"References|Bibliography|Works Cited|Literature Cited|R\s?EFERENCES|Reference List|List of References|"
    r"(?:Danh mục )?Tài liệu tham khảo|Literatur|Literaturverzeichnis|Quellenverzeichnis|Références|"
    r"Références bibliographiques|Bibliographie|Referencias|Referencias bibliográficas|Bibliografía|Referências|"
    r"Referências bibliográficas|Bibliografia|Riferimenti bibliografici|Daftar Pustaka|Kepustakaan|Rujukan|"
    r"Kaynakça|Kaynaklar|Literatuur|Literatura|Bibliografie|Список литературы|Литература|参考文献|參考文獻|"
    r"참고문헌|참고 문헌|เอกสารอ้างอิง"
)
_HEADING_RE = re.compile(rf"^\s*(?:\d+\.?|[A-Z]\.?|[IVX]+\.)?\s*(?:{_REF_WORDS})\s*:?\s*$", re.IGNORECASE)
_STOP_RE = re.compile(
    r"^\s*(?:[A-Z]\.?\s+)?(Appendix|Appendices|APPENDIX|Supplementary Materials?|Supplemental Materials?|"
    r"(?:NeurIPS )?Paper Checklist|Checklist|Technical Appendices|PHỤ LỤC|Phụ lục|Anhang|Annexes?|Apéndices?|"
    r"Anexos?|Appendice|Lampiran|Ekler?|Приложение|附录|附錄|부록)(?!\w)"
)
# "A Additional experiments", "B.1 Proofs": an appendix section heading right after the last reference
# "A Additional experiments", "B.1 Proofs", "A. Object Detection Baselines", and small capitals as extracted from
# ICLR papers ("A M ODEL ARCHITECTURE", "A D ISCUSSIONS"): an appendix section heading right after the last reference
_APPENDIX_HEADING = re.compile(
    r"^[A-H](?:\.\d+)*\.?\s+(?:[A-Z][a-z\-]+(?:\s+[a-zA-Z\-]+){0,6}|[A-Z](?:\s?[A-Z\-]){2,}(?:\s+[A-Z](?:\s?[A-Z\-])+){0,6})\.?$"
)
_CONTINUATION = re.compile(
    r"^(In|In:|Proceedings|Proc\.|Advances|arXiv|URL|Journal|Transactions|Association|Conference|International|"
    r"IEEE|ACM|Springer|Elsevier|pp\.|pages|volume|Vol\.|doi|DOI|https?:|Curran|PMLR|OpenReview|Annual|Workshop|"
    r"Findings|Computational|Neural|Machine|Learning|Science|Nature|Technical|Preprint|CoRR|abs/|ISBN|Online|"
    r"Available|Accessed|Retrieved|The\s+\w+\s+(?:Conference|Workshop)|European|Asian|North American|AAAI|"
    r"Empirical|Meeting|Society|Press|University|Institute|Letters|Review)\b"
)
_AUTHOR_START = re.compile(r"^(?:[A-Z][\w'’\-]+|[A-Z]\.|(?:van|von|de|del|der|di|da|le|la)\s)")


_EDGE_LINES = 3  # running headers and footers sit within the first or last few text lines of a page


def _edge_key(line: str) -> str:
    """A line with digits and spacing ignored, so "Title of the paper 14" and "Title of the paper 15" match."""
    return re.sub(r"\d+", "#", re.sub(r"\s+", "", line)).lower()


def running_lines(pages: list[str]) -> set[str]:
    """Keys (see _edge_key) of running headers and footers: lines at the top or bottom of many pages, such as
    "Published as a conference paper at ICLR 2021", a shortened title, or "Smith, Jones and Lee" in journals that
    alternate the title and the author list. Text extraction puts them between two references, where they get glued
    onto a reference or read as one. A line counts when it sits near the edge of at least 3 pages and of at least
    40% of the pages, so an ordinary line that happens to repeat ("2019.") is not taken for one."""
    counts: dict[str, int] = {}
    n_pages = 0
    for raw in pages:
        lines = [ln.strip() for ln in raw.split("\n") if ln.strip()]
        if not lines:
            continue
        n_pages += 1
        for key in {_edge_key(ln) for ln in lines[:_EDGE_LINES] + lines[-_EDGE_LINES:]}:
            if len(re.findall(r"[^\W\d_]", key)) >= 6:
                counts[key] = counts.get(key, 0) + 1
    return {k for k, c in counts.items() if c >= 3 and c >= 0.4 * n_pages}


def _is_heading(line: str) -> bool:
    return bool(_HEADING_RE.match(unicodedata.normalize("NFC", line)))


def _is_stop(line: str, lines: list[tuple[int, str]]) -> bool:
    s = unicodedata.normalize("NFC", line)
    return bool((_STOP_RE.match(s) and len(s) < 80) or (_APPENDIX_HEADING.match(s) and lines and lines[-1][1].endswith(".")))


def pdf_references(doc: Document) -> list[Reference]:
    """Every reference list in the PDF. Most papers have one; a thesis often has its own list and then, in an
    appendix, the papers it is built on, each with a list of its own. A list ends at an appendix heading, at the next
    list's heading, or at the end of the document. A list whose heading could not be read is found by its labels."""
    sections: list[list[tuple[int, str]]] = []
    lines: list[tuple[int, str]] = []
    outside: list[tuple[int, str]] = []  # the text that belongs to no list; an empty string where a list was cut out
    started = False
    running = running_lines(doc.pages)
    for page_no, raw in enumerate(doc.pages, start=1):
        # some extractors (pdftotext) mark the hyphen of a word broken at a line end with \x02 and join the lines
        page_lines = raw.replace("\x02", "-\n").split("\n")
        text_at = [i for i, ln in enumerate(page_lines) if ln.strip()]
        edges = set(text_at[:_EDGE_LINES] + text_at[-_EDGE_LINES:])
        for i, line in enumerate(page_lines):
            s = line.strip()
            if running and i in edges and _edge_key(s) in running:
                continue  # a running header or footer, not part of the reference list
            if _is_heading(s):
                if lines:
                    sections.append(lines)
                started, lines = True, []
                outside.append((page_no, ""))
                continue
            if not started:
                if s and not re.fullmatch(r"\d{1,3}", s):
                    outside.append((page_no, s))
                continue
            if _is_stop(s, lines):
                sections.append(lines)
                started, lines = False, []
                continue
            if not s or re.fullmatch(r"\d{1,3}", s):  # blank or a page number
                continue
            lines.append((page_no, s))
    if started and lines:
        sections.append(lines)
    sections = [sec for sec in sections if sec] + _lists_without_heading(outside, doc)
    sections.sort(key=lambda sec: sec[0][0])
    refs: list[Reference] = []
    for n, sec in enumerate(sections, start=1):
        refs.extend(_split_entries(sec, doc.name, list_no=n if len(sections) > 1 else 0))
    return refs


def _lists_without_heading(lines: list[tuple[int, str]], doc: Document) -> list[list[tuple[int, str]]]:
    """Reference lists found by their labels [1], [2], [3] at the start of lines, for a heading that is not known or
    not readable: PDFs made with Vietnamese LaTeX fonts can extract "TÀI LIỆU THAM KHẢO" as "TÀI LI)U THAM KH+O".
    Most entries must look like references (a year, DOI, arXiv ID or link), so a numbered list in the text is not one."""
    labels = [(i, int(m.group(1))) for i, (_, s) in enumerate(lines) if (m := re.match(r"^\[(\d{1,3})\]\s*\S", s))]
    starts = [i for k, (i, _) in enumerate(labels) if [n for _, n in labels[k : k + 3]] == [1, 2, 3]]
    found = []
    for start, limit in zip(starts, [*starts[1:], len(lines)], strict=False):
        sec: list[tuple[int, str]] = []
        for page, s in lines[start:limit]:
            if not s or _is_stop(s, sec):
                break
            sec.append((page, s))
        # a running header with the same unreadable heading: common on the list's own pages, rare in the document
        last = max((page for page, s in sec if _BRACKET_LABEL.match(s)), default=0)
        running = running_lines(doc.pages[sec[0][0] - 1 : last])
        sec = [(page, s) for page, s in sec if _edge_key(s) not in running]
        entries = _split_entries(sec, doc.name)
        like = [e for e in entries if e.year or e.doi or e.arxiv or _URL.search(e.raw)]
        named = [e for e in entries if re.match(r"^\[\d+\]\s*[^\W\d_a-z]|^\[\d+\]\s*[“\"]", e.raw)]
        if len(entries) >= 3 and len(like) > len(entries) / 2 and len(named) > len(entries) / 2:
            found.append(sec)
    return found


_BRACKET_LABEL = re.compile(r"^\[(\d{1,3}|[A-Z][A-Za-z]*\+?\d{2}[a-z]?)\]")  # "[12]", or "[ADG+16]" "[BCV13]" "[Kin14a]"


def _in_sequence(numbers: list[int]) -> int:
    """How many of the numbers continue a count 1, 2, 3, ... in order. Numbered reference lists count up; a line that
    starts with a number for another reason ("7. IEEE, 2017." wrapped from the line above) does not."""
    expected, hits = 1, 0
    for n in numbers:
        if n == expected:
            hits, expected = hits + 1, expected + 1
    return hits


_ENTRY_END = re.compile(r"(?:\.|https?://\S+|10\.\d{4,9}/\S+)$")


def _ends_list(prev_page: int, page: int, current: list[str], s: str, labelled) -> bool:
    """In a labelled list ("[12]", "12."), a new page that starts with something other than a label, right after an
    entry that looks finished, may be past the end of the list: a letter, a title page or a paper that a thesis appends
    after its bibliography, which would otherwise be glued onto the last reference."""
    return page != prev_page and not labelled(s) and not _CONTINUATION.match(s) and bool(_ENTRY_END.search(current[-1]))


_LOOKAHEAD = 3  # lines at the top of a page that may be a header the running-line check missed


def _label_soon(lines: list[tuple[int, str]], i: int, labelled) -> int | None:
    """Index of a label within the first few lines of the page that starts at lines[i], if the list goes on there."""
    page = lines[i][0]
    for j in range(i + 1, min(i + 1 + _LOOKAHEAD, len(lines))):
        if lines[j][0] != page:
            return None
        if labelled(lines[j][1]):
            return j
    return None


def _split_entries(lines: list[tuple[int, str]], file: str, list_no: int = 0) -> list[Reference]:
    if not lines:
        return []
    bracket = sum(1 for _, s in lines if _BRACKET_LABEL.match(s))
    numbered = _in_sequence([int(m.group(1)) for _, s in lines if (m := re.match(r"^(\d{1,3})\.\s+\S", s))])
    groups: list[tuple[int, list[str]]] = []
    if bracket >= 3:
        labelled = _BRACKET_LABEL.match
    elif numbered >= 3:
        labelled = re.compile(r"^\d{1,3}\.\s+\S").match
    else:
        labelled = None
    prev_page = lines[0][0]

    def start(page: int, s: str) -> None:
        groups.append((page, [s]))

    skip_to = 0
    for i, (page, s) in enumerate(lines):
        if i < skip_to:
            continue  # a header line at the top of a page, before the list goes on
        if not groups:
            start(page, s)
            prev_page = page
            continue
        if labelled and _ends_list(prev_page, page, groups[-1][1], s, labelled):
            j = _label_soon(lines, i, labelled)
            if j is None:
                break
            skip_to, (page, s) = j + 1, lines[j]
        prev_page = page
        current = " ".join(groups[-1][1])
        if bracket >= 3:
            new = bool(_BRACKET_LABEL.match(s))
        elif numbered >= 3:
            new = bool(re.match(r"^\d{1,3}\.\s+\S", s)) and len(current) > 30
        else:
            ends = re.search(r"(\.|\d{4}[a-z]?\)?\.?|\S+/\S+)$", current)
            has_year = YEAR_RE.search(current) is not None
            new = bool(
                ends
                and has_year
                and _AUTHOR_START.match(s)
                and not _CONTINUATION.match(s)
                and len(current) > 40
                and not re.search(r"\b(?:In|and|of|the|for|on|with|et)$", current)
            )
        if new:
            start(page, s)
        else:
            groups[-1][1].append(s)

    refs = []
    for i, (page, parts) in enumerate(groups, start=1):
        text = _join_lines(parts)
        m = _BRACKET_LABEL.match(text) or re.match(r"^(\d{1,3})\.\s", text)
        n = m.group(1) if m else str(i)
        label = f"[{n}]" if bracket >= 3 or numbered >= 3 else f"reference {i}"
        where = f"reference {label if label.startswith('[') else i}" + (f", list {list_no}" if list_no else "")
        refs.append(_from_text(text, Location(file, page=page, where=where), label))
    return refs


def _join_lines(parts: list[str]) -> str:
    text = ""
    for p in parts:
        if text.endswith("-") and p[:1].islower() and not re.search(r"https?://\S*$|\b10\.\d{4,9}/\S*$|[\w.\-]+/[\w.\-]+$", text):
            text = text[:-1] + p
        elif text.endswith(("/", "-", "_")) and re.search(r"https?://\S*$|10\.\d+/\S*$|[\w.\-]+/[\w.\-]+-$", text):
            text += p  # URLs and DOIs broken across lines
        elif re.search(r"(?:\b10\.|https?:|(?:https?://\S*|\b10\.\d{4,9}/\S*)\.)$", text) and re.match(r"[0-9/]", p):
            text += p  # "DOI: 10." + "1007/s10648-...", "https:" + "//seo.ai/...", "arXiv.2412." + "09262"
        elif re.search(r"(?:https?://\S*|\b10\.\d{4,9}/\S*)\.$", text) and re.match(r"[a-z]+(?:-[a-z]+)*\.\d", p):
            text += p  # ACL Anthology: "10.18653/v1/2023." + "findings-emnlp.900"
        elif re.search(r"https?://[^\s/]+\.$", text) and re.match(r"(?:com|org|net|io|ai|edu|gov|dev|co|info|me)\b", p):
            text += p  # a host name broken after its dot: "https://api-docs.deepseek." + "com/news/..."
        else:
            text = f"{text} {p}" if text else p
    return re.sub(r"\s+", " ", text).strip()


_SENT_SPLIT = re.compile(r"(?<=[a-z0-9\)\]\?!”\"])\.\s+(?=[A-Z0-9“\"(])")


def _from_text(text: str, location: Location, label: str) -> Reference:
    body = _LABEL_PREFIX.sub("", text)
    title = guess_title(body)
    names, et_al = guess_authors(body, title)
    return Reference(
        raw=text,
        location=location,
        label=label,
        title=title,
        year=find_year(body),
        doi=find_doi(body),
        arxiv=find_arxiv(body),
        author_names=names,
        et_al=et_al,
    )


# "and others" in Vietnamese: "và cộng sự", "và các cộng sự", "và ctv.". The accented letters are left open because
# some fonts extract them as another character ("và các c2ng s5").
_VI_ET_AL = re.compile(r"\bvà\s+(?:các\s+)?(?:c\S{1,3}ng\s+s\S{1,3}|ctv|cs)(?!\w)\.?", re.IGNORECASE)
_NOT_A_NAME = {"and", "et", "al", "others", "in", "eds", "ed", "editors", "jr", "sr"}


def _mend_pdf_names(head: str) -> str:
    """Undo what PDF text extraction does to author names: a space after a kerned capital ("Y ang" for Yang,
    "Y ooyoung"), before an accented letter ("Terashima-Mar ín"), and none before "et al." ("Z. Liet al.")."""
    head = re.sub(r"(?<=[a-z])et\s?al\b", " et al", head)
    head = re.sub(r"\b([A-Z]) (?!and\b|et\b)(?=[a-z]{2,}\b)", r"\1", head)
    return re.sub(r"(?<=[A-Za-z]) ([^\W\d_A-Za-z])(?=[a-z])", lambda m: m.group(1) if m.group(1).islower() else m.group(0), head)


def guess_authors(body: str, title: str | None) -> tuple[list[str], bool]:
    """The authors of a formatted reference: the text before its title, split at commas, semicolons and "and".
    Initials on their own ("R.", "S.C.R.") are dropped, so "Uher, R., Goodman, R." gives Uher and Goodman."""
    if not title:
        return [], False
    i = body.find(title)
    if i <= 0:
        return [], False
    head = _VI_ET_AL.sub(" et al ", unicodedata.normalize("NFC", body[:i]))
    head = _mend_pdf_names(head)
    head = re.sub(r"\(?\b(19|20)\d{2}[a-z]?\b\)?", " ", head)  # "(2020)." between authors and title
    head = head.strip(" .,:;“\"'")
    et_al = bool(re.search(r"\bet\.?\s*al\b|\band\s+others\b", head, re.I))
    head = re.sub(r"\bet\.?\s*al\b\.?|\band\s+others\b", " ", head, flags=re.I)
    names = []
    for part in re.split(r"\s*(?:,|;|&|\band\b|\bvà\b)\s*", head):
        part = part.strip(" .:")
        words = [w for w in re.findall(r"[^\W\d_][\w'’\-]*", part) if len(w.strip(".")) > 1]
        words = [w for w in words if w.lower() not in _NOT_A_NAME]
        if words and len(words) <= 5:
            names.append(part)
    return names, et_al


_IEEE_NAME = r"(?:[A-Z]\.(?:\s?-?[A-Z]\.)*\s?[A-Z][\w'’\-]+(?:\s[A-Z][\w'’\-]+)?)"
_IEEE_UNQUOTED = re.compile(
    rf"^(?:[A-Z][\w\-]+,\s+)?{_IEEE_NAME}(?:,\s+(?:and\s+)?{_IEEE_NAME})*(?:,?\s+and\s+{_IEEE_NAME})?"
    rf"(?:,?\s+et al\.)?,\s+(?!and\s)((?:(?!\.\s)[^,“”\"]){{8,300}}?),"
)


def guess_title(body: str) -> str | None:
    """Best-effort title from a formatted reference. Matching does not rely on it alone."""
    q = re.search(r"[“\"]([^”\"]{12,300}?)[,.]?[”\"]", body)
    if q and len(q.group(1).split()) >= 2:
        return q.group(1).strip(" ,.")
    # Springer and LNCS style: "Uher, R., Goodman, R.: Title of the paper. Journal ..."
    sp = re.match(r"^(?:[^:]{3,400}?\b[A-Z]\.|[^:]{3,400}?\bet al\.?)\s*:\s+(.{8,300}?)\.(?:\s|$)", body)
    if sp and 2 <= len(sp.group(1).split()) <= 40:
        return sp.group(1).strip(" ,.")
    # IEEE style without quotes, as biblatex-ieee prints @misc and @online entries:
    # "V. Srivastav et al., Open asr leaderboard: Towards ..., 2025. arXiv: 2510.06961"
    ie = _IEEE_UNQUOTED.match(body)
    if ie and len(ie.group(1).split()) >= 2 and YEAR_RE.search(body[ie.end() :]):
        return ie.group(1).strip(" ,.")
    segs = [s.strip() for s in _SENT_SPLIT.split(body) if s.strip()]
    if len(segs) < 2:
        return None
    for i, seg in enumerate(segs[:-1]):
        if re.fullmatch(r"\(?(19|20)\d{2}[a-z]?\)?", seg) or re.search(r"\((19|20)\d{2}[a-z]?\)$", seg):
            cand = segs[i + 1]
            break
    else:
        cand = segs[1]
    cand = re.sub(r"^In\s.*", "", cand).strip(" ,.")
    words = cand.split()
    if 2 <= len(words) <= 40:
        return cand
    return None


def text_references(doc: Document) -> list[Reference]:
    """A reference list pasted as plain text: numbered items ("[3] ...", "3. ..."), or one per paragraph or line."""
    refs: list[Reference] = []
    for rel, src in doc.tex_files.items():
        lines = [ln.strip() for ln in src.splitlines()]
        numbered = sum(1 for ln in lines if re.match(r"^(\[\d{1,3}\]|\d{1,3}\.)\s", ln))
        if numbered >= 2:
            items: list[str] = []
            for ln in lines:
                if re.match(r"^(\[\d{1,3}\]|\d{1,3}\.)\s", ln) or not items:
                    items.append(ln)
                elif ln:
                    items[-1] += "\n" + ln
        else:
            paragraphs = [p for p in re.split(r"\n\s*\n", src) if p.strip()]
            items = paragraphs if len(paragraphs) > 1 else [ln for ln in lines if ln]
        for i, item in enumerate(items, start=1):
            text = _join_lines([ln.strip() for ln in item.splitlines() if ln.strip()])
            m = re.match(r"^\[(\d{1,3})\]|^(\d{1,3})\.\s", text)
            label = f"[{m.group(1) or m.group(2)}]" if m else f"reference {i}"
            refs.append(_from_text(text, Location(rel, where=f"reference {label.strip('[]')}"), label))
    return refs


def references_for(doc: Document) -> list[Reference]:
    if doc.kind == "pdf":
        return pdf_references(doc)
    if doc.kind == "bib":
        return bib_references(doc)
    if doc.kind == "refs":
        return text_references(doc)
    return tex_references(doc)


def read_bib_file(path: Path) -> list[Reference]:
    return [from_bib_entry(e, path.name) for e in parse_bibtex(path.read_text(encoding="utf-8", errors="replace"))]
