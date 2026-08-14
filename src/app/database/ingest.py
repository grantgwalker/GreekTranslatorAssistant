"""Insert seed rows and MorphGNT/Dodson records into SQLite."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Form, FormAnalysis, Lemma, LexicalEntryRow, Source
from app.greek.normalize import forms_for_lookup


def get_or_create_source(session: Session, meta: dict) -> Source:
    existing = session.scalar(select(Source).where(Source.name == meta["name"]))
    if existing:
        return existing
    source = Source(
        name=meta["name"],
        version=meta.get("version"),
        license=meta.get("license"),
        url=meta.get("url"),
        notes=meta.get("notes"),
    )
    session.add(source)
    session.flush()
    return source


def get_or_create_lemma(session: Session, lemma_text: str, pos: str | None) -> Lemma:
    display, normalized, key = forms_for_lookup(lemma_text)
    stmt = select(Lemma).where(Lemma.normalized_lemma == normalized)
    if pos:
        stmt = stmt.where(Lemma.pos == pos)
    existing = session.scalar(stmt)
    if existing:
        return existing
    lemma = Lemma(
        lemma=display,
        normalized_lemma=normalized,
        search_lemma=key,
        pos=pos,
        language="grc",
    )
    session.add(lemma)
    session.flush()
    return lemma


def get_or_create_form(session: Session, form_text: str) -> Form:
    display, normalized, key = forms_for_lookup(form_text)
    existing = session.scalar(select(Form).where(Form.normalized_form == normalized))
    if existing:
        return existing
    form = Form(
        form=display,
        normalized_form=normalized,
        search_form=key,
        language="grc",
    )
    session.add(form)
    session.flush()
    return form


def add_lexical_entry(
    session: Session,
    lemma: Lemma,
    source: Source,
    gloss: str | None,
    definition: str | None,
    notes: str | None = None,
) -> None:
    existing = session.scalar(
        select(LexicalEntryRow).where(
            LexicalEntryRow.lemma_id == lemma.id,
            LexicalEntryRow.source_id == source.id,
        )
    )
    if existing:
        return
    session.add(
        LexicalEntryRow(
            lemma_id=lemma.id,
            source_id=source.id,
            gloss=gloss,
            definition=definition,
            notes=notes,
        )
    )


def add_analysis(
    session: Session,
    form: Form,
    lemma: Lemma,
    source: Source,
    row: dict,
) -> None:
    existing = session.scalar(
        select(FormAnalysis).where(
            FormAnalysis.form_id == form.id,
            FormAnalysis.lemma_id == lemma.id,
            FormAnalysis.pos == row.get("pos"),
            FormAnalysis.tense == row.get("tense"),
            FormAnalysis.voice == row.get("voice"),
            FormAnalysis.mood == row.get("mood"),
            FormAnalysis.person == row.get("person"),
            FormAnalysis.number == row.get("number"),
            FormAnalysis.case_ == row.get("case"),
            FormAnalysis.gender == row.get("gender"),
        )
    )
    if existing:
        return
    session.add(
        FormAnalysis(
            form_id=form.id,
            lemma_id=lemma.id,
            pos=row.get("pos"),
            case_=row.get("case"),
            number=row.get("number"),
            gender=row.get("gender"),
            tense=row.get("tense"),
            voice=row.get("voice"),
            mood=row.get("mood"),
            person=row.get("person"),
            degree=row.get("degree"),
            source_id=source.id,
        )
    )


def ingest_rows(session: Session, source: Source, rows: list[dict]) -> dict[str, int]:
    stats = {"lemmas": 0, "forms": 0, "analyses": 0, "entries": 0}
    seen_lemmas: set[int] = set()
    seen_forms: set[int] = set()
    for row in rows:
        lemma = get_or_create_lemma(session, row["lemma"], row.get("pos"))
        form = get_or_create_form(session, row["form"])
        if lemma.id not in seen_lemmas:
            seen_lemmas.add(lemma.id)
            stats["lemmas"] += 1
        if form.id not in seen_forms:
            seen_forms.add(form.id)
            stats["forms"] += 1
        add_analysis(session, form, lemma, source, row)
        stats["analyses"] += 1
        if row.get("gloss") or row.get("definition"):
            add_lexical_entry(session, lemma, source, row.get("gloss"), row.get("definition"), row.get("notes"))
            stats["entries"] += 1
    session.flush()
    return stats
