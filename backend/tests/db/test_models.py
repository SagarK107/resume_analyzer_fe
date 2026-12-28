import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    Analysis,
    AnalysisStatus,
    Chunk,
    Document,
    DocumentKind,
    Finding,
    FindingKind,
    SkillVerdict,
)

JD_TEXT = "Backend engineer. Python and PostgreSQL required."
RESUME_FILE = b"%PDF-1.7 fictional resume"


def make_document(kind: DocumentKind, **overrides: Any) -> Document:
    content = RESUME_FILE if kind is DocumentKind.RESUME else JD_TEXT.encode()
    fields: dict[str, Any] = {
        "kind": kind,
        "content_hash": hashlib.sha256(content).hexdigest(),
        "raw_file": RESUME_FILE if kind is DocumentKind.RESUME else None,
        "raw_text": None if kind is DocumentKind.RESUME else JD_TEXT,
        "expires_at": datetime.now(UTC) + timedelta(hours=24),
    }
    return Document(**(fields | overrides))


def make_analysis(**overrides: Any) -> Analysis:
    fields: dict[str, Any] = {
        "resume": make_document(DocumentKind.RESUME),
        "jd": make_document(DocumentKind.JD),
    }
    return Analysis(**(fields | overrides))


def skill(label: str, verdict: SkillVerdict = SkillVerdict.MATCHED) -> Finding:
    return Finding(kind=FindingKind.SKILL, label=label, verdict=verdict)


def count(db: Session, model: type[Any], **filters: Any) -> int:
    query = select(func.count()).select_from(model).filter_by(**filters)
    return db.scalar(query) or 0


def test_new_analysis_gets_defaults(db: Session) -> None:
    analysis = make_analysis()
    db.add(analysis)
    db.flush()
    db.refresh(analysis)

    assert analysis.id.version == 4
    assert analysis.status is AnalysisStatus.QUEUED
    assert analysis.created_at is not None
    assert analysis.findings == []


def test_completed_analysis_round_trips(db: Session) -> None:
    analysis = make_analysis(
        status=AnalysisStatus.COMPLETED,
        score=72,
        skills_score=0.8,
        latency_ms=4200,
        cost_usd=Decimal("0.003125"),
    )
    analysis.resume.parsed_json = {"skills": ["Python", "SQL"]}
    analysis.findings = [
        skill("Python"),
        skill("Kubernetes", SkillVerdict.MISSING),
        Finding(kind=FindingKind.GAP, label="Kubernetes", detail="No container orchestration"),
    ]
    db.add(analysis)
    db.commit()
    db.expire_all()

    saved = db.get_one(Analysis, analysis.id)
    assert saved.score == 72
    assert saved.cost_usd == Decimal("0.003125")
    assert saved.resume.parsed_json == {"skills": ["Python", "SQL"]}
    assert saved.jd.raw_text == JD_TEXT
    assert [(f.kind, f.label, f.verdict) for f in saved.findings] == [
        (FindingKind.SKILL, "Python", SkillVerdict.MATCHED),
        (FindingKind.SKILL, "Kubernetes", SkillVerdict.MISSING),
        (FindingKind.GAP, "Kubernetes", None),
    ]


@pytest.mark.parametrize(
    ("build", "violation"),
    [
        pytest.param(
            lambda: make_document(DocumentKind.JD, raw_text=None),
            "ck_documents_jd_has_text",
            id="JD without text",
        ),
        pytest.param(
            lambda: make_document(DocumentKind.JD, raw_file=RESUME_FILE),
            "ck_documents_file_only_for_resumes",
            id="JD with a file",
        ),
        pytest.param(
            lambda: make_document(DocumentKind.RESUME, raw_file=None),
            "ck_documents_resume_has_content",
            id="resume without file or text",
        ),
        pytest.param(
            lambda: make_document(DocumentKind.JD, expires_at=None),
            '"expires_at"',
            id="no expiry date",
        ),
    ],
)
def test_database_rejects_invalid_document(
    db: Session, build: Callable[[], Document], violation: str
) -> None:
    db.add(build())

    with pytest.raises(IntegrityError, match=violation):
        db.flush()


def test_sample_resume_can_be_text_only(db: Session) -> None:
    db.add(make_document(DocumentKind.RESUME, raw_file=None, raw_text="Fictional resume"))
    db.flush()


@pytest.mark.parametrize(
    ("build", "violation"),
    [
        pytest.param(lambda: make_analysis(score=101), "ck_analyses_score_range", id="score > 100"),
        pytest.param(lambda: make_analysis(score=-1), "ck_analyses_score_range", id="score < 0"),
        pytest.param(
            lambda: make_analysis(rubric_score=1.5),
            "ck_analyses_rubric_score_range",
            id="sub-score > 1",
        ),
        pytest.param(
            lambda: make_analysis(status=AnalysisStatus.COMPLETED),
            "ck_analyses_completed_has_score",
            id="completed, no score",
        ),
        pytest.param(
            lambda: make_analysis(status=AnalysisStatus.FAILED),
            "ck_analyses_failed_has_error",
            id="failed, no error code",
        ),
        pytest.param(
            lambda: make_analysis(latency_ms=-1),
            "ck_analyses_latency_not_negative",
            id="negative latency",
        ),
        pytest.param(
            lambda: make_analysis(cost_usd=Decimal("-0.01")),
            "ck_analyses_cost_not_negative",
            id="negative cost",
        ),
    ],
)
def test_database_rejects_invalid_analysis(
    db: Session, build: Callable[[], Analysis], violation: str
) -> None:
    db.add(build())

    with pytest.raises(IntegrityError, match=violation):
        db.flush()


def test_database_rejects_unknown_status(db: Session) -> None:
    analysis = make_analysis()
    db.add(analysis)
    db.flush()

    with pytest.raises(IntegrityError, match="ck_analyses_analysis_status"):
        db.execute(text("UPDATE analyses SET status = 'FAIL' WHERE id = :id"), {"id": analysis.id})


@pytest.mark.parametrize(
    "finding",
    [
        pytest.param(Finding(kind=FindingKind.SKILL, label="Python"), id="skill without verdict"),
        pytest.param(
            Finding(kind=FindingKind.GAP, label="Python", verdict=SkillVerdict.MISSING),
            id="gap with verdict",
        ),
    ],
)
def test_verdict_is_required_for_skills_only(db: Session, finding: Finding) -> None:
    db.add(make_analysis(findings=[finding]))

    with pytest.raises(IntegrityError, match="ck_findings_verdict_only_for_skills"):
        db.flush()


def test_same_finding_cannot_be_saved_twice(db: Session) -> None:
    db.add(make_analysis(findings=[skill("Python"), skill("Python", SkillVerdict.PARTIAL)]))

    with pytest.raises(IntegrityError, match="uq_findings_analysis_id_kind_label"):
        db.flush()


def test_same_chunk_position_cannot_be_saved_twice(db: Session) -> None:
    document = make_document(DocumentKind.JD)
    document.chunks = [
        Chunk(position=0, section="requirements", text="Python"),
        Chunk(position=0, section="requirements", text="PostgreSQL"),
    ]
    db.add(document)

    with pytest.raises(IntegrityError, match="uq_chunks_document_id_position"):
        db.flush()


def test_deleting_an_expired_document_deletes_everything_linked_to_it(db: Session) -> None:
    analysis = make_analysis(findings=[skill("Python"), skill("SQL")])
    analysis.resume.chunks = [Chunk(position=0, section="experience", text="Built APIs")]
    db.add(analysis)
    db.flush()
    resume_id, jd_id, analysis_id = analysis.resume.id, analysis.jd.id, analysis.id

    # Raw SQL, as the cleanup job may use: the database cascade does the work, not the ORM.
    db.execute(text("DELETE FROM documents WHERE id = :id"), {"id": resume_id})

    assert count(db, Chunk, document_id=resume_id) == 0
    assert count(db, Analysis, id=analysis_id) == 0
    assert count(db, Finding, analysis_id=analysis_id) == 0
    # The JD is a separate input with its own expiry, so it stays until it expires too.
    assert count(db, Document, id=jd_id) == 1
