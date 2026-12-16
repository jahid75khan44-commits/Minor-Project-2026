from typing import List, Optional

from pydantic import BaseModel


class PincodeDetails(BaseModel):
    pincode: str
    office_name: str
    district: str
    state: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    circle: Optional[str] = None
    region: Optional[str] = None
    coordinates_approximate: bool = False


class LocationQuery(BaseModel):
    query: str


class LocationResolveResponse(BaseModel):
    query: str
    resolved_name: str
    pincode: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    latitude: float
    longitude: float
    approximate: bool = False
