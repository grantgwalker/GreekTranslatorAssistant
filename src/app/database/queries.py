"""Lemma / form lookup against the local SQLite lexicon."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.models import Form, FormAnalysis, Lemma, LexicalEntryRow
from app.greek.fuzzy import candidate_search_keys
from app.greek.normalize import forms_for_lookup, search_form
from app.models.domain import (
    Confidence,
    LexicalEntry,
    MorphologicalAnalysis,
    ResultState,
    WordResult,
)


def _form_by_normalized(session: Session, normalized: str) -> Form | None:
    return session.scalar(select(Form).where(Form.normalized_form == normalized))


def _form_by_search_keys(session: Session, keys: list[str]) -> tuple[Form | None, str]:
    if not keys:
        return None, "none"
    rows = session.scalars(select(Form).where(Form.search_form.in_(keys))).all()
    if not rows:
        return None, "none"
    rank = {key: index for index, key in enumerate(keys)}
    chosen = min(rows, key=lambda form: rank.get(form.search_form, 10_000))
    mode = "exact" if rank.get(chosen.search_form, 1) == 0 else "fuzzy"
    return chosen, mode


def lookup_form(session: Session, surface: str, ocr_confidence: float | None = None) -> WordResult:
    display, normalized, key = forms_for_lookup(surface)
    form = _form_by_normalized(session, normalized)
    match_mode = "exact"
    if form is None:
        form, match_mode = _form_by_search_keys(session, [key, search_form(surface)])
    if form is None:
        form, match_mode = _form_by_search_keys(session, candidate_search_keys(surface))
    if form is None:
        return WordResult(
            surface_form=display,
            state=ResultState.WORD_NOT_FOUND,
            message=f"No lexicon entry for {display}",
            confidence=Confidence(ocr=ocr_confidence),
            match_mode="none",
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
            match_mode=match_mode,
        )

    primary = analyses[0]
    if match_mode == "fuzzy":
        state = ResultState.OCR_UNCERTAIN
        message = f"Uncertain OCR match: {display} → {form.form}"
        morph_conf = 0.55
    elif len(analyses) > 1:
        state = ResultState.MULTIPLE_MORPHOLOGICAL_ANALYSES
        message = "Multiple possible analyses"
        morph_conf = 0.7
    else:
        state = ResultState.LOOKUP_SUCCESS
        message = None
        morph_conf = 1.0
    source = entries[0].source_name if entries else primary.source
    return WordResult(
        surface_form=display,
        state=state,
        lemma=primary.lemma,
        morphology=primary,
        definitions=entries,
        source=source,
        confidence=Confidence(ocr=ocr_confidence, morphology=morph_conf),
        alternatives=analyses[1:],
        message=message,
        match_mode=match_mode,
    )
