"""Paragraph splitting, tokenization and shingle hashing helpers."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Iterator

WORD_RE = re.compile(r"[a-z0-9][a-z0-9']*")
PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")
TEXT_SUFFIXES = (".md", ".txt", ".rst")


def normalize(text: str) -> str:
    """Lowercase text and collapse runs of whitespace."""
    return " ".join(text.lower().split())


def tokenize(text: str) -> list[str]:
    """Split normalized text into lowercase word tokens."""
    return WORD_RE.findall(normalize(text))


def split_paragraphs(text: str) -> list[str]:
    """Split a document into non-empty paragraphs on blank lines."""
    body = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = PARAGRAPH_SPLIT_RE.split(body)
    return [part.strip() for part in parts if part.strip()]


def shingle_hashes(tokens: list[str], size: int) -> set[str]:
    """Hash every sliding window of ``size`` tokens with BLAKE2b."""
    if size < 1:
        raise ValueError("shingle size must be at least 1")
    if len(tokens) < size:
        return set()
    hashes = set()
    last_start = len(tokens) - size
    for start in range(last_start + 1):
        window = " ".join(tokens[start:start + size])
        digest = hashlib.blake2b(window.encode("utf-8"), digest_size=8)
        hashes.add(digest.hexdigest())
    return hashes


def jaccard(left: set[str], right: set[str]) -> float:
    """Return the Jaccard similarity of two shingle sets."""
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    union = len(left | right)
    return len(left & right) / union if union else 0.0


def iter_documents(root: Path) -> Iterator[Path]:
    """Yield text files below ``root`` in sorted path order."""
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def read_paragraphs(path: Path) -> Iterator[tuple[int, str]]:
    """Yield ``(index, text)`` pairs for each paragraph in a file."""
    body = path.read_text(encoding="utf-8", errors="replace")
    for index, paragraph in enumerate(split_paragraphs(body)):
        yield index, paragraph
