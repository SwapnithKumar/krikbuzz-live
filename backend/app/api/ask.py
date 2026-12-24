import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_user
from app.db.session import session_scope
from app.models import Match, User
from app.schemas.contracts import AskRequest, AskResponse
from app.services.ai.ask_match import answer_match_question
from app.services.ai.strategist import generate_match_strategy

router = APIRouter(prefix="/api/matches", tags=["ai"])


def _load_match_detached(match_id: str) -> Match | None:
    with session_scope() as db:
        m = db.get(Match, match_id)
        if m is not None:
            db.expunge(m)
        return m


class StrategistRequest(BaseModel):
    question: str | None = Field(default=None, max_length=300)
    language: str = "en"


@router.get("/{match_id}/strategist")
async def get_strategist_briefing(
    match_id: str,
    request: Request,
    language: str = "en",
) -> dict:
    client_ip = request.client.host if request.client else "unknown"
    allowed, retry_after = await request.app.state.infra.check_rate_limit(
        f"ratelimit:strategist_get:{client_ip}", 20, 30
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many briefing requests. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )
    match = await asyncio.to_thread(_load_match_detached, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    cache: dict[tuple[str, int, int, str], dict] = getattr(
        request.app.state, "strategist_cache", {}
    )
    request.app.state.strategist_cache = cache
    cache_key = (match_id, match.current_cycle, match.last_seq, language)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    result = await generate_match_strategy(
        None, match, request.app.state.gemini, question=None, language=language
    )
    if len(cache) >= 128:
        cache.pop(next(iter(cache)))
    cache[cache_key] = result
    return result


@router.post("/{match_id}/strategist")
async def post_strategist_question(
    match_id: str,
    payload: StrategistRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    match = await asyncio.to_thread(_load_match_detached, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    allowed, retry_after = await request.app.state.infra.check_rate_limit(
        f"ratelimit:ask:{current_user.id}", 15, 30
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many questions sent. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )
    return await generate_match_strategy(
        None, match, request.app.state.gemini, question=payload.question, language=payload.language
    )


@router.post("/{match_id}/ask", response_model=AskResponse)
async def ask_match(
    match_id: str,
    payload: AskRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> AskResponse:
    match = await asyncio.to_thread(_load_match_detached, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    # Gentle per-user rate limit on AI assistant
    allowed, retry_after = await request.app.state.infra.check_rate_limit(
        f"ratelimit:ask:{current_user.id}", 15, 30
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many questions sent. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )

    result = await answer_match_question(
        None, match, payload.question, request.app.state.gemini, language=payload.language
    )
    return AskResponse(**result)
