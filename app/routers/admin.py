import csv
import io
import json
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from app.db import SessionLocal
from app.models import AIDecision
from app.models import CallAttempt


router = APIRouter(prefix="/admin", tags=["Admin"])

@router.get("/ai-decisions/export")
def export_ai_decisions():
    db = SessionLocal()
    decisions = db.query(AIDecision).order_by(AIDecision.created_at.asc()).all()
    db.close()

    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow([
        "timestamp",
        "user_id",
        "state",
        "recommended_action",
        "tone",
        "confidence",
        "reasoning",
        "model",
        "talking_points"
    ])

    for d in decisions:
        writer.writerow([
            d.created_at.isoformat(),
            d.user_id,
            d.state_at_time,
            d.recommended_action,
            d.tone,
            d.confidence,
            d.reasoning,
            d.model_name,
            " | ".join(json.loads(d.talking_points))
        ])

    output.seek(0)

    return StreamingResponse(
        output,
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=ai_decisions.csv"
        }
    )

@router.get("/call-attempts/export")
def export_call_attempts():
    db = SessionLocal()
    calls = db.query(CallAttempt).order_by(CallAttempt.created_at.asc()).all()
    db.close()

    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow([
        "call_id",
        "user_id",
        "ai_decision_id",
        "status",
        "reason",
        "created_at",
        "updated_at"
    ])

    for c in calls:
        writer.writerow([
            c.id,
            c.user_id,
            c.ai_decision_id,
            c.status,
            c.reason,
            c.created_at.isoformat(),
            c.updated_at.isoformat()
        ])

    output.seek(0)

    return StreamingResponse(
        output,
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=call_attempts.csv"
        }
    )
