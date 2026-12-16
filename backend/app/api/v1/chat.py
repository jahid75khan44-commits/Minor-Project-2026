from typing import Optional

from fastapi import APIRouter, Depends

from app.api.dependencies import get_optional_user
from app.db.models import User
from app.db.repository import repo
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.weathergpt_service import weathergpt_service

router = APIRouter(prefix="/chat", tags=["WeatherGPT Chat Engine"])

@router.post("", response_model=ChatResponse)
async def process_chat(req: ChatRequest, user: Optional[User] = Depends(get_optional_user)):
    req.user_id = user.id if user else (req.user_id or "guest")
    conv = repo.get_or_create_conversation(req.user_id, req.session_id, req.language or "en")
    if req.location is None and req.latitude is None and req.longitude is None:
        req.location = conv.active_pincode or conv.active_location
        if req.location:
            req.latitude = None
            req.longitude = None
        else:
            req.latitude = conv.active_lat
            req.longitude = conv.active_lon

    history = repo.get_recent_messages(conv.id, req.user_id, limit=12)
    req.session_id = conv.id
    repo.append_message(
        conv.id,
        req.user_id,
        "user",
        req.query,
        detected_language=req.language,
    )
    response = await weathergpt_service.process_chat_query(
        req,
        conversation_history=history,
    )
    if response.weather_snapshot is not None:
        repo.update_conversation_location(
            conv.id,
            req.user_id,
            response.location_name or response.weather_snapshot.location.name,
            response.weather_snapshot.location.latitude,
            response.weather_snapshot.location.longitude,
            response.weather_snapshot.location.pincode,
            title=req.query[:180],
        )
    repo.append_message(
        conv.id,
        req.user_id,
        "assistant",
        response.answer,
        intent=response.intent,
        detected_language=req.language,
        metadata={"answer_basis": response.answer_basis, "target_date": response.target_date},
    )
    response.session_id = conv.id
    return response
