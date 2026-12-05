"""Company-wide campaign published with owner approval on 2026-12-04.

Unlike event campaigns, this link does not imply a confirmed fight date or venue.
"""

import os
from types import SimpleNamespace
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from app.database import Base, get_db
from app.core.dependencies import staff_user
from app.models import SecurityLog
from .partnership_interest import (
    defaults,
    campaign_data,
    record_interest,
    InterestBody,
    LeadReview,
)

router = APIRouter(
    prefix="/api/partnerships", tags=["Company-wide sponsor and vendor interest"]
)


class GeneralPartnershipLead(Base):
    __tablename__ = "general_partnership_leads"
    id = Column(Integer, primary_key=True)
    event_id = Column(
        Integer, ForeignKey("boxing_events.id"), nullable=True, index=True
    )
    request_key = Column(String(100), nullable=False, unique=True)
    payload_hash = Column(String(64), nullable=False)
    name = Column(String(160), nullable=False)
    business_name = Column(String(200), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(40), nullable=False, default="")
    kind = Column(String(20), nullable=False)
    package_id = Column(String(30), nullable=False)
    price_cents = Column(Integer, nullable=False)
    details = Column(Text, nullable=False, default="")
    campaign_version = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="new")
    notes = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


def approved_campaign():
    row = defaults(None)
    row.version = 2
    row.published = True
    event = SimpleNamespace(
        id=None,
        name="TNG Fight Night",
        event_date="Date to be confirmed",
        venue="Venue to be confirmed",
    )
    data = campaign_data(row, event)
    data["public_url"] = (
        os.getenv("TNG_APP_URL", "https://tngos.tngboxinggym.com").rstrip("/")
        + "/partners"
    )
    data["publication_basis"] = (
        "Owner approved publication; sponsorship tiers revised with owner authorization"
    )
    return row, data


def require_open():
    if os.getenv("PARTNERSHIP_PUBLIC_ENABLED", "1") != "1":
        raise HTTPException(
            404,
            "Partnership inquiries are currently closed. Contact marketing@tngboxinggym.com.",
        )


@router.get("/public")
def public(response: Response):
    require_open()
    response.headers["Cache-Control"] = "no-store"
    return approved_campaign()[1]


@router.post("/inquire")
def inquire(
    body: InterestBody, request: Request, response: Response, db=Depends(get_db)
):
    require_open()
    response.headers["Cache-Control"] = "no-store"
    from app.kiosk.routes import throttle

    throttle(
        db,
        "general-partners:ip:" + (request.client.host if request.client else "unknown"),
        10,
    )
    return record_interest(
        db, body, approved_campaign()[0], None, GeneralPartnershipLead
    )


@router.get("/leads")
def leads(response: Response, db=Depends(get_db), user=Depends(staff_user)):
    response.headers["Cache-Control"] = "private, no-store"
    return [
        {
            "id": l.id,
            "name": l.name,
            "business_name": l.business_name,
            "email": l.email,
            "phone": l.phone,
            "kind": l.kind,
            "package_id": l.package_id,
            "price_cents": l.price_cents,
            "details": l.details,
            "status": l.status,
            "notes": l.notes,
            "created_at": l.created_at.isoformat() + "Z",
        }
        for l in db.query(GeneralPartnershipLead)
        .order_by(GeneralPartnershipLead.id.desc())
        .limit(500)
    ]


@router.put("/leads/{lead_id}")
def review(
    lead_id: int, body: LeadReview, db=Depends(get_db), user=Depends(staff_user)
):
    row = db.get(GeneralPartnershipLead, lead_id)
    if not row:
        raise HTTPException(404, "Inquiry not found")
    row.status = body.status
    row.notes = body.notes.strip()
    db.add(
        SecurityLog(
            user_id=user.id,
            action="GENERAL_PARTNERSHIP_LEAD_REVIEW",
            description=f"Lead {lead_id}; status {body.status}",
        )
    )
    db.commit()
    return {"saved": True}
