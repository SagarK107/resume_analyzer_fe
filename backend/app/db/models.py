import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Identity,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DocumentKind(StrEnum):
    RESUME = "resume"
    JD = "jd"


class AnalysisStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class FindingKind(StrEnum):
    SKILL = "skill"
    GAP = "gap"
    SUGGESTION = "suggestion"


class SkillVerdict(StrEnum):
    MATCHED = "matched"
    PARTIAL = "partial"
    MISSING = "missing"


def _text_enum(enum: type[StrEnum], name: str) -> Enum:
    """Store an enum as text, with a CHECK constraint that allows only its values."""
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [member.value for member in members],
    )


class Document(Base):
    """One input: an uploaded resume or a job description."""

    __tablename__ = "documents"
    __table_args__ = (
        # Only resumes are uploaded as files.
        CheckConstraint("kind = 'resume' OR raw_file IS NULL", name="file_only_for_resumes"),
        # A JD is pasted text; a resume needs a file to parse, or text (for samples).
        CheckConstraint("kind <> 'jd' OR raw_text IS NOT NULL", name="jd_has_text"),
        CheckConstraint(
            "kind <> 'resume' OR raw_file IS NOT NULL OR raw_text IS NOT NULL",
            name="resume_has_content",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind: Mapped[DocumentKind] = mapped_column(_text_enum(DocumentKind, "document_kind"))
    # SHA-256 of the original input (file bytes or pasted text), as 64 hex characters.
    content_hash: Mapped[str] = mapped_column(String(64))
    # The uploaded file. Cleared once parsing has filled raw_text.
    raw_file: Mapped[bytes | None] = mapped_column(LargeBinary)
    # Plain text: pasted for a JD, extracted by parsing for a resume.
    # Evidence quotes are checked against this.
    raw_text: Mapped[str | None] = mapped_column(Text)
    # The typed resume or JD schema produced by parsing and extraction.
    parsed_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Set by the code that creates the row. The cleanup job deletes documents past it,
    # and the database deletes their chunks, analyses and findings with them.
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Chunk.position",
    )


class Chunk(Base):
    """One section of a document's text, the unit that gets embedded and matched."""

    __tablename__ = "chunks"
    __table_args__ = (
        # A rerun replaces chunks, so each position can exist only once per document.
        UniqueConstraint("document_id", "position"),
        CheckConstraint("position >= 0", name="position_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    # Order within the document, starting at 0.
    position: Mapped[int] = mapped_column(Integer)
    # Where the text came from, such as "experience" or "requirements".
    section: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    # The embedding column is added once the embedding model, and so its size, is chosen.

    document: Mapped[Document] = relationship(back_populates="chunks")


class Analysis(Base):
    """One request to compare one resume with one job description."""

    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="score_range"),
        *(
            CheckConstraint(f"{column} BETWEEN 0 AND 1", name=f"{column}_range")
            for column in (
                "skills_score",
                "experience_score",
                "seniority_score",
                "education_score",
                "rubric_score",
            )
        ),
        CheckConstraint("status <> 'completed' OR score IS NOT NULL", name="completed_has_score"),
        CheckConstraint("status <> 'failed' OR error_code IS NOT NULL", name="failed_has_error"),
        CheckConstraint("latency_ms >= 0", name="latency_not_negative"),
        CheckConstraint("cost_usd >= 0", name="cost_not_negative"),
    )

    # Random, so result links cannot be guessed.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Deleting either document deletes the analysis. The database cannot check that
    # resume_id points to a resume and jd_id to a JD: the code that creates rows must.
    resume_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    jd_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[AnalysisStatus] = mapped_column(
        _text_enum(AnalysisStatus, "analysis_status"),
        default=AnalysisStatus.QUEUED,
        server_default=AnalysisStatus.QUEUED.value,
    )
    # A short machine-readable code such as "unreadable_pdf"; never raw exception text.
    error_code: Mapped[str | None] = mapped_column(String(64))

    # Results, filled when the analysis completes.
    score: Mapped[int | None] = mapped_column(SmallInteger)
    skills_score: Mapped[float | None] = mapped_column(Float)
    experience_score: Mapped[float | None] = mapped_column(Float)
    seniority_score: Mapped[float | None] = mapped_column(Float)
    education_score: Mapped[float | None] = mapped_column(Float)
    rubric_score: Mapped[float | None] = mapped_column(Float)

    # What produced the result, so two scores can be compared.
    prompt_version: Mapped[str | None] = mapped_column(String(64))
    model_version: Mapped[str | None] = mapped_column(String(128))
    weights_version: Mapped[str | None] = mapped_column(String(64))

    # What the analysis cost: total worker time, and the summed price of its LLM calls.
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    # Numeric, not Float: money must add up exactly.
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # onupdate applies to ORM updates only, not to raw SQL.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    resume: Mapped[Document] = relationship(foreign_keys=[resume_id])
    jd: Mapped[Document] = relationship(foreign_keys=[jd_id])
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Finding.id",
    )


class Finding(Base):
    """One skill, gap or suggestion found by an analysis."""

    __tablename__ = "findings"
    __table_args__ = (
        # A rerun replaces findings, so each one can appear only once per analysis.
        UniqueConstraint("analysis_id", "kind", "label"),
        # Skills always have a verdict; gaps and suggestions never do.
        CheckConstraint("(kind = 'skill') = (verdict IS NOT NULL)", name="verdict_only_for_skills"),
    )

    # Internal only, never shown in a URL.
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"))
    kind: Mapped[FindingKind] = mapped_column(_text_enum(FindingKind, "finding_kind"))
    label: Mapped[str] = mapped_column(Text)
    verdict: Mapped[SkillVerdict | None] = mapped_column(_text_enum(SkillVerdict, "skill_verdict"))
    detail: Mapped[str | None] = mapped_column(Text)
    # Evidence. Each quote must be found in the matching source text before it is saved.
    resume_quote: Mapped[str | None] = mapped_column(Text)
    jd_quote: Mapped[str | None] = mapped_column(Text)

    analysis: Mapped[Analysis] = relationship(back_populates="findings")
