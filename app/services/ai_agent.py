from typing import List, Literal
from pydantic import BaseModel, ValidationError
from groq import Groq
from app.config import GROQ_API_KEY, GROQ_MODEL
from app.schemas import UserSnapshot
from app.models import AIDecision
from app.db import SessionLocal
import json
client = Groq(api_key=GROQ_API_KEY)

class AIDecisionSchema(BaseModel):
    recommended_action: Literal["MAKE_CALL", "NO_ACTION", "WAIT"]
    talking_points: List[str]
    tone: Literal["POLITE", "FRIENDLY", "DIRECT"]
    confidence: float
    reasoning: str


def build_prompt(snapshot: UserSnapshot) -> str:
    event_summary = [e.event_type.value for e in snapshot.events[-5:]]

    return f"""
You are a business follow-up AI agent.

Rules:
- You MUST return valid JSON only
- Do NOT include explanations outside JSON
- Be conservative and compliant
- If unsure, choose NO_ACTION

User context:
- State: {snapshot.state.value}
- Follow-up attempts: {snapshot.attempt_count}
- Recent events: {event_summary}

Return JSON with this schema exactly:
{{
  "recommended_action": "MAKE_CALL | NO_ACTION | WAIT",
  "talking_points": ["string"],
  "tone": "POLITE | FRIENDLY | DIRECT",
  "confidence": 0.0,
  "reasoning": "string"
}}
"""

class AIAgent:
    def generate_followup(self, snapshot: UserSnapshot) -> dict:
        prompt = build_prompt(snapshot)
        db = SessionLocal()

        try:
            response = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role": "system", "content": "You are a safe business AI."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2
            )

            raw_content = response.choices[0].message.content
            decision = AIDecisionSchema.model_validate_json(raw_content)

            result = decision.model_dump()

        except Exception:
            result = {
                "recommended_action": "NO_ACTION",
                "talking_points": [],
                "tone": "POLITE",
                "confidence": 0.0,
                "reasoning": "AI unavailable or invalid response"
            }

        #  AUDIT STORAGE (ALWAYS)
        db.add(
            AIDecision(
                user_id=snapshot.user_id,
                state_at_time=snapshot.state.value,
                recommended_action=result["recommended_action"],
                talking_points=json.dumps(result["talking_points"]),
                tone=result["tone"],
                confidence=result["confidence"],
                reasoning=result["reasoning"],
                model_name=GROQ_MODEL
            )
        )

        db.commit()
        db.close()

        return result
