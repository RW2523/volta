"""Deterministic-first rules evaluation (`architecture.md` §6.9)."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RuleRow, RuleSetRow
from app.repositories.session_rule_sets import load_rules_for_evaluation


@dataclass(frozen=True)
class RuleMatch:
    rule_id: str
    rule_set_id: str
    rule_set_name: str
    pattern: str
    severity: str
    priority: int
    explanation: str
    suggestion: str | None


def _match_text(rule: RuleRow, text: str) -> bool:
    t = text or ""
    if rule.match_type == "regex":
        try:
            return re.search(rule.pattern, t, re.IGNORECASE | re.DOTALL) is not None
        except re.error:
            return False
    return rule.pattern.lower() in t.lower()


def evaluate_text_against_rules(
    bundles: list[tuple[int, RuleSetRow, list[RuleRow]]],
    text: str,
) -> tuple[list[RuleMatch], bool]:
    """
    Evaluate statement against ordered rule sets.
    Returns (matches, suggest_rules_plus_rag) — escalation when strong rule hit without RAG context.
    """
    matches: list[RuleMatch] = []
    suggest_escalate = False
    for _order, rs, rules in bundles:
        for rule in rules:
            if not _match_text(rule, text):
                continue
            matches.append(
                RuleMatch(
                    rule_id=str(rule.id),
                    rule_set_id=str(rs.id),
                    rule_set_name=rs.name,
                    pattern=rule.pattern,
                    severity=rule.severity,
                    priority=rule.priority,
                    explanation=rule.explanation or f"Matched pattern `{rule.pattern}`.",
                    suggestion=rule.suggestion,
                )
            )
            if rule.severity in ("block", "warn"):
                suggest_escalate = True
    return matches, suggest_escalate


async def evaluate_for_session(
    db: AsyncSession,
    session_id: uuid.UUID,
    text: str,
) -> tuple[list[RuleMatch], bool]:
    bundles = await load_rules_for_evaluation(db, session_id)
    return evaluate_text_against_rules(bundles, text)


def matches_to_json(matches: list[RuleMatch]) -> list[dict[str, Any]]:
    return [
        {
            "rule_id": m.rule_id,
            "rule_set_id": m.rule_set_id,
            "rule_set_name": m.rule_set_name,
            "pattern": m.pattern,
            "severity": m.severity,
            "priority": m.priority,
            "explanation": m.explanation,
            "suggestion": m.suggestion,
        }
        for m in matches
    ]
