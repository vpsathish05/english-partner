"""Dashboard routes. Jinja2 + HTMX, no build step.

Each route fetches data via repo, renders a template. HTMX handles
partial updates (gate toggles, date-range filters) without full reloads.
"""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import repo
from app.db.engine import get_db

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------


@router.get("/", response_class=HTMLResponse)
async def overview(request: Request, db: AsyncSession = Depends(get_db)):
    stats = await repo.get_overview_stats(db)
    return templates.TemplateResponse(
        request, "overview.html", {"active_page": "overview", "stats": stats}
    )


# ---------------------------------------------------------------------------
# Speech Metrics
# ---------------------------------------------------------------------------


@router.get("/speech", response_class=HTMLResponse)
async def speech(request: Request, db: AsyncSession = Depends(get_db)):
    metrics = await repo.get_speech_metrics(db, days=90)
    return templates.TemplateResponse(
        request, "speech.html", {"active_page": "speech", "metrics": metrics}
    )


# ---------------------------------------------------------------------------
# Rubric Scores
# ---------------------------------------------------------------------------


@router.get("/rubric", response_class=HTMLResponse)
async def rubric(request: Request, db: AsyncSession = Depends(get_db)):
    ai_scores = await repo.get_rubric_scores(db, days=90, source="ai")
    tutor_scores = await repo.get_rubric_scores(db, days=90, source="tutor")
    return templates.TemplateResponse(
        request,
        "rubric.html",
        {"active_page": "rubric", "ai_scores": ai_scores, "tutor_scores": tutor_scores},
    )


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------


@router.get("/evidence", response_class=HTMLResponse)
async def evidence(request: Request, db: AsyncSession = Depends(get_db)):
    items = await repo.get_evidence_list(db)
    return templates.TemplateResponse(
        request, "evidence.html", {"active_page": "evidence", "items": items}
    )


# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------


@router.get("/vocab", response_class=HTMLResponse)
async def vocab(request: Request, db: AsyncSession = Depends(get_db)):
    stats = await repo.get_vocab_stats(db)
    return templates.TemplateResponse(
        request, "vocab.html", {"active_page": "vocab", "stats": stats}
    )


# ---------------------------------------------------------------------------
# Drills (stub for Phase 4)
# ---------------------------------------------------------------------------


@router.get("/drills", response_class=HTMLResponse)
async def drills(request: Request, db: AsyncSession = Depends(get_db)):
    history = await repo.get_drill_history(db)
    return templates.TemplateResponse(
        request, "drills.html", {"active_page": "drills", "drills": history}
    )


# ---------------------------------------------------------------------------
# HTMX partials
# ---------------------------------------------------------------------------


@router.patch("/api/gates/{key}", response_class=HTMLResponse)
async def toggle_gate(key: str, request: Request, db: AsyncSession = Depends(get_db)):
    """Toggle a gate's done status. Returns updated gate HTML fragment."""
    from app.db.models import Gate
    from sqlalchemy import select

    result = await db.execute(select(Gate).where(Gate.key == key))
    gate = result.scalar_one_or_none()
    if gate is None:
        return HTMLResponse("Not found", status_code=404)

    new_state = not gate.done
    await repo.update_gate(db, key=key, done=new_state)

    # Return just the gate indicator fragment
    indicator_class = "done" if new_state else "pending"
    label = "done" if new_state else "not done"
    return HTMLResponse(
        f'<span class="gate-indicator {indicator_class}" aria-label="{key}: {label}"></span>'
    )
