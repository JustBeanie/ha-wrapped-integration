"""Bounded context ancestry shared by SQL and history-helper providers."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

MAX_DEPTH = 16


@dataclass(frozen=True, slots=True)
class ContextNode:
    """Only the context fields needed for causality, not event payloads."""

    user_id: str | None = None
    parent_id: str | None = None
    automation: bool = False
    ambiguous: bool = False


@dataclass(frozen=True, slots=True)
class Attribution:
    """Unknown ancestry is distinct from a physical/device-originated change."""

    cause: str
    user_id: str | None = None


UNKNOWN = Attribution("unknown")
DEVICE = Attribution("device")
AUTOMATION = Attribution("automation")


class ContextResolver:
    """Batch-load missing ancestors, caching only for the current short query chunk."""

    def __init__(self, load: Callable[[set[str]], dict[str, ContextNode]]) -> None:
        """Accept a metadata-only loader, which also permits pure attribution tests."""
        self._load = load
        self.nodes: dict[str, ContextNode | None] = {}

    def prime(self, ids: Iterable[str]) -> None:
        """Walk at most sixteen generations, fetching each context once per chunk."""
        pending = set(ids) - self.nodes.keys()
        for _ in range(MAX_DEPTH):
            if not pending:
                return
            found = self._load(pending)
            self.nodes.update((key, found.get(key)) for key in pending)
            pending = {
                node.parent_id
                for node in found.values()
                if node.parent_id and node.parent_id not in self.nodes
            }

    def resolve(
        self, context_id: str | None, user_id: str | None, parent_id: str | None
    ) -> Attribution:
        """Credit automation ancestors before users; never guess through a broken chain."""
        if not context_id:
            return UNKNOWN if parent_id else Attribution("user", user_id) if user_id else DEVICE
        seen: set[str] = set()
        candidate_user = user_id
        current: str | None = context_id
        for depth in range(MAX_DEPTH):
            if current is None or current in seen:
                break
            seen.add(current)
            node = self.nodes.get(current)
            if depth == 0 and node is None:
                node = ContextNode(user_id, parent_id)
            if node is None or node.ambiguous:
                break
            if node.automation:
                return AUTOMATION
            if candidate_user and node.user_id and candidate_user != node.user_id:
                break
            candidate_user = candidate_user or node.user_id
            if node.parent_id is None:
                return Attribution("user", candidate_user) if candidate_user else DEVICE
            current = node.parent_id
        return UNKNOWN


def merge_node(existing: ContextNode | None, incoming: ContextNode) -> ContextNode:
    """Multiple rows may share a context; conflicting ancestry must fail closed."""
    if existing is None:
        return incoming
    conflicting = bool(
        existing.user_id and incoming.user_id and existing.user_id != incoming.user_id
    ) or bool(
        existing.parent_id and incoming.parent_id and existing.parent_id != incoming.parent_id
    )
    return ContextNode(
        existing.user_id or incoming.user_id,
        existing.parent_id or incoming.parent_id,
        existing.automation or incoming.automation,
        existing.ambiguous or incoming.ambiguous or conflicting,
    )
