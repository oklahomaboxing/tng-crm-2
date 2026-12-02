"""Database-backed per-user mutation limit shared by the two opt-in modules."""

from datetime import datetime, timedelta
from fastapi import Depends, Request, HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session
from app.database import get_db
from app.core.dependencies import current_user
from .models import RequestBudget


def write_budget(
    request: Request, db: Session = Depends(get_db), user=Depends(current_user)
):
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    factory = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
    scope = "nexgen" if request.url.path.startswith("/api/nexgen") else "growth"
    bucket = datetime.utcnow().strftime("%Y%m%d%H%M")
    db.query(RequestBudget).filter(
        RequestBudget.bucket
        < (datetime.utcnow() - timedelta(hours=1)).strftime("%Y%m%d%H%M")
    ).delete()
    db.execute(
        factory(RequestBudget)
        .values(scope=scope, user_id=user.id, bucket=bucket, count=0)
        .on_conflict_do_nothing(index_elements=["scope", "user_id", "bucket"])
    )
    reserved = db.execute(
        update(RequestBudget)
        .where(
            RequestBudget.scope == scope,
            RequestBudget.user_id == user.id,
            RequestBudget.bucket == bucket,
            RequestBudget.count < 30,
        )
        .values(count=RequestBudget.count + 1)
    ).rowcount
    db.commit()
    if reserved != 1:
        raise HTTPException(
            429,
            "Too many changes. Wait one minute before retrying.",
            headers={"Retry-After": "60"},
        )
