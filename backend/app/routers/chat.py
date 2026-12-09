# ruff: noqa: B008

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import (
    ChatHistoryMessage,
    ChatHistoryResponse,
    ChatMessageRequest,
    ChatMessageResponse,
)
from app.services.chat_service import (
    ChatServiceError,
    create_chat_conversation,
    get_chat_conversations,
    get_recent_messages,
    send_chat_message,
)

router = APIRouter(prefix="/api/chat", tags=["AI Career Assistant"])


@router.get("/conversations")
def list_chat_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return all saved conversations belonging to the user."""

    try:
        conversations = get_chat_conversations(
            db=db,
            user_id=current_user.id,
        )
    except ChatServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return {
        "conversations": [
            {
                "id": str(item.id),
                "title": item.title,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
            }
            for item in conversations
        ]
    }


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new empty conversation."""

    try:
        conversation = create_chat_conversation(
            db=db,
            user_id=current_user.id,
        )
    except ChatServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return {
        "id": str(conversation.id),
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
    }


@router.get(
    "/conversations/{conversation_id}/history",
    response_model=ChatHistoryResponse,
)
def get_conversation_history(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return messages from one conversation owned by the user."""

    messages = get_recent_messages(
        db=db,
        user_id=current_user.id,
        conversation_id=conversation_id,
    )

    return ChatHistoryResponse(
        messages=[
            ChatHistoryMessage(
                id=item.id,
                role=item.role,
                content=item.content,
                created_at=item.created_at,
            )
            for item in messages
        ]
    )


@router.post(
    "/conversations/{conversation_id}/message",
    response_model=ChatMessageResponse,
)
def create_chat_message(
    conversation_id: UUID,
    request: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Send a message inside a selected conversation."""

    try:
        result = send_chat_message(
            db=db,
            user_id=current_user.id,
            conversation_id=conversation_id,
            message=request.message,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except ChatServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return ChatMessageResponse(**result)