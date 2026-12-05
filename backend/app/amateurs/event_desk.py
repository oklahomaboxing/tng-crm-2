"""Club-scoped amateur registration and coach approvals; private staff event desk."""

import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta, date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.exc import IntegrityError

from app.database import Base, get_db
from app.models import SecurityLog
from app.kiosk.routes import throttle
from app.mail.microsoft365 import encrypt, decrypt
from .rosters import (
    access,
    roster_for,
    AmateurRoster,
    AmateurEntry,
    AmateurMatchRun,
    AmateurRulebook,
    normalize_row,
)
from .matching import roster_fingerprint

router = APIRouter(prefix="/api/amateurs/desk", tags=["Amateur event desk"])


class ClubInvite(Base):
    __tablename__ = "amateur_desk_club_invites"
    id = Column(Integer, primary_key=True)
    roster_id = Column(
        Integer, ForeignKey("amateur_rosters.id"), nullable=False, index=True
    )
    club = Column(String(160), nullable=False)
    coach = Column(String(160), nullable=False)
    contact = Column(String(254), nullable=False, default="")
    token_hash = Column(String(64), nullable=False, unique=True)
    token_cipher = Column(Text, nullable=False)
    context_hash = Column(String(64), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    active = Column(Boolean, nullable=False, default=True)


class ClubRegistration(Base):
    __tablename__ = "amateur_desk_registrations"
    id = Column(Integer, primary_key=True)
    invite_id = Column(
        Integer, ForeignKey("amateur_desk_club_invites.id"), nullable=False, index=True
    )
    request_key = Column(String(64), nullable=False, unique=True)
    payload_hash = Column(String(64), nullable=False)
    data = Column(JSON, nullable=False)
    issues = Column(JSON, nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    entry_id = Column(Integer, ForeignKey("amateur_roster_entries.id"))
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class CoachBoutOffer(Base):
    __tablename__ = "amateur_desk_bout_offers"
    id = Column(Integer, primary_key=True)
    roster_id = Column(
        Integer, ForeignKey("amateur_rosters.id"), nullable=False, index=True
    )
    run_id = Column(Integer, ForeignKey("amateur_match_runs.id"), nullable=False)
    red_entry_id = Column(
        Integer, ForeignKey("amateur_roster_entries.id"), nullable=False
    )
    blue_entry_id = Column(
        Integer, ForeignKey("amateur_roster_entries.id"), nullable=False
    )
    red_invite_id = Column(
        Integer, ForeignKey("amateur_desk_club_invites.id"), nullable=False
    )
    blue_invite_id = Column(
        Integer, ForeignKey("amateur_desk_club_invites.id"), nullable=False
    )
    fingerprint = Column(String(64), nullable=False)
    context_hash = Column(String(64), nullable=False)
    proposal = Column(JSON, nullable=False)
    replies = Column(JSON, nullable=False, default=dict)
    approved = Column(Boolean, nullable=False, default=False)
    withdrawn = Column(Boolean, nullable=False, default=False)
    official_name = Column(String(160), nullable=False, default="")
    version = Column(Integer, nullable=False, default=1)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def context(db, roster):
    from .officials import ctx

    return ctx(db, roster.id)


def audit(db, user, action, detail):
    db.add(
        SecurityLog(
            user_id=user.id if user else None,
            action="AMATEUR_DESK_" + action,
            description=detail,
            success=True,
        )
    )


def lock_roster(db, rid):
    r = roster_for(db, rid)
    db.query(AmateurRoster).filter_by(id=rid).update(
        {AmateurRoster.version: AmateurRoster.version}, synchronize_session=False
    )
    db.refresh(r)
    return r


def invite_valid(db, invite):
    try:
        return bool(
            invite
            and invite.active
            and invite.expires_at > datetime.utcnow()
            and invite.context_hash
            == context(db, roster_for(db, invite.roster_id))["hash"]
        )
    except HTTPException:
        return False


def fresh(db, offer):
    r = roster_for(db, offer.roster_id)
    run = db.get(AmateurMatchRun, offer.run_id)
    rule = db.get(AmateurRulebook, run.rulebook_id)
    entries = (
        db.query(AmateurEntry)
        .filter_by(roster_id=r.id)
        .order_by(AmateurEntry.row_number)
        .all()
    )
    return bool(
        r.competition_date
        and rule
        and rule.enabled
        and offer.fingerprint == roster_fingerprint(r, rule, entries)
        and offer.context_hash == context(db, r)["hash"]
        and invite_valid(db, db.get(ClubInvite, offer.red_invite_id))
        and invite_valid(db, db.get(ClubInvite, offer.blue_invite_id))
    )


def state(db, offer):
    if offer.withdrawn:
        return "withdrawn"
    if not fresh(db, offer):
        return "stale"
    replies = offer.replies or {}
    if "declined" in [replies.get(c, {}).get("decision") for c in ("red", "blue")]:
        return "declined"
    both = all(
        replies.get(c, {}).get("decision") == "accepted" for c in ("red", "blue")
    )
    return (
        "staff_approved"
        if both and offer.approved
        else "coach_accepted" if both else "awaiting_coaches"
    )


def athlete_public(db, eid, day):
    from .rules_2026 import age_at

    row = db.get(AmateurEntry, eid)
    d = row.data
    from datetime import date

    return {
        "name": d["first_name"] + " " + d["last_name"],
        "club": d["club"],
        "age": age_at(date.fromisoformat(d["dob"]), day),
        "sex": d.get("sex"),
        "weight_lb": d.get("weight_lb"),
        "bouts": d.get("bouts"),
        "wins": d.get("wins"),
    }


def offer_data(db, o):
    return {
        "id": o.id,
        "red_entry_id": o.red_entry_id,
        "blue_entry_id": o.blue_entry_id,
        "red_invite_id": o.red_invite_id,
        "blue_invite_id": o.blue_invite_id,
        "status": state(db, o),
        "version": o.version,
        "replies": o.replies,
        "official_name": o.official_name,
        "proposal": o.proposal,
    }


class InviteBody(BaseModel):
    club: str = Field(min_length=2, max_length=160)
    coach: str = Field(min_length=2, max_length=160)
    contact: str = Field(default="", max_length=254)
    verified_coach_contact: bool


@router.post("/rosters/{rid}/clubs")
def create_invite(rid: int, body: InviteBody, db=Depends(get_db), user=Depends(access)):
    r = lock_roster(db, rid)
    c = context(db, r)
    if not body.verified_coach_contact:
        raise HTTPException(
            422, "Confirm the coach contact before issuing a private link"
        )
    if not body.club.strip() or not body.coach.strip():
        raise HTTPException(422, "Club and coach are required")
    if (
        db.query(ClubInvite)
        .filter_by(roster_id=rid, club=body.club.strip(), active=True)
        .first()
    ):
        raise HTTPException(
            409, "An active link already exists for this club. Reissue it instead."
        )
    token = secrets.token_urlsafe(32)
    row = ClubInvite(
        roster_id=rid,
        club=body.club.strip(),
        coach=body.coach.strip(),
        contact=body.contact.strip(),
        token_hash=digest(token),
        token_cipher=encrypt(token),
        context_hash=c["hash"],
        expires_at=datetime.utcnow() + timedelta(days=30),
    )
    db.add(row)
    audit(db, user, "CLUB_LINK_CREATED", f"Roster {rid}; staff confirmed coach contact")
    db.commit()
    return {"id": row.id, "notification_sent": False}


class LinkBody(BaseModel):
    active: bool = True


@router.put("/clubs/{invite_id}/link")
def rotate(invite_id: int, body: LinkBody, db=Depends(get_db), user=Depends(access)):
    row = db.get(ClubInvite, invite_id)
    if not row:
        raise HTTPException(404, "Club invitation not found")
    r = lock_roster(db, row.roster_id)
    if body.active and any(
        x.id != row.id
        and x.active
        and x.club.strip().casefold() == row.club.strip().casefold()
        for x in db.query(ClubInvite).filter_by(roster_id=r.id).all()
    ):
        raise HTTPException(
            409, "Another active link exists for this club. Revoke that link first."
        )
    token = secrets.token_urlsafe(32)
    row.active = body.active
    row.token_hash = digest(token)
    row.token_cipher = encrypt(token)
    row.expires_at = datetime.utcnow() + timedelta(days=30)
    if body.active:
        row.context_hash = context(db, r)["hash"]
    for o in db.query(CoachBoutOffer).filter_by(roster_id=r.id).all():
        if row.id in (o.red_invite_id, o.blue_invite_id):
            o.replies = {}
            o.approved = False
            o.withdrawn = True
            o.version += 1
    audit(
        db,
        user,
        "CLUB_LINK_CHANGED",
        f"Roster {r.id}; invite {row.id}; active={body.active}; approvals reset",
    )
    db.commit()
    return {"saved": True}


@router.get("/rosters/{rid}")
def dashboard(rid: int, response: Response, db=Depends(get_db), user=Depends(access)):
    response.headers["Cache-Control"] = "private, no-store"
    r = roster_for(db, rid)
    invites = (
        db.query(ClubInvite).filter_by(roster_id=rid).order_by(ClubInvite.id).all()
    )
    ids = [i.id for i in invites]
    registrations = (
        db.query(ClubRegistration)
        .filter(ClubRegistration.invite_id.in_(ids))
        .order_by(ClubRegistration.id.desc())
        .all()
        if ids
        else []
    )
    offers = [
        offer_data(db, o)
        for o in db.query(CoachBoutOffer)
        .filter_by(roster_id=rid)
        .order_by(CoachBoutOffer.id.desc())
        .all()
    ]
    base = os.getenv("TNG_APP_URL", "https://tngos.tngboxinggym.com").rstrip("/")
    return {
        "clubs": [
            {
                "id": i.id,
                "club": i.club,
                "coach": i.coach,
                "contact": i.contact,
                "active": i.active,
                "valid": invite_valid(db, i),
                "expires_at": i.expires_at.isoformat() + "Z",
                "url": (
                    base + "/amateur/club#token=" + decrypt(i.token_cipher)
                    if i.active
                    else None
                ),
            }
            for i in invites
        ],
        "registrations": [
            {
                "id": x.id,
                "invite_id": x.invite_id,
                "data": x.data,
                "issues": x.issues,
                "status": x.status,
                "version": x.version,
            }
            for x in registrations
        ],
        "offers": offers,
        "summary": {
            "clubs": len(invites),
            "pending_registrations": sum(x.status == "pending" for x in registrations),
            "awaiting_coaches": sum(x["status"] == "awaiting_coaches" for x in offers),
            "ready_for_review": sum(x["status"] == "coach_accepted" for x in offers),
            "approved_proposals": sum(x["status"] == "staff_approved" for x in offers),
        },
    }


class PortalBody(BaseModel):
    token: str = Field(min_length=40, max_length=100)


def portal_for(db, body, request):
    throttle(
        db,
        "amateur-club:ip:" + (request.client.host if request.client else "unknown"),
        60,
    )
    invite = db.query(ClubInvite).filter_by(token_hash=digest(body.token)).first()
    if invite:
        lock_roster(db, invite.roster_id)
        db.refresh(invite)
    if (
        not invite
        or invite.token_hash != digest(body.token)
        or not invite_valid(db, invite)
    ):
        raise HTTPException(
            404,
            "This private club link expired, was revoked, or needs reissuing after event changes",
        )
    return invite


@router.post("/club/portal")
def portal(body: PortalBody, request: Request, response: Response, db=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    i = portal_for(db, body, request)
    r = roster_for(db, i.roster_id)
    c = context(db, r)
    offers = []
    for o in db.query(CoachBoutOffer).filter_by(roster_id=r.id).all():
        if i.id not in (o.red_invite_id, o.blue_invite_id):
            continue
        if state(db, o) in ("stale", "withdrawn"):
            continue
        d = offer_data(db, o)
        side = "red" if i.id == o.red_invite_id else "blue"
        offers.append(
            {
                "id": o.id,
                "version": o.version,
                "status": d["status"],
                "side": side,
                "own_boxer": athlete_public(
                    db,
                    o.red_entry_id if side == "red" else o.blue_entry_id,
                    r.competition_date,
                ),
                "opponent": athlete_public(
                    db,
                    o.blue_entry_id if side == "red" else o.red_entry_id,
                    r.competition_date,
                ),
                "proposal": {
                    k: o.proposal.get(k)
                    for k in (
                        "division",
                        "rounds",
                        "max_round_minutes",
                        "weight_gap_lb",
                        "bout_gap",
                        "novice_open_review_required",
                        "coed",
                        "masters",
                        "winning_percentages_missing",
                    )
                },
                "your_reply": (o.replies or {}).get(side),
            }
        )
    return {
        "club": i.club,
        "coach": i.coach,
        "event": {
            "name": c["name"],
            "date": r.competition_date.isoformat(),
            "venue": c["venue"],
        },
        "offers": offers,
        "registrations": [
            {
                "name": x.data.get("first_name", "")
                + " "
                + x.data.get("last_name", ""),
                "status": x.status,
                "needs_correction": bool(x.issues),
            }
            for x in db.query(ClubRegistration)
            .filter_by(invite_id=i.id)
            .order_by(ClubRegistration.id.desc())
            .limit(50)
            .all()
        ],
        "registration_count": db.query(ClubRegistration)
        .filter_by(invite_id=i.id)
        .count(),
    }


class RegistrationBody(PortalBody):
    request_key: str = Field(min_length=32, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    athlete: dict[str, str]
    authorized_to_submit: bool


@router.post("/club/register")
def register(
    body: RegistrationBody, request: Request, response: Response, db=Depends(get_db)
):
    response.headers["Cache-Control"] = "no-store"
    i = portal_for(db, body, request)
    if not body.authorized_to_submit:
        raise HTTPException(422, "Confirm authorization to submit this boxer’s details")
    if len(body.athlete) > 25 or any(len(v) > 500 for v in body.athlete.values()):
        raise HTTPException(422, "Registration fields are too large")
    allowed = {
        "member_id",
        "first_name",
        "last_name",
        "dob",
        "sex",
        "declared_weight",
        "bouts",
        "wins",
        "city",
        "state",
        "lbc",
        "masters_class",
    }
    raw = {k: v for k, v in body.athlete.items() if k in allowed}
    raw.update(club=i.club, coach_first_name=i.coach, coach_last_name="")
    data, issues = normalize_row(raw)
    fp = digest(json.dumps({"invite": i.id, "data": data}, sort_keys=True))
    existing = (
        db.query(ClubRegistration).filter_by(request_key=body.request_key).first()
    )
    if existing:
        if existing.payload_hash != fp:
            raise HTTPException(
                409, "Submission key already used for a different registration"
            )
        return {"received": True}
    row = ClubRegistration(
        invite_id=i.id,
        request_key=body.request_key,
        payload_hash=fp,
        data=data,
        issues=issues,
    )
    db.add(row)
    audit(
        db,
        None,
        "REGISTRATION_SUBMITTED",
        f"Club invitation {i.id}; staff review required",
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        old = db.query(ClubRegistration).filter_by(request_key=body.request_key).first()
        if not old or old.payload_hash != fp:
            raise HTTPException(
                409, "Registration must be retried with a new submission key"
            )
    return {"received": True}


class RegistrationReview(BaseModel):
    version: int = Field(ge=1)
    decision: Literal["accept", "decline"]


@router.put("/registrations/{registration_id}")
def review_registration(
    registration_id: int,
    body: RegistrationReview,
    db=Depends(get_db),
    user=Depends(access),
):
    row = db.get(ClubRegistration, registration_id)
    if not row:
        raise HTTPException(404, "Registration not found")
    i = db.get(ClubInvite, row.invite_id)
    r = lock_roster(db, i.roster_id)
    db.refresh(row)
    if row.version != body.version or row.status != "pending":
        raise HTTPException(
            409, "Registration was already reviewed. Refresh the dashboard."
        )
    if body.decision == "accept":
        data, issues = normalize_row(row.data)
        if issues:
            raise HTTPException(
                422,
                "Registration needs data correction. Ask the coach for a corrected submission or decline it.",
            )
        entries = db.query(AmateurEntry).filter_by(roster_id=r.id).all()
        if len(entries) >= 1000:
            raise HTTPException(422, "This roster has reached the 1,000-boxer limit")
        if any(e.data.get("member_id") == data["member_id"] for e in entries):
            raise HTTPException(
                409,
                "This USA Boxing ID is already on the roster; review the existing profile",
            )
        entry = AmateurEntry(
            roster_id=r.id,
            row_number=max([e.row_number for e in entries], default=0) + 1,
            data=data,
            issues=[],
            excluded=False,
        )
        db.add(entry)
        db.flush()
        row.entry_id = entry.id
        r.version += 1
    row.status = "accepted" if body.decision == "accept" else "declined"
    row.version += 1
    audit(
        db,
        user,
        "REGISTRATION_REVIEWED",
        f"Roster {r.id}; registration {row.id}; {row.status}",
    )
    db.commit()
    return {"status": row.status}


class OfferBody(BaseModel):
    run_id: int
    red_entry_id: int
    blue_entry_id: int
    red_invite_id: int
    blue_invite_id: int


@router.post("/rosters/{rid}/offers")
def create_offer(rid: int, body: OfferBody, db=Depends(get_db), user=Depends(access)):
    r = lock_roster(db, rid)
    c = context(db, r)
    run = db.get(AmateurMatchRun, body.run_id)
    if not run or run.roster_id != rid:
        raise HTTPException(422, "Choose a match run from this roster")
    proposal = next(
        (
            p
            for p in run.result.get("proposals", [])
            if p["red_entry_id"] == body.red_entry_id
            and p["blue_entry_id"] == body.blue_entry_id
        ),
        None,
    )
    if not proposal:
        raise HTTPException(422, "Choose an existing generated proposal")
    latest = (
        db.query(AmateurMatchRun)
        .filter_by(roster_id=rid)
        .order_by(AmateurMatchRun.id.desc())
        .first()
    )
    if latest.id != run.id:
        raise HTTPException(409, "Use the latest generated match run")
    for eid, iid in [
        (body.red_entry_id, body.red_invite_id),
        (body.blue_entry_id, body.blue_invite_id),
    ]:
        i = db.get(ClubInvite, iid)
        entry = db.get(AmateurEntry, eid)
        if (
            not i
            or i.roster_id != rid
            or not invite_valid(db, i)
            or i.club.casefold() != entry.data["club"].strip().casefold()
        ):
            raise HTTPException(
                422, "Select a current coach invitation for the boxer’s exact club"
            )
    if body.red_invite_id == body.blue_invite_id:
        raise HTTPException(
            422, "Separate coach approvals are required for both corners"
        )
    for old in db.query(CoachBoutOffer).filter_by(roster_id=rid).all():
        if state(db, old) not in ("stale", "declined", "withdrawn") and {
            old.red_entry_id,
            old.blue_entry_id,
        } & {body.red_entry_id, body.blue_entry_id}:
            raise HTTPException(409, "A boxer already has an active offer")
    o = CoachBoutOffer(
        roster_id=rid,
        run_id=run.id,
        red_entry_id=body.red_entry_id,
        blue_entry_id=body.blue_entry_id,
        red_invite_id=body.red_invite_id,
        blue_invite_id=body.blue_invite_id,
        fingerprint=run.roster_fingerprint,
        context_hash=c["hash"],
        proposal=proposal,
        replies={},
    )
    db.add(o)
    db.flush()
    if not fresh(db, o):
        raise HTTPException(
            409, "Roster or rules changed. Generate new proposals first."
        )
    audit(db, user, "OFFER_CREATED", f"Roster {rid}; offer {o.id}; no message sent")
    db.commit()
    return {"id": o.id, "notification_sent": False}


class CoachReply(PortalBody):
    version: int = Field(ge=1)
    decision: Literal["accepted", "declined"]
    note: str = Field(default="", max_length=1000)
    reviewed_matchup: bool


@router.post("/club/offers/{offer_id}/reply")
def reply(
    offer_id: int,
    body: CoachReply,
    request: Request,
    response: Response,
    db=Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    i = portal_for(db, body, request)
    r = lock_roster(db, i.roster_id)
    o = db.get(CoachBoutOffer, offer_id)
    if not o or o.roster_id != r.id or i.id not in (o.red_invite_id, o.blue_invite_id):
        raise HTTPException(404, "Offer not found")
    if (
        o.version != body.version
        or not fresh(db, o)
        or o.withdrawn
        or state(db, o) == "declined"
    ):
        raise HTTPException(
            409, "This offer changed or expired. Refresh before responding."
        )
    if body.decision == "accepted" and competing_offer(db, o):
        raise HTTPException(
            409, "A boxer has another active offer. Event staff must resolve it first."
        )
    if not body.reviewed_matchup:
        raise HTTPException(
            422,
            "Confirm that you reviewed the boxer, opponent and preliminary match details",
        )
    side = "red" if i.id == o.red_invite_id else "blue"
    o.replies = {
        **(o.replies or {}),
        side: {
            "decision": body.decision,
            "note": body.note.strip(),
            "coach": i.coach,
            "at": datetime.utcnow().isoformat() + "Z",
        },
    }
    o.approved = False
    o.official_name = ""
    o.version += 1
    audit(
        db, None, "COACH_RESPONSE", f"Offer {o.id}; invitation {i.id}; {body.decision}"
    )
    db.commit()
    return {"status": state(db, o)}


def competing_offer(db, offer):
    return any(
        x.id != offer.id
        and {x.red_entry_id, x.blue_entry_id}
        & {offer.red_entry_id, offer.blue_entry_id}
        and state(db, x) in ("awaiting_coaches", "coach_accepted", "staff_approved")
        for x in db.query(CoachBoutOffer).filter_by(roster_id=offer.roster_id).all()
    )


class FinalReview(BaseModel):
    version: int = Field(ge=1)
    decision: Literal["approve", "withdraw"]
    official_name: str = Field(default="", max_length=160)
    eligibility_reviewed: bool = False


@router.put("/offers/{offer_id}/review")
def final_review(
    offer_id: int, body: FinalReview, db=Depends(get_db), user=Depends(access)
):
    o = db.get(CoachBoutOffer, offer_id)
    if not o:
        raise HTTPException(404, "Offer not found")
    lock_roster(db, o.roster_id)
    db.refresh(o)
    if o.version != body.version:
        raise HTTPException(409, "Offer changed. Refresh before reviewing.")
    if body.decision == "approve":
        if competing_offer(db, o):
            raise HTTPException(
                409, "Resolve the boxer’s other active offer before approving"
            )
        if state(db, o) != "coach_accepted":
            raise HTTPException(
                409, "Both coaches must accept a current proposal before final review"
            )
        if not body.eligibility_reviewed or len(body.official_name.strip()) < 2:
            raise HTTPException(
                422,
                "Record the Official in Charge and eligibility review before approving",
            )
        o.approved = True
        o.official_name = body.official_name.strip()
    else:
        o.withdrawn = True
        o.approved = False
    o.version += 1
    audit(
        db,
        user,
        "FINAL_REVIEW",
        f"Offer {o.id}; {body.decision}; OIC {body.official_name.strip()}; eligibility reviewed={body.eligibility_reviewed}; preliminary amateur proposal only",
    )
    db.commit()
    return {"status": state(db, o), "actual_card_changed": False}


class WorkspaceBody(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    competition_date: date
    request_key: str = Field(min_length=32, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")


@router.post("/rosters")
def create_workspace(body: WorkspaceBody, db=Depends(get_db), user=Depends(access)):
    from .rosters import DEFAULT_PREFERENCES

    marker = digest("amateur-desk-workspace:" + body.request_key)
    prior = db.query(AmateurRoster).filter_by(file_hash=marker).first()
    if prior:
        if (
            prior.name != body.name.strip()
            or prior.competition_date != body.competition_date
        ):
            raise HTTPException(
                409, "Workspace request was already used for different details"
            )
        return {"roster_id": prior.id}
    if len(body.name.strip()) < 2:
        raise HTTPException(422, "Enter a workspace name")
    row = AmateurRoster(
        name=body.name.strip(),
        file_name="Club registration workspace",
        file_hash=marker,
        competition_date=body.competition_date,
        created_by=user.id,
        preferences=dict(DEFAULT_PREFERENCES),
    )
    db.add(row)
    try:
        db.flush()
        audit(
            db,
            user,
            "WORKSPACE_CREATED",
            f"Amateur roster {row.id}; no professional event, messages or card created",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        prior = db.query(AmateurRoster).filter_by(file_hash=marker).first()
        if (
            not prior
            or prior.name != body.name.strip()
            or prior.competition_date != body.competition_date
        ):
            raise HTTPException(409, "Refresh and retry workspace creation")
        return {"roster_id": prior.id}
    return {"roster_id": row.id}
