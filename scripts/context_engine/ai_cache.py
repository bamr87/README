"""
The completion cache: model-written prose kept under the hash of its input
(ADR 0005 § 1, refactor R3).

A card's essence and the apex overview are written by a model only when a
provider is configured. Without a cache, a build with no provider replaced
that prose with heuristic text, so the committed cards swung between the two
with whichever machine built last. The cache keeps each completion beside the
SHA-256 of the exact prompt that produced it (system prompt, user prompt and
token cap), in `context/enrich/distill.json`, which is committed:

  - a build whose input is unchanged reuses the completion and makes no call,
    with or without a provider, so a keyless rebuild reproduces a keyed one;
  - an input that moved (a fact changed) misses, so stale prose is never
    served for a changed project: the build falls back to the heuristic text
    until a provider writes it again;
  - a provider reuses only its own completions (`provider:model@revision`),
    so switching models rewrites the prose instead of mixing it.

The cache is untrusted on the way back in: callers screen a cached
completion exactly as they screen a fresh one, so a hand-edited entry cannot
smuggle text past the injection screen. Only a build with a provider writes
the file, and only when an entry changed; entries for items the build did not
ask for are dropped then.
"""

import hashlib
import json
from pathlib import Path
from typing import Dict, Optional, Set

from . import config


def cache_key(system: str, prompt: str, max_tokens: int) -> str:
    """The key of one completion: everything that decides what a model is asked."""
    digest = hashlib.sha256()
    for part in (system, prompt, str(max_tokens)):
        digest.update(part.encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()[:16]


class CompletionCache:
    """One JSON file of `{item: {key, provider, model, text}}`, sorted for stable diffs."""

    def __init__(self, path: Optional[Path] = None):
        # Resolved when the cache opens, so a test that points config at a
        # fixture keeps the build out of the repository's own context/.
        self.path = path or config.DISTILL_CACHE_PATH
        path = self.path
        self.entries: Dict[str, Dict[str, str]] = {}
        self._seen: Set[str] = set()
        self._dirty = False
        self.hits = 0
        self.stored = 0
        if path.is_file():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
            except ValueError as exc:
                print(f"[cache] ignoring unreadable {path.name}: {exc}")
                loaded = {}
            if isinstance(loaded, dict):
                self.entries = {str(item): entry for item, entry in loaded.items()
                                if isinstance(entry, dict)}

    def lookup(self, item: str, key: str, identity: Optional[str] = None) -> Optional[Dict[str, str]]:
        """The cached completion for `item` if its key matches (and, given an
        `identity`, it came from that provider and model), else None."""
        self._seen.add(item)
        entry = self.entries.get(item)
        if not entry or entry.get("key") != key or not isinstance(entry.get("text"), str):
            return None
        if identity is not None and f"{entry.get('provider')}:{entry.get('model')}" != identity:
            return None
        self.hits += 1
        return entry

    def store(self, item: str, key: str, text: str, provider: str, model: str) -> None:
        self._seen.add(item)
        entry = {"key": key, "provider": provider, "model": model, "text": text}
        if self.entries.get(item) != entry:
            self.entries[item] = entry
            self._dirty = True
        self.stored += 1

    def save(self) -> bool:
        """Write the file if an entry changed; returns whether it wrote."""
        if not self._dirty:
            return False
        kept = {item: self.entries[item] for item in sorted(self.entries) if item in self._seen}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(kept, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                             encoding="utf-8")
        self._dirty = False
        return True
