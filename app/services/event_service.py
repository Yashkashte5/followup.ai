from datetime import datetime
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import User, Event
from app.state_machine import (
    EventType, UserState, STATE_TRANSITIONS, TERMINAL_STATES
)
MAX_FOLLOWUP_ATTEMPTS = 2

def get_or_create_user(db: Session, user_id: str) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        user = User(id=user_id, state=UserState.NEW.value)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def ingest_event(db: Session, payload):
    # 1. Deduplication
    existing = db.query(Event).filter(Event.event_id == payload.event_id).first()
    if existing:
        user = db.query(User).filter(User.id == payload.user_id).first()
        return user

    # 2. Load or create user
    user = get_or_create_user(db, payload.user_id)

    # 3. Resolve current state EARLY
    current_state = UserState(user.state)

    # 4. Terminal state hard stop
    if current_state in TERMINAL_STATES:
        raise HTTPException(status_code=400, detail="User is in terminal state")

    # 5. Business rule guards
    if payload.event_type == EventType.FOLLOWUP_EVALUATED:
        if current_state != UserState.ABANDONED:
            raise HTTPException(
                status_code=400,
                detail="Follow-up evaluation not allowed from current state"
            )

    if payload.event_type == EventType.FOLLOWUP_ATTEMPTED:
        if user.attempt_count >= MAX_FOLLOWUP_ATTEMPTS:
            raise HTTPException(
                status_code=400,
                detail="Max follow-up attempts reached"
            )

    # 6. State transition validation
    key = (current_state, payload.event_type)
    if key not in STATE_TRANSITIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Illegal transition: {current_state} + {payload.event_type}"
        )

    # 7. Apply transition
    user.state = STATE_TRANSITIONS[key].value
    user.updated_at = datetime.utcnow()

    if payload.event_type == EventType.FOLLOWUP_ATTEMPTED:
        user.attempt_count += 1

    # 8. Persist event
    db.add(Event(
        event_id=payload.event_id,
        user_id=payload.user_id,
        event_type=payload.event_type.value
    ))

    db.commit()
    db.refresh(user)
    return user

