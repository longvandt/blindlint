"""Recognise the venue a reference names, so it can be compared with the venues a paper was published at.

Venue strings come in many spellings ("NeurIPS", "Advances in Neural Information Processing Systems 36", "NIPS",
"Proc. of the 37th Conference on Neural Information Processing Systems"). `venue_key()` maps the ones it knows to
one key and returns None for everything else, so the venue check only speaks when both sides are recognised.
"""

from __future__ import annotations

import re

from .match import norm

PREPRINT = "preprint"

# key -> pattern on the normalised venue string (lower case, letters and digits only, single spaces).
# Order matters: more specific patterns (Findings, workshops) come before the main conference.
_PATTERNS: list[tuple[str, str]] = [
    (PREPRINT, r"\b(arxiv|corr|biorxiv|medrxiv|ssrn|preprint|openreview preprint|techrxiv|research square)\b"),
    ("workshop", r"\b(workshop|wksp|symposium on [a-z ]+ workshop)\b"),
    ("findings-acl", r"\bfindings\b"),
    ("tacl", r"\b(tacl|transactions of the association for computational linguistics)\b"),
    ("neurips", r"\b(neurips|nips|neural information processing systems|neural inf process syst)\b"),
    ("icml", r"\b(icml|international conference on machine learning|int conf mach learn)\b"),
    ("iclr", r"\b(iclr|learning representations|learn represent)\b"),
    ("cvpr", r"\b(cvpr|computer vision and pattern recognition|comput vis pattern recognit)\b"),
    ("iccv", r"\b(iccv|international conference on computer vision|int conf comput vis)\b"),
    ("eccv", r"\b(eccv|european conference on computer vision|eur conf comput vis)\b"),
    ("wacv", r"\b(wacv|winter conference on applications of computer vision)\b"),
    ("emnlp", r"\b(emnlp|empirical methods in natural language processing)\b"),
    ("naacl", r"\b(naacl|north american chapter of the association for computational linguistics)\b"),
    ("eacl", r"\b(eacl|european chapter of the association for computational linguistics)\b"),
    ("coling", r"\b(coling|international conference on computational linguistics)\b"),
    (
        "acl",
        r"\b(acl|annual meeting of the association for computational linguistics|association for computational linguistics)\b",
    ),
    ("aaai", r"\b(aaai|conference on artificial intelligence)\b"),
    ("ijcai", r"\b(ijcai|international joint conference on artificial intelligence)\b"),
    ("kdd", r"\b(kdd|knowledge discovery and data mining)\b"),
    ("www", r"^www$|\b(the web conference|world wide web conference|www \d{2,4}|acm web conference)\b"),
    ("sigir", r"\b(sigir|research and development in information retrieval)\b"),
    ("uai", r"\b(uai|uncertainty in artificial intelligence)\b"),
    ("aistats", r"\b(aistats|artificial intelligence and statistics)\b"),
    ("colt", r"\b(colt|conference on learning theory)\b"),
    ("corl", r"\b(corl|conference on robot learning)\b"),
    ("icra", r"\b(icra|international conference on robotics and automation)\b"),
    ("iros", r"\b(iros|intelligent robots and systems)\b"),
    ("interspeech", r"\binterspeech\b"),
    ("icassp", r"\b(icassp|acoustics speech and signal processing)\b"),
    ("miccai", r"\b(miccai|medical image computing and computer assisted intervention)\b"),
    ("tmlr", r"\b(tmlr|transactions on machine learning research)\b"),
    ("jmlr", r"\b(jmlr|journal of machine learning research|j mach learn res)\b"),
    ("tpami", r"\b(tpami|pami|pattern analysis and machine intelligence|pattern anal mach intell)\b"),
    ("ijcv", r"\b(ijcv|international journal of computer vision)\b"),
    ("tip", r"\b(transactions on image processing)\b"),
    ("tnnls", r"\b(tnnls|transactions on neural networks and learning systems)\b"),
    ("nature", r"^nature$"),
    ("science", r"^science$"),
    ("pnas", r"\b(pnas|proceedings of the national academy of sciences)\b"),
]
_COMPILED = [(k, re.compile(p)) for k, p in _PATTERNS]
_JOURNAL_KEYS = {"tacl", "tmlr", "jmlr", "tpami", "ijcv", "tip", "tnnls", "nature", "science", "pnas"}


def venue_key(venue: str | None) -> str | None:
    """The key of a venue this module knows, or None."""
    if not venue:
        return None
    v = norm(venue)
    if not v:
        return None
    for key, pat in _COMPILED:
        if pat.search(v):
            return key
    return None


def is_journal(key: str | None) -> bool:
    return key in _JOURNAL_KEYS


# Month a venue usually meets or publishes, to tell whether dblp can be expected to list it already.
MONTH = {"aaai": 2, "iclr": 5, "www": 5, "cvpr": 6, "naacl": 6, "icml": 7, "acl": 7, "sigir": 7, "ijcai": 8,
         "kdd": 8, "uai": 8, "eccv": 10, "iccv": 10, "emnlp": 11, "corl": 11, "neurips": 12, "aistats": 5, "colt": 7}  # fmt: skip

_FILLER = {"proceedings", "proc", "of", "the", "on", "in", "and", "for", "conference", "conf", "international", "int",
           "annual", "meeting", "journal", "j", "transactions", "trans", "ieee", "acm", "cvf", "symposium", "workshop",
           "advances", "adv", "st", "nd", "rd", "th", "volume", "vol"}  # fmt: skip


def venue_words(venue: str | None) -> set[str]:
    """The words of a venue name that tell venues apart: no years, numbers or words every venue has."""
    return {w for w in norm(venue or "").split() if w not in _FILLER and not w.isdigit() and len(w) > 1}
