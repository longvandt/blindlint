"""Optional preflight.toml configuration.

venue = "iclr"                # or max_pages = 9
identity = ["Jane Doe", "Example University", "janedoe"]
allow_urls = ["github.com/pytorch/"]
ignore = ["ANON002"]

online = true                 # look references up (CITE rules); same as --online
contact = "you@example.org"   # optional: sent to Crossref/OpenAlex for their faster "polite" pool
ignore_refs = ["smith2020book"]   # BibTeX keys or title fragments not to look up
citation_sources = ["crossref", "dblp", "semanticscholar", "openalex", "arxiv"]
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

DEFAULT_NAMES = ("preflight.toml", ".preflight.toml")


@dataclass
class Config:
    venue: str | None = None
    max_pages: int | None = None
    identity: list[str] = field(default_factory=list)
    allow_urls: list[str] = field(default_factory=list)
    ignore: list[str] = field(default_factory=list)
    online: bool = False
    contact: str | None = None
    ignore_refs: list[str] = field(default_factory=list)
    citation_sources: list[str] = field(default_factory=list)


KEYS = {"venue", "max_pages", "identity", "allow_urls", "ignore", "online", "contact", "ignore_refs", "citation_sources"}


class ConfigError(Exception):
    pass


def find_config(start: Path) -> Path | None:
    for d in [start, *start.parents]:
        for name in DEFAULT_NAMES:
            if (d / name).is_file():
                return d / name
    return None


def load_config(path: Path | None) -> Config:
    if path is None:
        return Config()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ConfigError(f"{path}: {e}") from e
    unknown = set(data) - KEYS
    if unknown:
        raise ConfigError(f"{path}: unknown keys {sorted(unknown)}")

    def str_list(key: str) -> list[str]:
        v = data.get(key, [])
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            raise ConfigError(f"{path}: {key} must be a list of strings")
        return v

    max_pages = data.get("max_pages")
    if max_pages is not None and not isinstance(max_pages, int):
        raise ConfigError(f"{path}: max_pages must be an integer")
    online = data.get("online", False)
    if not isinstance(online, bool):
        raise ConfigError(f"{path}: online must be true or false")
    contact = data.get("contact")
    if contact is not None and not isinstance(contact, str):
        raise ConfigError(f"{path}: contact must be a string")
    from .citations.sources import SOURCE_KEYS

    sources = str_list("citation_sources")
    bad = [s for s in sources if s not in SOURCE_KEYS]
    if bad:
        raise ConfigError(f"{path}: unknown citation_sources {bad}; choose from {list(SOURCE_KEYS)}")
    return Config(
        venue=data.get("venue"),
        max_pages=max_pages,
        identity=str_list("identity"),
        allow_urls=str_list("allow_urls"),
        ignore=str_list("ignore"),
        online=online,
        contact=contact,
        ignore_refs=str_list("ignore_refs"),
        citation_sources=sources,
    )
