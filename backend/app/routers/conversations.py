"""Inbox structure only. Nothing creates conversations until the official
WhatsApp Cloud API webhook is built, so there are deliberately no 'create' routes."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from ..deps import DB, current_user
from ..models import Conversation, ConversationStatus
from ..schemas import ConversationDetail, ConversationList, ReplyIn

router = APIRouter(prefix="/conversations", tags=["WhatsApp inbox"], dependencies=[Depends(current_user)])

# Becomes a real check when the integration is built. Credentials alone must not enable it.
WHATSAPP_CONNECTED = False
NOT_CONNECTED = "WhatsApp Cloud API is not connected yet, so replies cannot be sent"


@router.get("", response_model=ConversationList)
def list_conversations(db: DB, search: Annotated[str, Query(max_length=100)] = "",
                       status: ConversationStatus | Literal[""] = ""):
    query = select(Conversation).order_by(Conversation.last_message_at.desc().nulls_last()).limit(100)
    if search.strip():
        term = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(or_(Conversation.contact_name.ilike(f"%{term}%", escape="\\"),
                                Conversation.phone.ilike(f"%{term}%", escape="\\")))
    if status:
        query = query.where(Conversation.status == status)
    return {"items": db.scalars(query).all(), "connected": WHATSAPP_CONNECTED}


@router.get("/{conversation_id}", response_model=ConversationDetail)
def read_conversation(conversation_id: int, db: DB):
    conversation = db.get(Conversation, conversation_id, options=[selectinload(Conversation.messages)])
    if not conversation:
        raise HTTPException(404, "Conversation not found")
    return conversation


@router.post("/{conversation_id}/reply", status_code=503)
def reply(conversation_id: int, data: ReplyIn):
    raise HTTPException(503, NOT_CONNECTED)
