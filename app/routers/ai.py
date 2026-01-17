from fastapi import APIRouter, HTTPException
from app.db import SessionLocal
from app.models import User, Event
from app.schemas import UserSnapshot, EventOut
from app.state_machine import UserState, EventType
from app.services.ai_agent import AIAgent

router = APIRouter(prefix="/ai", tags=["AI Agent"])

agent = AIAgent()

@router.get("/users/{user_id}/followup-suggestion")
def get_followup_suggestion(user_id: str):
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

        snapshot = UserSnapshot(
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

        return agent.generate_followup(snapshot)

    finally:
        db.close()
