"""SQLAlchemy models for lemmas, forms, analyses, and lexical entries."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str | None] = mapped_column(Text)
    license: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )


class Lemma(Base):
    __tablename__ = "lemmas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lemma: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_lemma: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    search_lemma: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    pos: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text, nullable=False, default="grc")

    entries: Mapped[list[LexicalEntryRow]] = relationship(back_populates="lemma")
    analyses: Mapped[list[FormAnalysis]] = relationship(back_populates="lemma")

    __table_args__ = (UniqueConstraint("normalized_lemma", "pos", name="uq_lemma_norm_pos"),)


class LexicalEntryRow(Base):
    __tablename__ = "lexical_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lemma_id: Mapped[int] = mapped_column(ForeignKey("lemmas.id"), nullable=False, index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), nullable=False)
    gloss: Mapped[str | None] = mapped_column(Text)
    definition: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)

    lemma: Mapped[Lemma] = relationship(back_populates="entries")
    source: Mapped[Source] = relationship()


class Form(Base):
    __tablename__ = "forms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    form: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_form: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    search_form: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    language: Mapped[str] = mapped_column(Text, nullable=False, default="grc")

    analyses: Mapped[list[FormAnalysis]] = relationship(back_populates="form")

    __table_args__ = (UniqueConstraint("normalized_form", name="uq_form_normalized"),)


class FormAnalysis(Base):
    __tablename__ = "form_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    form_id: Mapped[int] = mapped_column(ForeignKey("forms.id"), nullable=False, index=True)
    lemma_id: Mapped[int] = mapped_column(ForeignKey("lemmas.id"), nullable=False, index=True)
    pos: Mapped[str | None] = mapped_column(Text)
    case_: Mapped[str | None] = mapped_column("case", Text)
    number: Mapped[str | None] = mapped_column(Text)
    gender: Mapped[str | None] = mapped_column(Text)
    tense: Mapped[str | None] = mapped_column(Text)
    voice: Mapped[str | None] = mapped_column(Text)
    mood: Mapped[str | None] = mapped_column(Text)
    person: Mapped[int | None] = mapped_column(Integer)
    degree: Mapped[str | None] = mapped_column(Text)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"))

    form: Mapped[Form] = relationship(back_populates="analyses")
    lemma: Mapped[Lemma] = relationship(back_populates="analyses")
    source: Mapped[Source | None] = relationship()
