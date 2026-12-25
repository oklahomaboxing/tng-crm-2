from fastapi import APIRouter, Depends, Response, HTTPException
from app.ai.assistant import Question, answer, choose_topic, limit_requests, snapshot
from app.core.dependencies import current_user
from app.core.permissions import require_admin
from app.database import get_db

router = APIRouter(prefix="/api/tng-ai/v1")

@router.post("/ask")
def ask(data: Question, response: Response, user=Depends(current_user), db=Depends(get_db)):
    require_admin(user)
    response.headers["Cache-Control"] = "private, no-store"
    if not data.question.strip():
        raise HTTPException(422, "Enter a question")
    limit_requests(db, user)
    topic = choose_topic(data.question, data.previous_topic) or "help"
    if topic == "help":
        return dict(topic=topic, answer="I can only read reports. Ask about memberships, attendance, tickets, bouts or operational priorities.")
    facts = snapshot(db, user, data.event_id)
    return dict(topic=topic, answer=answer(topic, facts), generated_at=facts["generated_at"],
                engine="TNGOS local reports")
