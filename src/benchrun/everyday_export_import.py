from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
import hashlib
import io
import json
import math
from pathlib import Path
import re
from statistics import median
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from benchrun.everyday_scorecard import (
    require_private_path_when_in_repo,
    sensitive_material_labels,
)


SourceFormat = Literal["auto", "json", "jsonl", "csv", "html", "text"]
_USER_ROLES = {"user", "human"}
_ROLE_KEYS = ("role", "sender", "author")
_TEXT_KEYS = ("content", "text", "message", "body")
_TIME_KEYS = ("create_time", "created_at", "timestamp", "updated_at")
_CODING_PATTERN = re.compile(
    r"(?i)\b(?:code|coding|function|class|bug|compile|build|repository|repo|"
    r"pull request|docker|python|javascript|typescript|c#|\.net|sql|api|commit)\b"
)
_BENCHMARK_PATTERN = re.compile(
    r"(?i)\b(?:benchmark|benchmax|mmlu|scorecard|eval(?:uation)?|test suite|holdout)\b"
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ImportedCandidate(StrictModel):
    schema_version: Literal[1] = 1
    source_ordinal: int = Field(ge=1)
    conversation_ordinal: int = Field(ge=1)
    message_ordinal: int = Field(ge=1)
    created_at: str | None = None
    text: str = Field(min_length=1)
    source_format: str
    sensitive_hints: list[str] = Field(default_factory=list)
    scope_hints: list[str] = Field(default_factory=list)
    owner_reviewed: Literal[False] = False


@dataclass(frozen=True)
class _Message:
    conversation: int
    ordinal: int
    text: str
    created_at: str | None
    external_id: str | None = None


def import_user_export(
    *,
    source: Path,
    candidates_out: Path,
    summary_out: Path,
    source_format: SourceFormat = "auto",
    owner_confirmed_export: bool,
) -> dict[str, Any]:
    if not owner_confirmed_export:
        raise ValueError("import requires explicit --owner-confirmed-export consent")
    require_private_path_when_in_repo(candidates_out)
    raw = source.read_bytes()
    detected = _detect_format(source, raw, source_format)
    messages = _parse_messages(raw, detected)
    messages = _deduplicate_and_sort(messages)
    if not messages:
        raise ValueError("no explicitly user-authored messages were found")

    candidates = [
        ImportedCandidate(
            source_ordinal=index,
            conversation_ordinal=message.conversation,
            message_ordinal=message.ordinal,
            created_at=message.created_at,
            text=message.text,
            source_format=detected,
            sensitive_hints=sensitive_material_labels(message.text),
            scope_hints=_scope_hints(message.text),
        )
        for index, message in enumerate(messages, 1)
    ]
    candidates_out.parent.mkdir(parents=True, exist_ok=True)
    candidates_out.write_text(
        "\n".join(candidate.model_dump_json() for candidate in candidates) + "\n",
        encoding="utf-8",
    )
    output_sha = hashlib.sha256(candidates_out.read_bytes()).hexdigest()
    summary = _build_summary(source.suffix, raw, detected, candidates, output_sha)
    _assert_content_free_summary(summary, candidates)
    summary_out.parent.mkdir(parents=True, exist_ok=True)
    summary_out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def _detect_format(source: Path, raw: bytes, requested: SourceFormat) -> str:
    if requested != "auto":
        return requested
    suffix = source.suffix.casefold()
    if suffix == ".jsonl":
        return "jsonl"
    if suffix == ".json":
        return "json"
    if suffix == ".csv":
        return "csv"
    if suffix in {".html", ".htm"}:
        return "html"
    if suffix in {".txt", ".md"}:
        return "text"
    prefix = raw.lstrip()[:1]
    if prefix in {b"[", b"{"}:
        return "json"
    raise ValueError("could not detect export format; pass --source-format explicitly")


def _parse_messages(raw: bytes, source_format: str) -> list[_Message]:
    text = raw.decode("utf-8-sig")
    if source_format == "json":
        return _parse_json(json.loads(text))
    if source_format == "jsonl":
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
        return _parse_generic_json(rows)
    if source_format == "csv":
        return _parse_csv(text)
    if source_format == "html":
        parser = _UserHtmlParser()
        parser.feed(text)
        return parser.messages
    if source_format == "text":
        return _parse_role_marked_text(text)
    raise ValueError(f"unsupported source format: {source_format}")


def _parse_json(payload: Any) -> list[_Message]:
    conversations = payload if isinstance(payload, list) else [payload]
    if any(isinstance(item, dict) and "mapping" in item for item in conversations):
        return _parse_chatgpt(conversations)
    if any(isinstance(item, dict) and "chat_messages" in item for item in conversations):
        return _parse_claude(conversations)
    return _parse_generic_json(payload)


def _parse_chatgpt(conversations: list[Any]) -> list[_Message]:
    messages: list[_Message] = []
    for conversation_index, conversation in enumerate(conversations, 1):
        if not isinstance(conversation, dict) or not isinstance(conversation.get("mapping"), dict):
            continue
        mapping = conversation["mapping"]
        node_ids = _active_chatgpt_path(mapping, conversation.get("current_node"))
        if not node_ids:
            node_ids = sorted(
                mapping,
                key=lambda key: _time_sort_value(
                    ((mapping.get(key) or {}).get("message") or {}).get("create_time")
                ),
            )
        ordinal = 0
        for node_id in node_ids:
            node = mapping.get(node_id) or {}
            message = node.get("message") or {}
            if _role_value(message.get("author")) not in _USER_ROLES:
                continue
            text = _content_text(message.get("content"))
            if not text:
                continue
            ordinal += 1
            messages.append(
                _Message(
                    conversation=conversation_index,
                    ordinal=ordinal,
                    text=text,
                    created_at=_normalize_time(message.get("create_time")),
                    external_id=str(message.get("id") or node_id),
                )
            )
    return messages


def _active_chatgpt_path(mapping: dict[str, Any], current_node: Any) -> list[str]:
    if not isinstance(current_node, str) or current_node not in mapping:
        return []
    reversed_path: list[str] = []
    seen: set[str] = set()
    node_id: str | None = current_node
    while node_id and node_id in mapping and node_id not in seen:
        seen.add(node_id)
        reversed_path.append(node_id)
        parent = (mapping.get(node_id) or {}).get("parent")
        node_id = parent if isinstance(parent, str) else None
    return list(reversed(reversed_path))


def _parse_claude(conversations: list[Any]) -> list[_Message]:
    messages: list[_Message] = []
    for conversation_index, conversation in enumerate(conversations, 1):
        if not isinstance(conversation, dict):
            continue
        ordinal = 0
        for raw_message in conversation.get("chat_messages") or []:
            if not isinstance(raw_message, dict):
                continue
            if _role_value(raw_message.get("sender") or raw_message.get("role")) not in _USER_ROLES:
                continue
            text = _content_text(
                raw_message.get("text") or raw_message.get("content") or raw_message.get("message")
            )
            if not text:
                continue
            ordinal += 1
            messages.append(
                _Message(
                    conversation=conversation_index,
                    ordinal=ordinal,
                    text=text,
                    created_at=_first_time(raw_message),
                    external_id=_string_or_none(raw_message.get("uuid") or raw_message.get("id")),
                )
            )
    return messages


def _parse_generic_json(payload: Any) -> list[_Message]:
    messages: list[_Message] = []

    def visit(value: Any, conversation: int = 1) -> None:
        if isinstance(value, list):
            for child in value:
                visit(child, conversation)
            return
        if not isinstance(value, dict):
            return
        role = next((_role_value(value.get(key)) for key in _ROLE_KEYS if key in value), None)
        if role is not None:
            if role in _USER_ROLES:
                text = next(
                    (_content_text(value.get(key)) for key in _TEXT_KEYS if value.get(key)),
                    "",
                )
                if text:
                    messages.append(
                        _Message(
                            conversation=conversation,
                            ordinal=len(messages) + 1,
                            text=text,
                            created_at=_first_time(value),
                            external_id=_string_or_none(value.get("id") or value.get("uuid")),
                        )
                    )
            return
        for child in value.values():
            visit(child, conversation)

    visit(payload)
    return messages


def _parse_csv(text: str) -> list[_Message]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV export has no header")
    columns = {name.casefold(): name for name in reader.fieldnames}
    role_column = next((columns[key] for key in _ROLE_KEYS if key in columns), None)
    text_column = next((columns[key] for key in _TEXT_KEYS if key in columns), None)
    if role_column is None or text_column is None:
        raise ValueError("CSV requires a role/sender/author and content/text/message/body column")
    time_column = next((columns[key] for key in _TIME_KEYS if key in columns), None)
    messages: list[_Message] = []
    for row_index, row in enumerate(reader, 1):
        if _role_value(row.get(role_column)) not in _USER_ROLES:
            continue
        content = _clean_text(row.get(text_column))
        if not content:
            continue
        messages.append(
            _Message(
                conversation=1,
                ordinal=row_index,
                text=content,
                created_at=_normalize_time(row.get(time_column)) if time_column else None,
            )
        )
    return messages


class _UserHtmlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.messages: list[_Message] = []
        self._capture_depth = 0
        self._capture_tag: str | None = None
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._capture_depth:
            self._capture_depth += 1
            return
        attributes = {key.casefold(): (value or "").casefold() for key, value in attrs}
        role = attributes.get("data-message-author-role")
        test_id = attributes.get("data-testid", "")
        classes = set(attributes.get("class", "").split())
        if (
            role == "user"
            or "user-message" in test_id
            or classes
            & {
                "user-message",
                "human-message",
            }
        ):
            self._capture_depth = 1
            self._capture_tag = tag
            self._parts = []

    def handle_endtag(self, tag: str) -> None:
        if not self._capture_depth:
            return
        self._capture_depth -= 1
        if self._capture_depth == 0 and tag == self._capture_tag:
            text = _clean_text(" ".join(self._parts))
            if text:
                ordinal = len(self.messages) + 1
                self.messages.append(_Message(1, ordinal, text, None))
            self._capture_tag = None
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._capture_depth:
            self._parts.append(data)


def _parse_role_marked_text(text: str) -> list[_Message]:
    marker = re.compile(r"(?im)^\s*(user|human|assistant|system|tool)\s*:\s*")
    matches = list(marker.finditer(text))
    if not matches:
        raise ValueError("plain text requires explicit User: or Human: role markers")
    messages: list[_Message] = []
    for index, match in enumerate(matches):
        role = match.group(1).casefold()
        if role not in _USER_ROLES:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        content = _clean_text(text[match.end() : end])
        if content:
            ordinal = len(messages) + 1
            messages.append(_Message(1, ordinal, content, None))
    return messages


def _deduplicate_and_sort(messages: list[_Message]) -> list[_Message]:
    unique: list[_Message] = []
    seen: set[tuple[Any, ...]] = set()
    for message in messages:
        if message.external_id:
            key = (message.conversation, "id", message.external_id)
        else:
            key = (
                message.conversation,
                "content",
                message.created_at,
                " ".join(message.text.split()).casefold(),
            )
        if key in seen:
            continue
        seen.add(key)
        unique.append(message)
    return sorted(
        unique,
        key=lambda message: (
            _time_sort_value(message.created_at),
            message.conversation,
            message.ordinal,
        ),
    )


def _build_summary(
    source_extension: str,
    raw: bytes,
    detected: str,
    candidates: list[ImportedCandidate],
    output_sha: str,
) -> dict[str, Any]:
    lengths = [len(candidate.text) for candidate in candidates]
    timestamps = [candidate.created_at for candidate in candidates if candidate.created_at]
    sensitive = Counter(label for candidate in candidates for label in candidate.sensitive_hints)
    scope = Counter(label for candidate in candidates for label in candidate.scope_hints)
    return {
        "schema_version": 1,
        "source_extension": source_extension.casefold(),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "source_format": detected,
        "candidate_output_sha256": output_sha,
        "user_message_count": len(candidates),
        "conversation_count": len({candidate.conversation_ordinal for candidate in candidates}),
        "created_at_min": min(timestamps) if timestamps else None,
        "created_at_max": max(timestamps) if timestamps else None,
        "lengths": {
            "min": min(lengths),
            "median": int(round(median(lengths))),
            "p95": _percentile(lengths, 0.95),
            "max": max(lengths),
        },
        "sensitive_hint_counts": dict(sorted(sensitive.items())),
        "scope_hint_counts": dict(sorted(scope.items())),
        "owner_confirmed_export": True,
        "owner_review_complete": False,
        "ready_for_scorecard": False,
        "message_text_included": False,
        "next_step": "Review and de-identify private candidates before scorecard intake.",
    }


def _assert_content_free_summary(
    summary: dict[str, Any], candidates: list[ImportedCandidate]
) -> None:
    allowed_keys = {
        "schema_version",
        "source_extension",
        "source_sha256",
        "source_format",
        "candidate_output_sha256",
        "user_message_count",
        "conversation_count",
        "created_at_min",
        "created_at_max",
        "lengths",
        "sensitive_hint_counts",
        "scope_hint_counts",
        "owner_confirmed_export",
        "owner_review_complete",
        "ready_for_scorecard",
        "message_text_included",
        "next_step",
    }
    if set(summary) != allowed_keys:
        raise ValueError("preview summary has an unexpected field")
    serialized = json.dumps(summary, sort_keys=True)
    for candidate in candidates:
        if candidate.text and candidate.text in serialized:
            raise ValueError("preview summary contains private message text")


def _scope_hints(text: str) -> list[str]:
    hints = []
    if _CODING_PATTERN.search(text):
        hints.append("possible_coding_out_of_scope")
    if _BENCHMARK_PATTERN.search(text):
        hints.append("possible_benchmark_administration")
    return hints


def _role_value(value: Any) -> str | None:
    if isinstance(value, dict):
        value = value.get("role") or value.get("name") or value.get("type")
    if not isinstance(value, str):
        return None
    return value.strip().casefold() or None


def _content_text(value: Any) -> str:
    if isinstance(value, str):
        return _clean_text(value)
    if isinstance(value, list):
        return _clean_text("\n".join(_content_text(item) for item in value))
    if isinstance(value, dict):
        for key in ("parts", "text", "content", "value"):
            if key in value:
                return _content_text(value[key])
    return ""


def _clean_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.replace("\x00", "").strip()


def _first_time(value: dict[str, Any]) -> str | None:
    for key in _TIME_KEYS:
        if key in value:
            normalized = _normalize_time(value[key])
            if normalized:
                return normalized
    return None


def _normalize_time(value: Any) -> str | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return datetime.fromtimestamp(float(value), timezone.utc).isoformat().replace("+00:00", "Z")
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except ValueError:
        return None


def _time_sort_value(value: Any) -> tuple[int, str]:
    normalized = _normalize_time(value)
    return (0, normalized) if normalized else (1, "")


def _string_or_none(value: Any) -> str | None:
    return str(value) if value not in (None, "") else None


def _percentile(values: list[int], percentile: float) -> int:
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]
