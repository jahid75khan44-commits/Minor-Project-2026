from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.weather import WarningItem, WeatherSnapshot


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    location: Optional[str] = Field(default=None, max_length=100)  # PIN code or place name
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    occupation: Optional[str] = Field(default="general", max_length=40)
    language: Optional[str] = Field(default="en", max_length=8)
    user_id: Optional[str] = Field(default="guest", max_length=64)
    session_id: Optional[str] = Field(default=None, max_length=80)


class ExplainabilityDetails(BaseModel):
    temperature: Optional[float] = None
    rain_probability: Optional[float] = None
    rain_mm: Optional[float] = None
    wind_kmh: Optional[float] = None
    uv_index: Optional[float] = None
    weather_code: Optional[int] = None
    weather_desc: Optional[str] = None
    data_source: str
    nwp_model: str
    updated_at: Optional[str] = None
    active_warnings: List[WarningItem] = []
    matched_rules: List[str] = []


class ChatResponse(BaseModel):
    query: str
    intent: str
    language: str
    location_name: Optional[str] = None
    answer: str
    audio_url: Optional[str] = None
    weather_snapshot: Optional[WeatherSnapshot] = None
    detected_events: List[str] = []
    recommended_actions: List[str] = []
    why_explainability: Optional[ExplainabilityDetails] = None
    answer_basis: str = "current_conditions"  # what data the answer was grounded in
    target_date: Optional[str] = None
    session_id: Optional[str] = None
    llm_used: bool = False
