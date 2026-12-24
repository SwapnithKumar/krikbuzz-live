from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models import Match, User
from app.schemas.contracts import AskRequest, AskResponse
from app.services.ai.ask_match import answer_match_question
from app.services.ai.strategist import generate_match_strategy

router = APIRouter(prefix="/api/matches", tags=["ai"])


class StrategistRequest(BaseModel):
    question: str | None = Field(default=None, max_length=300)
    language: str = "en"


@router.get("/{match_id}/strategist")
async def get_strategist_briefing(
    match_id: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    language: str = "en",
) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    return await generate_match_strategy(
        db, match, request.app.state.gemini, question=None, language=language
    )


@router.post("/{match_id}/strategist")
async def post_strategist_question(
    match_id: str,
    payload: StrategistRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    match = db.get(Match, match_id)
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
        db, match, request.app.state.gemini, question=payload.question, language=payload.language
    )


@router.post("/{match_id}/ask", response_model=AskResponse)
async def ask_match(
    match_id: str,
    payload: AskRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AskResponse:
    match = db.get(Match, match_id)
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
        db, match, payload.question, request.app.state.gemini, language=payload.language
    )
    return AskResponse(**result)
