from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from app.api.dependencies import get_current_user
from app.db.models import User
from app.db.repository import repo


router = APIRouter(prefix="/conversations", tags=["Conversation History"])


class ConversationCreate(BaseModel):
    session_id: Optional[str] = Field(default=None, max_length=80)
    language: str = Field(default="en", max_length=16)


@router.get("")
def list_conversations(user: User = Depends(get_current_user)):
    return repo.list_conversations(user.id)


@router.post("")
def create_conversation(payload: ConversationCreate, user: User = Depends(get_current_user)):
    conv = repo.get_or_create_conversation(user.id, payload.session_id, payload.language)
    return {"session_id": conv.id, "language": conv.language}


@router.delete("")
def delete_all_conversations(user: User = Depends(get_current_user)):
    deleted_count = repo.delete_all_conversations(user.id)
    return {"status": "deleted", "deleted_count": deleted_count}


@router.get("/{session_id}/messages")
def conversation_messages(session_id: str, user: User = Depends(get_current_user)):
    conversations = repo.list_conversations(user.id)
    if session_id not in {conversation["session_id"] for conversation in conversations}:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = repo.get_recent_messages(session_id, user.id, limit=100)
    return messages


@router.delete("/{session_id}")
def delete_conversation(session_id: str, user: User = Depends(get_current_user)):
    if not repo.delete_conversation(session_id, user.id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"status": "deleted", "session_id": session_id}
