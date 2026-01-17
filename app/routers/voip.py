from fastapi import APIRouter, HTTPException
from app.services.voip_adapter import VoIPAdapter
from app.db import SessionLocal
from app.models import CallAttempt

router = APIRouter(prefix="/voip", tags=["VoIP"])

adapter = VoIPAdapter()

@router.post("/plan-call")
def plan_call(user_id: str, ai_decision_id: int | None = None):
    call = adapter.plan_call(
        user_id=user_id,
        ai_decision_id=ai_decision_id
    )
    return {
        "call_id": call.id,
        "user_id": call.user_id,
        "ai_decision_id": call.ai_decision_id,
        "status": call.status,
        "created_at": call.created_at
    }


@router.post("/calls/{call_id}/status")
def update_call_status(call_id: int, status: str, reason: str | None = None):
    try:
        call = adapter.update_status(call_id, status, reason)
        return {
            "call_id": call.id,
            "status": call.status,
            "reason": call.reason,
            "updated_at": call.updated_at
        }
    except ValueError:
        raise HTTPException(status_code=404, detail="Call attempt not found")

@router.get("/calls")
def list_calls():
    db = SessionLocal()
    calls = db.query(CallAttempt).order_by(CallAttempt.created_at.asc()).all()
    db.close()

    return [
        {
            "call_id": c.id,
            "user_id": c.user_id,
            "status": c.status,
            "reason": c.reason,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
            "ai_decision_id": c.ai_decision_id
        }
        for c in calls
    ]
