from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models import ChatMessage, Match, OutboxEvent, User
from app.schemas.contracts import ChatCreateRequest, ChatMessageResponse
from app.services.ai.moderation import moderate_message

router = APIRouter(prefix="/api/matches", tags=["chat"])


def _serialize_chat(msg: ChatMessage) -> dict:
    ts = msg.created_at
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    return {
        "type": "chat",
        "id": msg.id,
        "match_id": msg.match_id,
        "user_id": msg.user_id,
        "user_name": msg.user_name,
        "user_avatar_url": msg.user_avatar_url,
        "text": msg.text,
        "moderation_status": msg.moderation_status,
        "timestamp": ts.isoformat(),
    }


@router.get("/{match_id}/chat")
def list_chat(
    match_id: str,
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.match_id == match_id, ChatMessage.deleted_at.is_(None))
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    ).all()
    rows.reverse()
    return {"match_id": match_id, "messages": [_serialize_chat(r) for r in rows]}


@router.post(
    "/{match_id}/chat",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_chat(
    match_id: str,
    payload: ChatCreateRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ChatMessageResponse:
    settings = get_settings()
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    # 1. Rate limiting (5 messages per 10 seconds per user)
    infra = request.app.state.infra
    allowed, retry_after = await infra.check_rate_limit(
        f"ratelimit:chat:{current_user.id}",
        settings.chat_rate_limit_max,
        settings.chat_rate_limit_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: max {settings.chat_rate_limit_max} messages per {settings.chat_rate_limit_window_seconds} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    # 2. Moderation BEFORE persistence and broadcast
    verdict = await moderate_message(payload.text, request.app.state.gemini)
    if not verdict.allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=verdict.reason or "Message rejected by moderation filter.",
        )

    now = datetime.now(UTC)
    msg = ChatMessage(
        user_id=current_user.id,
        user_name=current_user.name,
        user_avatar_url=current_user.avatar_url,
        match_id=match_id,
        text=payload.text,
        moderation_status=verdict.status,
        created_at=now,
    )
    db.add(msg)
    db.flush()

    event_payload = _serialize_chat(msg)
    db.add(
        OutboxEvent(
            aggregate_id=match_id,
            event_type="chat",
            payload=event_payload,
            created_at=now,
        )
    )
    db.commit()

    await request.app.state.outbox.flush_pending()
    return ChatMessageResponse(**event_payload)


@router.delete("/{match_id}/chat/{message_id}")
async def soft_delete_chat_message(
    match_id: str,
    message_id: str,
    request: Request,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    msg = db.scalar(
        select(ChatMessage).where(
            ChatMessage.id == message_id,
            ChatMessage.match_id == match_id,
            ChatMessage.deleted_at.is_(None),
        )
    )
    if msg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat message not found")
    msg.deleted_at = datetime.now(UTC)
    msg.moderation_status = "blocked"
    now = msg.deleted_at
    db.add(
        OutboxEvent(
            aggregate_id=match_id,
            event_type="chat_delete",
            payload={
                "type": "chat_delete",
                "match_id": match_id,
                "id": msg.id,
                "timestamp": now.isoformat(),
            },
            created_at=now,
        )
    )
    db.commit()
    await request.app.state.outbox.flush_pending()
    return {"status": "deleted", "id": msg.id}
