from datetime import datetime
from app.models import CallAttempt
from app.db import SessionLocal

class VoIPAdapter:
    """
    Stub VoIP adapter.
    Later replace internals with Asterisk integration.
    """

    def plan_call(self, user_id: str, ai_decision_id: int | None = None) -> CallAttempt:
        db = SessionLocal()

        call = CallAttempt(
            user_id=user_id,
            ai_decision_id=ai_decision_id,
            status="PLANNED",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

        db.add(call)
        db.commit()
        db.refresh(call)
        db.close()

        return call

    def update_status(self, call_id: int, status: str, reason: str | None = None) -> CallAttempt:
        db = SessionLocal()

        call = db.query(CallAttempt).filter(CallAttempt.id == call_id).first()
        if not call:
            db.close()
            raise ValueError("Call attempt not found")

        call.status = status
        call.reason = reason
        call.updated_at = datetime.utcnow()

        db.commit()
        db.refresh(call)
        db.close()

        return call
