from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


def _resolve_sources_path() -> Path:
    for p in Path(__file__).resolve().parents:
        candidate = p / "tax_rules/sources/approved_sources_ty2026_27.json"
        if candidate.is_file():
            return candidate
    for candidate in [
        Path("/app/tax_rules/sources/approved_sources_ty2026_27.json"),
        Path.cwd() / "tax_rules/sources/approved_sources_ty2026_27.json",
    ]:
        if candidate.is_file():
            return candidate
    return Path("/app/tax_rules/sources/approved_sources_ty2026_27.json")


DEFAULT_SOURCES_PATH = _resolve_sources_path()
TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "in", "on", "of", "to", "for",
    "and", "or", "what", "how", "can", "i", "my", "do", "does", "with", "about",
}


class ApprovedSourceRetriever:
    """Full-text retriever over approved, content-hashed official tax sources."""

    def __init__(self, sources_path: Path | None = None) -> None:
        self._path = sources_path or DEFAULT_SOURCES_PATH
        self._sources: list[dict[str, Any]] = json.loads(self._path.read_text(encoding="utf-8"))

        for source in self._sources:
            digest = hashlib.sha256(source["passage_text"].encode("utf-8")).hexdigest()
            if digest != source["content_hash"]:
                raise ValueError(f"Passage checksum mismatch for {source['source_id']}")

    def list_sources(self) -> list[dict[str, Any]]:
        return list(self._sources)

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        q_tokens = {t for t in TOKEN_RE.findall(query.lower()) if t not in STOPWORDS and len(t) > 1}
        if not q_tokens:
            return []

        scored: list[tuple[int, dict[str, Any]]] = []
        for src in self._sources:
            haystack = " ".join(
                [src["title"], src["passage_text"], " ".join(src.get("tags", []))]
            ).lower()
            h_tokens = set(TOKEN_RE.findall(haystack))
            score = len(q_tokens.intersection(h_tokens))
            # Boost exact tag phrase matches
            for tag in src.get("tags", []):
                if tag.lower() in query.lower():
                    score += 3
            if score > 0:
                scored.append((score, src))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [src for _, src in scored[:top_k]]
