import uuid
from fastapi import APIRouter
from app.db import SessionLocal
from app.schemas import UserSnapshot, EventOut
from app.services.event_service import ingest_event
from app.state_machine import EventType, UserState
from app.models import User, Event
from app.schemas import EventIn

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

def trigger(db, user_id: str, event_type: EventType):
    payload = EventIn(
        event_id=str(uuid.uuid4()),
        user_id=user_id,
        event_type=event_type
    )
    return ingest_event(db, payload)

@router.post("/scenario/view-product")
def view_product(user_id: str):
    db = SessionLocal()
    try:
        return trigger(db, user_id, EventType.INTEREST_DETECTED)
    finally:
        db.close()

@router.post("/scenario/abandon-checkout")
def abandon_checkout(user_id: str):
    db = SessionLocal()
    try:
        return trigger(db, user_id, EventType.ABANDONED)
    finally:
        db.close()

@router.post("/scenario/evaluate-followup")
def evaluate_followup(user_id: str):
    db = SessionLocal()
    try:
        return trigger(db, user_id, EventType.FOLLOWUP_EVALUATED)
    finally:
        db.close()

@router.get("/users/{user_id}/snapshot", response_model=UserSnapshot)
def snapshot(user_id: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        events = (
            db.query(Event)
            .filter(Event.user_id == user_id)
            .order_by(Event.created_at.asc())
            .all()
        )
        return UserSnapshot(
            user_id=user.id,
            state=UserState(user.state),
            attempt_count=user.attempt_count,
            updated_at=user.updated_at,
            events=[
                EventOut(
                    event_id=e.event_id,
                    event_type=EventType(e.event_type),
                    created_at=e.created_at
                ) for e in events
            ]
        )
    finally:
        db.close()
