from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, UniqueConstraint, Text, Float
from app.db import Base
import json

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    state = Column(String, nullable=False)
    attempt_count = Column(Integer, default=0)
    updated_at = Column(DateTime, default=datetime.utcnow)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("event_id", name="uq_event_id"),)

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    event_type = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class AIDecision(Base):
    __tablename__ = "ai_decisions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True, nullable=False)
    state_at_time = Column(String, nullable=False)

    recommended_action = Column(String, nullable=False)
    talking_points = Column(Text, nullable=False)  # stored as JSON string
    tone = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    reasoning = Column(Text, nullable=False)

    model_name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class CallAttempt(Base):
    __tablename__ = "call_attempts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True, nullable=False)

    ai_decision_id = Column(Integer, nullable=True)
    status = Column(String, nullable=False)  # PLANNED, INITIATED, COMPLETED, FAILED, NO_ANSWER
    reason = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)