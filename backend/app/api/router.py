from fastapi import APIRouter
from app.api.v1.weather import router as weather_router
from app.api.v1.warnings import router as warnings_router
from app.api.v1.chat import router as chat_router
from app.api.v1.language import router as language_router
from app.api.v1.location import router as location_router
from app.api.v1.climate import router as climate_router
from app.api.v1.weather_intelligence import router as weather_intelligence_router
from app.api.v1.auth import router as auth_router
from app.api.v1.saved_locations import router as saved_locations_router
from app.api.v1.conversations import router as conversations_router
from app.api.v1.preferences import router as preferences_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(weather_router)
api_router.include_router(warnings_router)
api_router.include_router(chat_router)
api_router.include_router(language_router)
api_router.include_router(location_router)
api_router.include_router(climate_router)
api_router.include_router(weather_intelligence_router)
api_router.include_router(auth_router)
api_router.include_router(saved_locations_router)
api_router.include_router(conversations_router)
api_router.include_router(preferences_router)
