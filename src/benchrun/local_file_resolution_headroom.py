from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any, Mapping, Sequence


FILE_REFERENCE = re.compile(
    r"(?<![A-Za-z0-9_.-])(?:\./)?[A-Za-z0-9_.-]+(?:[\\/][A-Za-z0-9_.-]+)*\.txt\b",
    re.IGNORECASE,
)
WINDOWS_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")


def compile_unique_suffix_evidence(
    *, prompt: str, state_setup: Mapping[str, Any]
) -> str | None:
    """Compile one existing file selected by a safe unique public suffix."""
    references = FILE_REFERENCE.findall(prompt)
    if len(references) != 1:
        return None
    files = state_setup.get("files", [])
    paths = [str(file.get("path") or "") for file in files]
    resolved = resolve_unique_suffix(references[0], paths)
    if resolved is None:
        return None
    matches = [file for file in files if str(file.get("path") or "") == resolved]
    if len(matches) != 1:
        return None
    return f"Local file {resolved}:\n{str(matches[0].get('content') or '')}"


def resolve_unique_suffix(reference: str, existing_paths: Sequence[str]) -> str | None:
    """Resolve a safe relative reference to exactly one existing normalized path."""
    if not reference or WINDOWS_ABSOLUTE.match(reference.strip()):
        return None
    normalized = _normalize(reference)
    if normalized is None:
        return None
    matches = []
    for path in existing_paths:
        candidate = _normalize(path)
        if candidate is None:
            continue
        if candidate == normalized or candidate.endswith("/" + normalized):
            matches.append(path)
    return matches[0] if len(matches) == 1 else None


def _normalize(value: str) -> str | None:
    text = value.strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    path = PurePosixPath(text)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        return None
    return str(path).casefold()
