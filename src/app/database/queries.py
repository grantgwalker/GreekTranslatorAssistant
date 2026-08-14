"""Lemma / form lookup against the local SQLite lexicon."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.models import Form, FormAnalysis, Lemma, LexicalEntryRow
from app.greek.normalize import forms_for_lookup, search_form
from app.models.domain import (
    Confidence,
    LexicalEntry,
    MorphologicalAnalysis,
    ResultState,
    WordResult,
)


def lookup_form(session: Session, surface: str, ocr_confidence: float | None = None) -> WordResult:
    display, normalized, key = forms_for_lookup(surface)
    form = session.scalar(select(Form).where(Form.normalized_form == normalized))
    if form is None:
        form = session.scalar(select(Form).where(Form.search_form == key))
    if form is None:
        # Common OCR confusion: missing diacritics already handled by search_form.
        form = session.scalar(select(Form).where(Form.search_form == search_form(surface)))
    if form is None:
        return WordResult(
            surface_form=display,
            state=ResultState.WORD_NOT_FOUND,
            message=f"No lexicon entry for {display}",
            confidence=Confidence(ocr=ocr_confidence),
        )

    analyses_rows = session.scalars(
        select(FormAnalysis)
        .where(FormAnalysis.form_id == form.id)
        .options(
            selectinload(FormAnalysis.lemma)
            .selectinload(Lemma.entries)
            .selectinload(LexicalEntryRow.source),
            selectinload(FormAnalysis.source),
        )
    ).all()

    analyses: list[MorphologicalAnalysis] = []
    entries: list[LexicalEntry] = []
    seen_entry_ids: set[int] = set()
    for rank, row in enumerate(analyses_rows, start=1):
        source_name = row.source.name if row.source else None
        analyses.append(
            MorphologicalAnalysis(
                lemma=row.lemma.lemma,
                pos=row.pos,
                tense=row.tense,
                voice=row.voice,
                mood=row.mood,
                person=row.person,
                number=row.number,
                case=row.case_,
                gender=row.gender,
                degree=row.degree,
                source=source_name,
                rank=rank,
            )
        )
        for entry_row in row.lemma.entries:
            if entry_row.id in seen_entry_ids:
                continue
            seen_entry_ids.add(entry_row.id)
            entries.append(
                LexicalEntry(
                    lemma=row.lemma.lemma,
                    gloss=entry_row.gloss,
                    definition=entry_row.definition,
                    notes=entry_row.notes,
                    source_id=entry_row.source_id,
                    source_name=entry_row.source.name if entry_row.source else source_name,
                    pos=row.lemma.pos,
                )
            )

    if not analyses:
        return WordResult(
            surface_form=display,
            state=ResultState.WORD_NOT_FOUND,
            message=f"Form {display} has no morphological analyses",
            confidence=Confidence(ocr=ocr_confidence),
        )

    primary = analyses[0]
    state = (
        ResultState.MULTIPLE_MORPHOLOGICAL_ANALYSES
        if len(analyses) > 1
        else ResultState.LOOKUP_SUCCESS
    )
    source = entries[0].source_name if entries else primary.source
    return WordResult(
        surface_form=display,
        state=state,
        lemma=primary.lemma,
        morphology=primary,
        definitions=entries,
        source=source,
        confidence=Confidence(ocr=ocr_confidence, morphology=1.0 if len(analyses) == 1 else 0.7),
        alternatives=analyses[1:],
        message="Multiple possible analyses" if len(analyses) > 1 else None,
    )
