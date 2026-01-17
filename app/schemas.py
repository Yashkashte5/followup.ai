from datetime import datetime
from pydantic import BaseModel
from typing import List
from app.state_machine import EventType, UserState

class EventIn(BaseModel):
    event_id: str
    user_id: str
    event_type: EventType


class UserStateOut(BaseModel):
    user_id: str
    state: UserState
    attempt_count: int
    updated_at: datetime


class EventOut(BaseModel):
    event_id: str
    event_type: EventType
    created_at: datetime


class UserSnapshot(BaseModel):
    user_id: str
    state: UserState
    attempt_count: int
    updated_at: datetime
    events: List[EventOut]
