"""
Words: how the card index and the feature catalog cut text and queries into terms.

One tokenizer for the text and for the question, so a word that is indexed is a
word that can be asked for. Common English words are dropped from both. The
standard library alone: the MCP server imports this (PRD NFR3).
"""

import re
from typing import List

# Words that say nothing about a subject. Also the section index's (sections.py).
STOPWORDS = frozenset(
    "a about an and are as at be by can do does for from has have how i if in "
    "into is it its me my of on or our should that the their them then there "
    "these this to was we what when where which who why will with you your".split())
# On every card and most pages of this corpus.
_CORPUS_STOPWORDS = frozenset(
    "all docs documentation file files generated md not one per".split())

_TOKEN = re.compile(r"[a-z0-9][a-z0-9_./-]*")
_PART = re.compile(r"[._/-]+")


def tokens(text: str) -> List[str]:
    """
    The terms of `text`, in order: each word of two characters or more, and for
    a compound (`double-entry`, `mcp/server.py`) its parts as well.
    """
    found: List[str] = []
    for raw in _TOKEN.findall(text.lower()):
        word = raw.strip("._/-")
        parts = [part for part in _PART.split(word) if part]
        for term in ([word] if len(parts) < 2 else [word, *parts]):
            if len(term) >= 2 and term not in STOPWORDS and term not in _CORPUS_STOPWORDS:
                found.append(term)
    return found
