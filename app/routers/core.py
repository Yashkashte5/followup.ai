from fastapi import APIRouter, HTTPException
from app.db import SessionLocal
from app.schemas import EventIn, UserStateOut, EventOut
from app.services.event_service import ingest_event
from app.models import User, Event
from app.state_machine import UserState, EventType

router = APIRouter()

@router.post("/events", response_model=UserStateOut)
def post_event(payload: EventIn):
    db = SessionLocal()
    try:
        user = ingest_event(db, payload)
        return UserStateOut(
            user_id=user.id,
            state=UserState(user.state),
            attempt_count=user.attempt_count,
            updated_at=user.updated_at
        )
    finally:
        db.close()


@router.get("/users/{user_id}/events", response_model=list[EventOut])
def get_user_events(user_id: str):
    db = SessionLocal()
    try:
        events = (
            db.query(Event)
            .filter(Event.user_id == user_id)
            .order_by(Event.created_at.asc())
            .all()
        )
        return [
            EventOut(
                event_id=e.event_id,
                event_type=EventType(e.event_type),
                created_at=e.created_at
            )
            for e in events
        ]
    finally:
        db.close()
