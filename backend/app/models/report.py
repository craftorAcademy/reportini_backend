from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class ReportCreate(BaseModel):
    title: str
    description: str
    pollution_type: str
    location_text: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    photo_url: Optional[str] = None
    is_critical: Optional[bool] = False


class ReportOut(ReportCreate):
    id: str
    status: str
    created_at: datetime
