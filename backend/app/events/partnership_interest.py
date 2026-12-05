"""Owner-reviewed sponsor/vendor landing pages; unpublished by default."""

import json
import os
import hashlib
from datetime import datetime, date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, EmailStr, field_validator
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.exc import IntegrityError

from app.database import Base, get_db
from app.core.dependencies import staff_user
from app.models import SecurityLog
from app.matchmaker.models import BoxingEvent
from .media import event_for

router = APIRouter(prefix="/api/events", tags=["Sponsor and vendor interest"])
TIERS = [
    {
        "id": "bronze",
        "name": "Bronze Sponsor",
        "price_cents": 150000,
        "billing_period": "per_event",
        "included_seats": 2,
        "corner_post": False,
        "benefits": [
            "2 sponsor seats at one selected event",
            "Logo on the event sponsor page",
            "Sponsor thank-you social post",
            "Event-night sponsor acknowledgement",
        ],
    },
    {
        "id": "silver",
        "name": "Silver Sponsor",
        "price_cents": 300000,
        "billing_period": "per_event",
        "included_seats": 4,
        "corner_post": False,
        "benefits": [
            "4 sponsor seats at one selected event",
            "Logo on the event sponsor page and shared sponsor signage",
            "One dedicated sponsor spotlight post",
            "Event-night sponsor acknowledgement",
        ],
    },
    {
        "id": "gold",
        "name": "Gold Sponsor",
        "price_cents": 500000,
        "billing_period": "per_event",
        "included_seats": 8,
        "corner_post": True,
        "benefits": [
            "One full sponsor table of 8 at one selected event",
            "One corner-post branding placement, subject to availability",
            "Logo on the event sponsor page and shared sponsor signage",
            "Two dedicated sponsor spotlight posts",
            "Featured event-night sponsor acknowledgement",
        ],
    },
    {
        "id": "platinum",
        "name": "Platinum Annual Sponsor",
        "price_cents": 1000000,
        "billing_period": "annual",
        "included_seats": 8,
        "corner_post": True,
        "benefits": [
            "One full sponsor table of 8 at each TNG Promotions fight event during your 12-month term",
            "Corner-post branding at each covered event, subject to availability and the sponsorship agreement",
            "Annual-partner recognition on the sponsor page and event sponsor signage",
            "Dedicated sponsor spotlights throughout the sponsorship term",
            "Featured sponsor acknowledgement at each covered event",
        ],
    },
]


class PartnershipCampaign(Base):
    __tablename__ = "event_partnership_campaigns"
    event_id = Column(Integer, ForeignKey("boxing_events.id"), primary_key=True)
    title = Column(String(180), nullable=False)
    intro = Column(Text, nullable=False)
    vendor_price_cents = Column(Integer, nullable=False, default=15000)
    vendor_details = Column(Text, nullable=False)
    portfolio_json = Column(Text, nullable=False, default="[]")
    published = Column(Boolean, nullable=False, default=False)
    version = Column(Integer, nullable=False, default=1)
    approved_by = Column(Integer, ForeignKey("users.id"))
    approved_at = Column(DateTime)


class PartnershipLead(Base):
    __tablename__ = "event_partnership_leads"
    id = Column(Integer, primary_key=True)
    event_id = Column(
        Integer, ForeignKey("boxing_events.id"), nullable=False, index=True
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


def defaults(event_id):
    return PartnershipCampaign(
        event_id=event_id,
        title="Put your business ringside.",
        intro="Support the next generation of boxing. Connect your business with fight night as a sponsor or join us as a local vendor.",
        vendor_price_cents=15000,
        vendor_details="One vendor booth for one event. Proposed footprint: a 6-foot table space and up to two vendor staff. Final location, dimensions, setup times, equipment, power and permitted products must be confirmed by TNG and the venue. Food vendors require separate approval.",
        portfolio_json="[]",
        published=False,
        version=1,
    )


def campaign_data(row, event):
    url = (
        os.getenv("TNG_APP_URL", "https://tngos.tngboxinggym.com").rstrip("/")
        + f"/events/{event.id}/partners"
    )
    return {
        "event_id": event.id,
        "event_name": event.name,
        "event_date": event.event_date,
        "venue": event.venue,
        "title": row.title,
        "intro": row.intro,
        "vendor_price_cents": row.vendor_price_cents,
        "vendor_details": row.vendor_details,
        "tiers": TIERS,
        "previous_partners": json.loads(row.portfolio_json),
        "version": row.version,
        "published": row.published,
        "public_url": url,
        "terms": "An inquiry is not a reservation or purchase. TNG will confirm availability, branding, artwork deadlines, venue requirements and final terms before invoicing. No audience size, sales result or category exclusivity is guaranteed.",
    }


def previous_candidates(db):
    from app.revenue.models import EventRevenueProspect, RevenueOrganization

    rows = (
        db.query(EventRevenueProspect, RevenueOrganization, BoxingEvent)
        .join(
            RevenueOrganization,
            RevenueOrganization.id == EventRevenueProspect.organization_id,
        )
        .join(BoxingEvent, BoxingEvent.id == EventRevenueProspect.event_id)
        .filter(
            EventRevenueProspect.prospect_type == "SPONSOR",
            EventRevenueProspect.status == "PAID",
        )
        .all()
    )
    result = []
    for prospect, org, event in rows:
        try:
            event_date = date.fromisoformat(str(event.event_date)[:10])
        except ValueError:
            continue
        if event_date >= date.today():
            continue
        result.append(
            {
                "prospect_id": prospect.id,
                "business_name": org.business_name,
                "event_name": event.name,
                "event_date": event.event_date,
            }
        )
    return result


@router.get("/{event_id}/partners/draft")
def draft(
    event_id: int, response: Response, db=Depends(get_db), user=Depends(staff_user)
):
    response.headers["Cache-Control"] = "private, no-store"
    event = event_for(db, event_id)
    row = db.get(PartnershipCampaign, event_id) or defaults(event_id)
    return {
        **campaign_data(row, event),
        "previous_partner_candidates": previous_candidates(db),
        "saved": db.get(PartnershipCampaign, event_id) is not None,
    }


class DraftBody(BaseModel):
    version: int = Field(ge=1)
    title: str = Field(min_length=2, max_length=180)
    intro: str = Field(min_length=10, max_length=2000)
    vendor_price_cents: int = Field(ge=5000, le=100000)
    vendor_details: str = Field(min_length=20, max_length=2000)
    previous_partner_ids: list[int] = Field(default_factory=list, max_length=30)


@router.put("/{event_id}/partners/draft")
def save_draft(
    event_id: int, body: DraftBody, db=Depends(get_db), user=Depends(staff_user)
):
    event = event_for(db, event_id)
    db.query(BoxingEvent).filter_by(id=event_id).with_for_update().one()
    row = db.get(PartnershipCampaign, event_id)
    if (row and row.version != body.version) or (not row and body.version != 1):
        raise HTTPException(409, "The draft changed. Refresh before saving.")
    candidates = {c["prospect_id"]: c for c in previous_candidates(db)}
    if any(i not in candidates for i in body.previous_partner_ids):
        raise HTTPException(
            422, "Choose only recorded paid sponsors from previous events"
        )
    if not row:
        row = defaults(event_id)
        db.add(row)
    row.title = body.title.strip()
    row.intro = body.intro.strip()
    row.vendor_price_cents = body.vendor_price_cents
    row.vendor_details = body.vendor_details.strip()
    row.portfolio_json = json.dumps(
        [candidates[i] for i in dict.fromkeys(body.previous_partner_ids)]
    )
    row.version += 1
    row.published = False
    row.approved_by = None
    row.approved_at = None
    db.add(
        SecurityLog(
            user_id=user.id,
            action="PARTNERSHIP_DRAFT_SAVED",
            description=f"Event {event_id}; version {row.version}; publication reset",
        )
    )
    db.commit()
    return campaign_data(row, event)


class PublishBody(BaseModel):
    version: int = Field(ge=1)
    approved: bool


@router.post("/{event_id}/partners/publication")
def publication(
    event_id: int, body: PublishBody, db=Depends(get_db), user=Depends(staff_user)
):
    if user.role != "admin":
        raise HTTPException(403, "Administrator approval is required to publish")
    row = (
        db.query(PartnershipCampaign)
        .filter_by(event_id=event_id)
        .with_for_update()
        .first()
    )
    if not row:
        raise HTTPException(409, "Save and review a draft before publishing")
    if row.version != body.version:
        raise HTTPException(
            409, "This version is no longer current. Review the latest draft."
        )
    row.published = body.approved
    row.approved_by = user.id if body.approved else None
    row.approved_at = datetime.utcnow() if body.approved else None
    db.add(
        SecurityLog(
            user_id=user.id,
            action="PARTNERSHIP_PUBLICATION",
            description=f"Event {event_id}; version {row.version}; approved={body.approved}",
        )
    )
    db.commit()
    return {"published": row.published}


@router.get("/{event_id}/partners/public")
def public(event_id: int, response: Response, db=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    row = db.get(PartnershipCampaign, event_id)
    if not row or not row.published:
        raise HTTPException(404, "This event partnership page is not open yet.")
    return campaign_data(row, event_for(db, event_id))


class InterestBody(BaseModel):
    request_key: str = Field(min_length=32, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    campaign_version: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=160)
    business_name: str = Field(min_length=2, max_length=200)
    email: EmailStr = Field(max_length=255)
    phone: str = Field(default="", max_length=40)
    kind: Literal["sponsor", "vendor"]
    package_id: Literal["bronze", "silver", "gold", "platinum", "vendor"]
    details: str = Field(default="", max_length=2000)
    consent: bool
    website_confirmation: str = Field(default="", max_length=500)

    @field_validator("name", "business_name")
    @classmethod
    def clean(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter at least two characters")
        return value

    @field_validator("phone")
    @classmethod
    def phone_number(cls, value):
        from app.ticketing.delivery import normalize_ticket_phone

        return normalize_ticket_phone(value)


@router.post("/{event_id}/partners/inquire")
def inquire(
    event_id: int,
    body: InterestBody,
    request: Request,
    response: Response,
    db=Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    from app.kiosk.routes import throttle

    throttle(
        db,
        f"partners:{event_id}:ip:"
        + (request.client.host if request.client else "unknown"),
        10,
    )
    row = (
        db.query(PartnershipCampaign)
        .filter_by(event_id=event_id)
        .with_for_update()
        .first()
    )
    if not row or not row.published:
        raise HTTPException(
            409, "This partnership page is not accepting inquiries yet."
        )
    return record_interest(db, body, row, event_id, PartnershipLead)


def record_interest(db, body, row, event_id, model):
    if body.website_confirmation:
        return {"received": True}
    if not body.consent:
        raise HTTPException(422, "Please agree to be contacted about this inquiry")
    if body.campaign_version != row.version:
        raise HTTPException(
            409, "The packages changed. Refresh this page before submitting."
        )
    if (body.kind == "vendor") != (body.package_id == "vendor"):
        raise HTTPException(422, "Choose a matching sponsor package or vendor booth")
    price = (
        row.vendor_price_cents
        if body.kind == "vendor"
        else next(t["price_cents"] for t in TIERS if t["id"] == body.package_id)
    )
    values = body.model_dump(exclude={"request_key", "website_confirmation"})
    values["event_id"] = event_id
    fingerprint = hashlib.sha256(
        json.dumps(values, sort_keys=True).encode()
    ).hexdigest()
    existing = db.query(model).filter_by(request_key=body.request_key).first()
    if existing:
        if existing.payload_hash != fingerprint:
            raise HTTPException(
                409,
                "This inquiry was already submitted. Refresh to send a different inquiry.",
            )
        return {"received": True}
    lead = model(
        event_id=event_id,
        request_key=body.request_key,
        payload_hash=fingerprint,
        name=body.name,
        business_name=body.business_name,
        email=str(body.email).casefold(),
        phone=body.phone,
        kind=body.kind,
        package_id=body.package_id,
        price_cents=price,
        details=body.details.strip(),
        campaign_version=row.version,
    )
    db.add(lead)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(model).filter_by(request_key=body.request_key).first()
        if not existing or existing.payload_hash != fingerprint:
            raise HTTPException(409, "Please refresh and try again")
    return {"received": True}


@router.get("/{event_id}/partners/leads")
def leads(
    event_id: int, response: Response, db=Depends(get_db), user=Depends(staff_user)
):
    event_for(db, event_id)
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
        for l in db.query(PartnershipLead)
        .filter_by(event_id=event_id)
        .order_by(PartnershipLead.id.desc())
        .limit(500)
    ]


class LeadReview(BaseModel):
    status: Literal["new", "contacted", "qualified", "declined"]
    notes: str = Field(default="", max_length=2000)


@router.put("/{event_id}/partners/leads/{lead_id}")
def review_lead(
    event_id: int,
    lead_id: int,
    body: LeadReview,
    db=Depends(get_db),
    user=Depends(staff_user),
):
    row = db.query(PartnershipLead).filter_by(event_id=event_id, id=lead_id).first()
    if not row:
        raise HTTPException(404, "Inquiry not found")
    row.status = body.status
    row.notes = body.notes.strip()
    db.add(
        SecurityLog(
            user_id=user.id,
            action="PARTNERSHIP_LEAD_REVIEW",
            description=f"Event {event_id}; lead {lead_id}; status {body.status}",
        )
    )
    db.commit()
    return {"saved": True}
