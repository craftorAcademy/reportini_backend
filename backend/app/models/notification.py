from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class NotificationCreate(BaseModel):
    report_id: Optional[str] = None
    title: str
    body: Optional[str] = None
    is_critical: Optional[bool] = False


class NotificationOut(NotificationCreate):
    id: str
    is_read: bool
    created_at: datetime
