from enum import Enum
from datetime import datetime
from typing import Optional
import uuid
from fastapi import APIRouter

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import (
    create_engine, Column, Integer, String, DateTime
)
from sqlalchemy.orm import declarative_base, sessionmaker

# -----------------------------
# Database
# -----------------------------
DATABASE_URL = "sqlite:///./core.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# -----------------------------
# Domain Enums
# -----------------------------
class EventType(str, Enum):
    INTEREST_DETECTED = "INTEREST_DETECTED"
    ABANDONED = "ABANDONED"
    FOLLOWUP_EVALUATED = "FOLLOWUP_EVALUATED"
    FOLLOWUP_ATTEMPTED = "FOLLOWUP_ATTEMPTED"
    USER_RESPONDED = "USER_RESPONDED"
    CONVERTED = "CONVERTED"
    DECLINED = "DECLINED"

class UserState(str, Enum):
    NEW = "NEW"
    INTEREST_DETECTED = "INTEREST_DETECTED"
    ABANDONED = "ABANDONED"
    FOLLOWUP_PENDING = "FOLLOWUP_PENDING"
    CONTACTED = "CONTACTED"
    ENGAGED = "ENGAGED"
    CLOSED = "CLOSED"

# -----------------------------
# State Transition Table
# -----------------------------
STATE_TRANSITIONS = {
    (UserState.NEW, EventType.INTEREST_DETECTED): UserState.INTEREST_DETECTED,
    (UserState.INTEREST_DETECTED, EventType.ABANDONED): UserState.ABANDONED,
    (UserState.ABANDONED, EventType.FOLLOWUP_EVALUATED): UserState.FOLLOWUP_PENDING,
    (UserState.FOLLOWUP_PENDING, EventType.FOLLOWUP_ATTEMPTED): UserState.CONTACTED,
    (UserState.CONTACTED, EventType.USER_RESPONDED): UserState.ENGAGED,
    (UserState.ENGAGED, EventType.CONVERTED): UserState.CLOSED,
    (UserState.CONTACTED, EventType.DECLINED): UserState.CLOSED,
}

TERMINAL_STATES = {UserState.CLOSED}

# -----------------------------
# ORM Models
# -----------------------------
class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, index=True)
    state = Column(String, nullable=False, default=UserState.NEW.value)
    attempt_count = Column(Integer, default=0)
    updated_at = Column(DateTime, default=datetime.utcnow)

from sqlalchemy import UniqueConstraint

class Event(Base):
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("event_id", name="uq_event_id"),)

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    event_type = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)

# -----------------------------
# Schemas
# -----------------------------
class EventIn(BaseModel):
    event_id: str
    user_id: str
    event_type: EventType

class EventOut(BaseModel):
    event_id: str
    event_type: EventType
    created_at: datetime


class UserStateOut(BaseModel):
    user_id: str
    state: UserState
    attempt_count: int
    updated_at: datetime

class UserSnapshot(BaseModel):
    user_id: str
    state: UserState
    attempt_count: int
    updated_at: datetime
    events: list[EventOut]


# -----------------------------
# App
# -----------------------------
app = FastAPI(title="Backend Core v0")
dashboard_router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

# -----------------------------
# Helpers
# -----------------------------
def get_or_create_user(db, user_id: str) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        user = User(id=user_id, state=UserState.NEW.value)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user

def transition_state(user: User, event: EventType) -> UserState:
    current = UserState(user.state)
    if current in TERMINAL_STATES:
        raise HTTPException(status_code=400, detail="User is in terminal state")

    key = (current, event)
    if key not in STATE_TRANSITIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Illegal transition: {current} + {event}"
        )
    return STATE_TRANSITIONS[key]
def trigger_event(db, user_id: str, event_type: EventType):
    event_payload = EventIn(
        event_id=str(uuid.uuid4()),
        user_id=user_id,
        event_type=event_type
    )
    return ingest_event(event_payload)

# -----------------------------
# Endpoints
# -----------------------------
@app.post("/events", response_model=UserStateOut)
def ingest_event(payload: EventIn):
    db = SessionLocal()
    try:
        # Deduplication check
        existing = db.query(Event).filter(Event.event_id == payload.event_id).first()
        if existing:
            user = db.query(User).filter(User.id == payload.user_id).first()
            if not user:
                raise HTTPException(status_code=404, detail="User not found")
            return UserStateOut(
                user_id=user.id,
                state=UserState(user.state),
                attempt_count=user.attempt_count,
                updated_at=user.updated_at
            )

        user = get_or_create_user(db, payload.user_id)
        next_state = transition_state(user, payload.event_type)

        evt = Event(
            event_id=payload.event_id,
            user_id=payload.user_id,
            event_type=payload.event_type.value
        )
        db.add(evt)

        user.state = next_state.value
        user.updated_at = datetime.utcnow()

        if payload.event_type == EventType.FOLLOWUP_ATTEMPTED:
            user.attempt_count += 1

        db.commit()
        db.refresh(user)

        return UserStateOut(
            user_id=user.id,
            state=UserState(user.state),
            attempt_count=user.attempt_count,
            updated_at=user.updated_at
        )
    finally:
        db.close()


@app.get("/users/{user_id}/state", response_model=UserStateOut)
def get_user_state(user_id: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return UserStateOut(
            user_id=user.id,
            state=UserState(user.state),
            attempt_count=user.attempt_count,
            updated_at=user.updated_at
        )
    finally:
        db.close()
@app.get("/users/{user_id}/events", response_model=list[EventOut])
def get_user_events(user_id: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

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

@dashboard_router.post("/scenario/view-product")
def scenario_view_product(user_id: str):
    db = SessionLocal()
    try:
        return trigger_event(db, user_id, EventType.INTEREST_DETECTED)
    finally:
        db.close()

@dashboard_router.post("/scenario/abandon-checkout")
def scenario_abandon_checkout(user_id: str):
    db = SessionLocal()
    try:
        return trigger_event(db, user_id, EventType.ABANDONED)
    finally:
        db.close()

@dashboard_router.post("/scenario/evaluate-followup")
def scenario_evaluate_followup(user_id: str):
    db = SessionLocal()
    try:
        return trigger_event(db, user_id, EventType.FOLLOWUP_EVALUATED)
    finally:
        db.close()

@dashboard_router.get("/users/{user_id}/snapshot", response_model=UserSnapshot)
def get_user_snapshot(user_id: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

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
                )
                for e in events
            ]
        )
    finally:
        db.close()

app.include_router(dashboard_router)
