"""Decide whether a database record is the paper a reference points to."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from .refs import Reference

TITLE_MATCH = 0.88  # similarity at or above which two titles are taken to be the same paper
TITLE_CLOSE = 0.70  # below this, a record found by DOI is "a different paper"


@dataclass
class Record:
    source: str
    title: str
    authors: list[str]  # full names as the source gives them
    year: int | None = None
    doi: str | None = None
    url: str | None = None
    venue: str | None = None
    year_last: int | None = None  # the latest version's year, when the source has versions (arXiv)


@dataclass
class Match:
    record: Record
    title: float  # 0..1
    authors_ok: bool | None  # None when either side lists no authors
    year_ok: bool | None  # None when either side has no year

    @property
    def title_ok(self) -> bool:
        return self.title >= TITLE_MATCH

    @property
    def good(self) -> bool:
        return self.title_ok and self.authors_ok is not False and self.year_ok is not False


_GREEK_NAMES = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "ζ": "zeta", "η": "eta",
                "θ": "theta", "κ": "kappa", "λ": "lambda", "μ": "mu", "ν": "nu", "ξ": "xi", "π": "pi", "ρ": "rho",
                "σ": "sigma", "τ": "tau", "φ": "phi", "χ": "chi", "ψ": "psi", "ω": "omega"}  # fmt: skip


def norm(s: str) -> str:
    s = re.sub(r"</?[a-zA-Z][^>]{0,40}>", "", s)  # Crossref titles carry HTML: "The <i>n</i>th Power"
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("ß", "ss").replace("ø", "o").replace("ł", "l").replace("ı", "i")
    s = "".join(f" {_GREEK_NAMES[c]} " if c in _GREEK_NAMES else c for c in s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


def title_similarity(candidate: str, ref: Reference) -> float:
    a = norm(candidate)
    if not a:
        return 0.0
    best = 0.0
    if ref.title:
        b = norm(ref.title)
        best = SequenceMatcher(None, a, b).ratio()
        # one title is the other plus a subtitle ("BERT" vs "BERT: Pre-training of ...")
        short, long_ = sorted((a, b), key=len)
        if len(short.split()) >= 4 and long_.startswith(short):
            best = max(best, 0.95)
        if len(short.split()) >= 3:  # one of them leaves out a title before or after a colon
            long_raw = candidate if len(a) >= len(b) else ref.title
            if short in {norm(x) for x in re.split(r"\s*[:?!.]\s+|\s+[-–—]+\s+", long_raw)}:
                best = max(best, 0.95)
    if best < TITLE_MATCH and ref.raw:
        window = _best_window(a, norm(ref.raw))
        # A short record title ("Delta Hedging") is found inside many longer titles; only trust the window when the
        # record title has four words or more, or is about as long as the title read from the reference.
        words = len(a.split())
        guessed = len(norm(ref.title).split()) if ref.title else 0
        if words >= 4 or (guessed and words >= 0.75 * guessed):
            best = max(best, window)
    return best


def _best_window(title: str, text: str) -> float:
    """Best similarity between the title and any run of words in the reference text of about the same length."""
    tw, xw = title.split(), text.split()
    if not tw or not xw:
        return 0.0
    best = 0.0
    for length in {max(1, len(tw) - 1), len(tw), len(tw) + 1}:
        for i in range(0, max(1, len(xw) - length + 1)):
            r = SequenceMatcher(None, title, " ".join(xw[i : i + length])).ratio()
            if r > best:
                best = r
    return best


def _name_tokens(full_name: str) -> list[str]:
    tokens = [t for t in norm(re.sub(r"\d+", " ", full_name)).split() if len(t) > 1]
    return tokens


def authors_agree(record_authors: list[str], ref: Reference) -> bool | None:
    """True if at least one of the record's first five authors appears in the reference."""
    cands = [_name_tokens(a) for a in record_authors[:5]]
    cands = [c for c in cands if c]
    if not cands:
        return None
    if ref.authors:
        families = {t for a in ref.authors for t in norm(a).split() if len(t) > 1}
        if not families:
            return None
        return any(c[-1] in families or c[0] in families for c in cands)
    words = set(norm(ref.raw).split())
    if len(words) < 4:
        return None
    return any(c[-1] in words or (len(c) > 1 and c[0] in words and len(c[0]) > 2) for c in cands)


def _plain(t: str) -> str:
    """German transliteration undone: Raetsch and Rätsch (normalised to ratsch) compare equal."""
    return t.replace("ae", "a").replace("oe", "o").replace("ue", "u")


def name_tokens(names: list[str]) -> set[str]:
    """Every word of every name, normalised, also without ae/oe/ue: what a cited author is looked for in."""
    tokens = {t for n in names for t in _name_tokens(re.sub(r"\s\d{4}$", "", n))}
    return tokens | {_plain(t) for t in tokens}


_SUFFIX = {"jr", "sr", "ii", "iii", "iv"}


def _family(name: str) -> list[str]:
    """The family name of an author as written: the part before a comma ("Last, First"), else the last word."""
    if "," in name:
        words = [t for t in _name_tokens(name.split(",")[0]) if t not in _SUFFIX]
        return words[-1:] if words else []
    words = [t for t in _name_tokens(name) if t not in _SUFFIX]
    return words[-1:]


def authors_not_on(ref: Reference, record_tokens: set[str]) -> list[str]:
    """The reference's authors that none of the record's author names contain."""
    missing = []
    for name in ref.author_names:
        words = _family(name)
        if words and not any(w in record_tokens or _plain(w) in record_tokens for w in words):
            missing.append(name)
    return missing


def given_names_differ(ref: Reference, record_authors: list[str]) -> list[str]:
    """The reference's authors who share a family name with someone on the record, but no given name with any of them:
    "Quang Minh Le" against "Duc Anh Le". Initials and shortened names ("Q. Le", "Dan" for "Daniel") agree. Nicknames
    look the same as an invented author here, so this is only used together with a title that differs too."""
    record = [_name_tokens(a) for a in record_authors]
    out = []
    for name in ref.author_names:
        family = _family(name)
        given = [t for t in _name_tokens(name) if t not in family and t not in _SUFFIX]
        others = [[t for t in r if t not in family] for r in record if family and family[0] in r]
        if not given or not others or not all(others):
            continue
        if not any(g.startswith(o) or o.startswith(g) for r in others for o in r for g in given):
            out.append(name)
    return out


def same_title(ref: Reference, record: Record) -> bool:
    """The titles are the same apart from case, punctuation, spacing, or a subtitle one of them leaves out."""
    if not ref.title:
        return False
    a, b = norm(ref.title), norm(record.title)
    if a.replace(" ", "") == b.replace(" ", ""):
        return True
    if [w.rstrip("s") for w in a.split()] == [w.rstrip("s") for w in b.split()]:  # "Action" and "Actions"
        return True
    # one of them leaves out a subtitle: "BERT: Pre-training of ..." against "Pre-training of ..." or "BERT"
    short, long_raw = (a, record.title) if len(b) >= len(a) else (b, ref.title)
    if len(short.split()) < 2:
        return False
    parts = [norm(x) for x in re.split(r"\s*[:?!.]\s+|\s+[-–—]+\s+", long_raw) if norm(x)]
    return short.replace(" ", "") in {p.replace(" ", "") for p in parts}


def title_printed(ref: Reference, record: Record) -> bool:
    """The record's title is in the reference as printed, word for word, perhaps without its subtitle. Unlike
    `same_title`, this does not depend on where the title was cut out of a formatted reference."""
    raw = norm(ref.raw).replace(" ", "")
    parts = [norm(x) for x in re.split(r"\s*[:?!.]\s+|\s+[-–—]+\s+", record.title)]
    wanted = [norm(record.title)] + [p for p in parts if len(p.split()) >= 4]
    return same_title(ref, record) or any(w and w.replace(" ", "") in raw for w in wanted)


def compare(ref: Reference, record: Record) -> Match:
    year_ok = None
    if ref.year and record.year:
        year_ok = record.year - 1 <= ref.year <= max(record.year, record.year_last or 0) + 1
    return Match(record, title_similarity(record.title, ref), authors_agree(record.authors, ref), year_ok)
