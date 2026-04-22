from __future__ import annotations

import asyncio
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

import app.db.models  # noqa: F401
from app.config import clear_settings_cache
from app.db.models import CorrectionRow
from app.main import create_app
from app.services.review.engine import _origin_badge
from app.services.review.wording import uncertainty_phrase


@pytest.fixture()
def client_db(tmp_path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "p11.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("EXPORT_BASE_PATH", str(tmp_path / "exports"))
    monkeypatch.setenv("QDRANT_URL", "memory")
    clear_settings_cache()
    with TestClient(create_app()) as client:
        yield client


def test_uncertainty_wording_policy() -> None:
    assert "incorrect" in uncertainty_phrase("grounded").lower()
    assert "may be inconsistent" in uncertainty_phrase("partial").lower()
    assert "possible inconsistency" in uncertainty_phrase("weak").lower()


def test_origin_badge_rules_rag_combo() -> None:
    from app.services.rules.engine import RuleMatch

    m = RuleMatch(
        rule_id="r1",
        rule_set_id="s1",
        rule_set_name="X",
        pattern="p",
        severity="warn",
        priority=1,
        explanation="e",
        suggestion=None,
    )
    assert _origin_badge(rules=[m], rag_used=True, transcript_only_signal=False) == "Rules + RAG"
    assert _origin_badge(rules=[m], rag_used=False, transcript_only_signal=False) == "Rules"
    assert _origin_badge(rules=[], rag_used=True, transcript_only_signal=False) == "RAG"
    assert _origin_badge(rules=[], rag_used=False, transcript_only_signal=True) == "Transcript"


def test_session_rule_ordering_in_review(client_db: TestClient) -> None:
    sr = client_db.post("/api/v1/sessions", json={"title": "r11"})
    assert sr.status_code == 201
    sid = sr.json()["id"]

    a = client_db.post(
        "/api/v1/rules",
        json={
            "name": "Set A",
            "rules": [{"pattern": "alpha", "severity": "warn", "priority": 0, "explanation": "has alpha"}],
        },
        headers={"X-Volta-Actor": "t"},
    )
    assert a.status_code == 201, a.text
    id_a = a.json()["id"]
    b = client_db.post(
        "/api/v1/rules",
        json={
            "name": "Set B",
            "rules": [{"pattern": "beta", "severity": "warn", "priority": 0, "explanation": "has beta"}],
        },
        headers={"X-Volta-Actor": "t"},
    )
    assert b.status_code == 201
    id_b = b.json()["id"]

    assert client_db.post(
        f"/api/v1/sessions/{sid}/rules/activate",
        json={"rule_set_id": id_a},
        headers={"X-Volta-Actor": "t"},
    ).status_code == 200
    assert client_db.post(
        f"/api/v1/sessions/{sid}/rules/activate",
        json={"rule_set_id": id_b},
        headers={"X-Volta-Actor": "t"},
    ).status_code == 200

    r = client_db.patch(
        f"/api/v1/sessions/{sid}/rules/order",
        json={"rule_set_ids": [id_b, id_a]},
        headers={"X-Volta-Actor": "t"},
    )
    assert r.status_code == 200

    chk = client_db.post(
        "/api/v1/review/check",
        json={"session_id": sid, "text": "alpha and beta together", "mode": "selection"},
    )
    assert chk.status_code == 200
    body = chk.json()
    rm = body["rule_matches"]
    assert len(rm) >= 2
    assert rm[0]["rule_set_id"] == id_b
    assert rm[1]["rule_set_id"] == id_a


def test_review_verify_persists_corrections(client_db: TestClient) -> None:
    factory = client_db.app.state.async_session_factory
    assert isinstance(factory, async_sessionmaker)

    sr = client_db.post("/api/v1/sessions", json={"title": "v11"})
    sid = sr.json()["id"]
    rs = client_db.post(
        "/api/v1/rules",
        json={
            "name": "Secrets",
            "rules": [
                {
                    "pattern": "hunter2",
                    "severity": "block",
                    "priority": 5,
                    "explanation": "Credential leak",
                    "suggestion": "Redact password.",
                }
            ],
        },
        headers={"X-Volta-Actor": "t"},
    )
    rid = rs.json()["id"]
    assert client_db.post(
        f"/api/v1/sessions/{sid}/rules/activate",
        json={"rule_set_id": rid},
        headers={"X-Volta-Actor": "t"},
    ).status_code == 200

    vr = client_db.post(
        "/api/v1/review/verify",
        json={"session_id": sid, "text": "hunter2 is bad", "mode": "selection", "include_knowledge": False},
        headers={"X-Volta-Actor": "t"},
    )
    assert vr.status_code == 200
    assert len(vr.json().get("cards") or []) == 1

    async def _count() -> int:
        async with factory() as session:
            q = select(CorrectionRow).where(CorrectionRow.session_id == uuid.UUID(sid))
            return len(list((await session.execute(q)).scalars().all()))

    n = asyncio.run(_count())
    assert n >= 1


def test_review_output_structure_cards(client_db: TestClient) -> None:
    sr = client_db.post("/api/v1/sessions", json={"title": "c11"})
    sid = sr.json()["id"]
    rs = client_db.post(
        "/api/v1/rules",
        json={"name": "P", "rules": [{"pattern": "wrongclaim", "severity": "warn", "priority": 1, "explanation": "bad"}]},
        headers={"X-Volta-Actor": "t"},
    )
    rid = rs.json()["id"]
    client_db.post(
        f"/api/v1/sessions/{sid}/rules/activate",
        json={"rule_set_id": rid},
        headers={"X-Volta-Actor": "t"},
    )
    chk = client_db.post(
        "/api/v1/review/check",
        json={"session_id": sid, "text": "wrongclaim in text", "mode": "selection"},
    )
    assert chk.status_code == 200
    cards = chk.json()["cards"]
    assert len(cards) == 1
    c0 = cards[0]
    for k in (
        "flagged_statement",
        "reason",
        "suggested_correction",
        "evidence_status",
        "explanation",
        "origin_badge",
        "confidence",
        "citations",
        "category",
        "rule_matches",
        "escalate_suggestion",
    ):
        assert k in c0
    assert c0["origin_badge"] == "Rules"
    assert "may be inconsistent" in c0["explanation"].lower() or "incorrect" in c0["explanation"].lower()


def test_transcript_mode_origin_badge(client_db: TestClient) -> None:
    sr = client_db.post("/api/v1/sessions", json={"title": "t11"})
    sid = sr.json()["id"]
    chk = client_db.post(
        "/api/v1/review/check",
        json={
            "session_id": sid,
            "text": "revenue was 99 million",
            "mode": "transcript",
            "transcript_context": "Earlier revenue was 12 million",
        },
    )
    assert chk.status_code == 200
    cards = chk.json()["cards"]
    assert len(cards) >= 1
    assert cards[0]["origin_badge"] == "Transcript"
