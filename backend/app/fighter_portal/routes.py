from app.matchmaker.ticket_terms import contract_terms
from app.mail.delivery import send_email, email_configured
from app.ticketing.sales_links import public_sales_url
import json
from fastapi.responses import StreamingResponse
from reportlab.lib.pagesizes import LETTER
import hashlib
import os
import secrets
import base64
import io
import qrcode
from datetime import datetime, timedelta

import resend
from fastapi import Request, APIRouter, Depends, Header, HTTPException, UploadFile, File, Response
from sqlalchemy.orm import Session

from ..core.dependencies import current_user
from ..auth import decode_token, hash_password, create_token
from ..database import Base, engine, get_db
from ..models import User
from ..matchmaker.models import (
    BoxingFighter,
    BoxingEvent,
    BoxingBout,
    BoxingContract, BoxingSignedContractDocument,
    BoxingContractSignature,
)
from ..ticketing.models import EventSeller, IssuedTicket, SellerPayout
from .models import FighterAccount, FighterInvite, FighterPhoto, FighterPortalVideo
from .schemas import ActivateFighterIn, InviteFighterIn


Base.metadata.create_all(bind=engine)


def _youtube_video_id(value):
    raw = str(value or "").strip()

    if not raw:
        return ""

    if "youtu.be/" in raw:
        return raw.split("youtu.be/", 1)[1].split("?", 1)[0].split("/", 1)[0]

    if "youtube.com/watch" in raw and "v=" in raw:
        return raw.split("v=", 1)[1].split("&", 1)[0]

    if "youtube.com/shorts/" in raw:
        return raw.split("youtube.com/shorts/", 1)[1].split("?", 1)[0].split("/", 1)[0]

    if "youtube.com/embed/" in raw:
        return raw.split("youtube.com/embed/", 1)[1].split("?", 1)[0].split("/", 1)[0]

    # Allow direct 11-character YouTube video IDs.
    if len(raw) == 11 and "/" not in raw:
        return raw

    return ""


router = APIRouter(
    prefix="/api/fighter",
    tags=["Fighter Portal"],
)


def _contract_signature_snapshot(contract):
    """
    Authoritative server-side snapshot of every material
    term used by the official fighter contract.
    """
    snapshot = {
        "template_version":
            "oklahoma-boxing-contract-v1",
        "contract_id":
            contract.id,
        "event_id":
            contract.event_id,
        "bout_id":
            contract.bout_id,
        "fighter_id":
            contract.fighter_id,
        "opponent_id":
            contract.opponent_id,
        "corner":
            contract.corner,
        "contract_date":
            contract.contract_date,
        "boxer_name":
            contract.boxer_name,
        "boxer_federal_id":
            contract.boxer_federal_id,
        "boxer_address":
            contract.boxer_address,
        "boxer_phone":
            contract.boxer_phone,
        "boxer_manager":
            contract.boxer_manager,
        "opponent_name":
            contract.opponent_name,
        "rounds":
            contract.rounds,
        "maximum_weight":
            contract.maximum_weight,
        "event_name":
            contract.event_name,
        "event_date":
            contract.event_date,
        "venue":
            contract.venue,
        "venue_address":
            contract.venue_address,
        "promoter_name":
            contract.promoter_name,
        "promoter_address":
            contract.promoter_address,
        "promoter_phone":
            contract.promoter_phone,
        "promoter_matchmaker":
            contract.promoter_matchmaker,
        "gross_purse":
            contract.gross_purse,
        "ticket_commission_percent":
            getattr(
                contract,
                "ticket_commission_percent",
                0,
            )
            or 0,
        "travel_type":
            getattr(
                contract,
                "travel_type",
                "",
            ),
        "travel_paid_by":
            getattr(
                contract,
                "travel_paid_by",
                "",
            ),
        "travel_expense":
            contract.travel_expense,
        "hotel_provided":
            getattr(
                contract,
                "hotel_provided",
                "",
            ),
        "hotel_name":
            getattr(
                contract,
                "hotel_name",
                "",
            ),
        "hotel_nights":
            getattr(
                contract,
                "hotel_nights",
                0,
            ),
        "per_diem_daily":
            getattr(
                contract,
                "per_diem_daily",
                0,
            ),
        "per_diem_days":
            getattr(
                contract,
                "per_diem_days",
                0,
            ),
        "per_diem_total":
            getattr(
                contract,
                "per_diem_total",
                0,
            ),
        "deductions":
            contract.deductions,
        "boxer_paid":
            contract.boxer_paid,
        "additional_terms":
            contract_terms(contract.additional_terms),
        "cancellation_pay":
            contract.cancellation_pay,
    }

    # Stable JSON means the same terms always produce
    # the same hash.
    snapshot_json = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )

    snapshot_hash = hashlib.sha256(
        snapshot_json.encode("utf-8")
    ).hexdigest()

    return snapshot_json, snapshot_hash


def _linked_fighter_account(
    user,
    db: Session,
):
    if user.role=='manager':
        from app.managers.access import delegated_account
        account=delegated_account(db,user)
        fighter=db.get(BoxingFighter,account.fighter_id)
        if not fighter:raise HTTPException(404,'Boxer profile not found')
        return account,fighter
    account = (
        db.query(FighterAccount)
        .filter(
            FighterAccount.user_id
            == user.id
        )
        .first()
    )

    if not account:
        raise HTTPException(
            status_code=403,
            detail=(
                "This login is not linked "
                "to a fighter account."
            ),
        )

    fighter = (
        db.query(BoxingFighter)
        .filter(
            BoxingFighter.id
            == account.fighter_id
        )
        .first()
    )

    if not fighter:
        raise HTTPException(
            status_code=404,
            detail="Linked fighter profile not found.",
        )

    return account, fighter


def _token_hash(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()



def require_admin(user: User):
    if user.role not in ("admin", "staff"):
        raise HTTPException(
            status_code=403,
            detail="Admin/staff only",
        )


def fighter_account_for_user(
    db: Session,
    user: User,
) -> FighterAccount:

    if user.role=='manager':
        from app.managers.access import delegated_account
        return delegated_account(db,user)
    if user.role != "fighter":
        raise HTTPException(
            status_code=403,
            detail="Fighter account required",
        )

    account = (
        db.query(FighterAccount)
        .filter(
            FighterAccount.user_id == user.id
        )
        .first()
    )

    if not account:
        raise HTTPException(
            status_code=403,
            detail="Fighter account not linked",
        )

    return account


@router.get(
    "/admin/{fighter_id}/invite-status"
)
def fighter_invite_status(
    fighter_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)

    fighter = (
        db.query(BoxingFighter)
        .filter(
            BoxingFighter.id == fighter_id
        )
        .first()
    )

    if not fighter:
        raise HTTPException(
            status_code=404,
            detail="Fighter not found",
        )

    account = (
        db.query(FighterAccount)
        .filter(
            FighterAccount.fighter_id
            == fighter_id
        )
        .first()
    )

    if account:
        return {
            "status": "active",
            "activated": True,
            "invite_pending": False,
            "fighter_id": fighter.id,
            "email": fighter.email,
            "message": (
                "Fighter login is active."
            ),
        }

    active_invite = (
        db.query(FighterInvite)
        .filter(
            FighterInvite.fighter_id
            == fighter_id,
            FighterInvite.used_at == None,
            FighterInvite.expires_at
            > datetime.utcnow(),
        )
        .order_by(
            FighterInvite.created_at.desc()
        )
        .first()
    )

    if active_invite:
        return {
            "status": "invite_sent",
            "activated": False,
            "invite_pending": True,
            "fighter_id": fighter.id,
            "email": fighter.email,
            "sent_at": active_invite.created_at,
            "expires_at": (
                active_invite.expires_at
            ),
            "message": (
                "Fighter activation email "
                "already sent."
            ),
        }

    return {
        "status": "not_invited",
        "activated": False,
        "invite_pending": False,
        "fighter_id": fighter.id,
        "email": fighter.email,
        "message": (
            "Fighter login has not been "
            "activated."
        ),
    }


@router.post("/admin/invite")
def create_fighter_invite(
    data: InviteFighterIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)

    fighter = (
        db.query(BoxingFighter)
        .filter(
            BoxingFighter.id
            == data.fighter_id
        )
        .first()
    )

    if not fighter:
        raise HTTPException(
            status_code=404,
            detail="Fighter not found",
        )

    email = (
        fighter.email or ""
    ).strip().lower()

    if not email:
        raise HTTPException(
            status_code=400,
            detail=(
                "Fighter needs an email "
                "address"
            ),
        )

    existing_account = (
        db.query(FighterAccount)
        .filter(
            FighterAccount.fighter_id
            == fighter.id
        )
        .first()
    )

    if existing_account:
        raise HTTPException(
            status_code=409,
            detail=(
                "Fighter account already "
                "activated"
            ),
        )

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if (
        existing_user
        and existing_user.role
        != "fighter"
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "That email is already used "
                "by another TNGOS account"
            ),
        )

    active_invite = (
        db.query(FighterInvite)
        .filter(
            FighterInvite.fighter_id
            == fighter.id,
            FighterInvite.used_at == None,
            FighterInvite.expires_at
            > datetime.utcnow(),
        )
        .order_by(
            FighterInvite.created_at.desc()
        )
        .first()
    )

    if active_invite:
        # Invalidate the old invite so a fresh activation
        # token can be issued immediately.
        active_invite.expires_at = datetime.utcnow()
        db.commit()

    raw_token = secrets.token_urlsafe(32)

    invite = FighterInvite(
        fighter_id=fighter.id,
        token_hash=_token_hash(raw_token),
        expires_at=(
            datetime.utcnow()
            + timedelta(days=7)
        ),
    )

    db.add(invite)
    db.commit()

    activation_path = (
        "/fighter/activate"
        f"?token={raw_token}"
    )

    frontend_url = os.getenv(
        "FRONTEND_URL",
        "https://tngos.tngboxinggym.com",
    ).rstrip("/")

    activation_url = (
        f"{frontend_url}{activation_path}"
    )

    resend_api_key = os.getenv(
        "RESEND_API_KEY"
    )

    sender_email = os.getenv(
        "RESEND_FROM_EMAIL",
        (
            "TNG Boxing "
            "<marketing@tngboxinggym.com>"
        ),
    )

    email_sent = False
    email_error = None

    if email_configured():
        try:
            resend.api_key = resend_api_key

            send_email(
                {
                    "from": sender_email,
                    "to": [email],
                    "subject": (
                        "Activate Your TNG "
                        "Fighter Portal"
                    ),
                    "html": f"""
                    <div
                      style="
                        font-family:Arial,sans-serif;
                        max-width:600px;
                        margin:auto;
                      "
                    >
                      <h2>
                        Welcome to the
                        TNG Fighter Portal
                      </h2>

                      <p>
                        Hello
                        <strong>
                          {fighter.legal_name}
                        </strong>,
                      </p>

                      <p>
                        Your TNG fighter account
                        is ready.
                      </p>

                      <p>
                        Use the button below to
                        create your password and
                        activate your Fighter
                        Portal access.
                      </p>

                      <p style="margin:30px 0;">
                        <a
                          href="{activation_url}"
                          style="
                            background:#d71920;
                            color:#ffffff;
                            padding:14px 22px;
                            text-decoration:none;
                            border-radius:6px;
                            font-weight:bold;
                          "
                        >
                          Activate Fighter Portal
                        </a>
                      </p>

                      <p>
                        This activation link
                        expires in 7 days.
                      </p>

                      <p>
                        Your Fighter Portal will
                        give you access to your
                        fight information,
                        contracts, medical
                        requirements, ticket
                        sales and commissions.
                      </p>

                      <p>
                        After activation, sign in
                        at
                        <strong>
                          tngos.tngboxinggym.com
                        </strong>
                        using your email and
                        password.
                      </p>

                      <p>
                        <strong>
                          TNG Boxing —
                          Earned Not Given
                        </strong>
                      </p>
                    </div>
                    """,
                }
            )

            email_sent = True

        except Exception as exc:
            email_error = str(exc)

    else:
        email_error = (
            "Email is not configured. Connect Microsoft 365 in System Overview."
        )

    return {
        "fighter_id": fighter.id,
        "email": email,
        "activation_token": raw_token,
        "activation_path": activation_path,
        "activation_url": activation_url,
        "expires_at": invite.expires_at,
        "email_sent": email_sent,
        "email_error": email_error,
    }


@router.post("/activate")
def activate_fighter(
    data: ActivateFighterIn,
    db: Session = Depends(get_db),
):
    if data.password != data.confirm_password:
        raise HTTPException(
            status_code=400,
            detail="Passwords do not match",
        )

    if len(data.password) < 8:
        raise HTTPException(
            status_code=400,
            detail=(
                "Password must be at least "
                "8 characters"
            ),
        )

    invite = (
        db.query(FighterInvite)
        .filter(
            FighterInvite.token_hash
            == _token_hash(data.token)
        )
        .first()
    )

    if (
        not invite
        or invite.used_at is not None
        or invite.expires_at
        < datetime.utcnow()
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Activation link is invalid "
                "or expired"
            ),
        )

    fighter = (
        db.query(BoxingFighter)
        .filter(
            BoxingFighter.id
            == invite.fighter_id
        )
        .first()
    )

    if not fighter:
        raise HTTPException(
            status_code=404,
            detail="Fighter not found",
        )

    email = (
        fighter.email or ""
    ).strip().lower()

    if not email:
        raise HTTPException(
            status_code=400,
            detail=(
                "Fighter does not have "
                "an email address"
            ),
        )

    user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if (
        user
        and user.role != "fighter"
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "That email is already used "
                "by a non-fighter TNGOS "
                "account"
            ),
        )

    if not user:
        user = User(
            name=fighter.legal_name,
            email=email,
            password_hash=hash_password(
                data.password
            ),
            role="fighter",
            active=True,
        )

        db.add(user)
        db.flush()

    else:
        user.name = fighter.legal_name
        user.password_hash = hash_password(
            data.password
        )
        user.role = "fighter"
        user.active = True

    existing = (
        db.query(FighterAccount)
        .filter(
            FighterAccount.fighter_id
            == fighter.id
        )
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail=(
                "Fighter account already "
                "activated"
            ),
        )

    account = FighterAccount(
        fighter_id=fighter.id,
        user_id=user.id,
    )

    db.add(account)

    invite.used_at = datetime.utcnow()

    db.commit()

    return {
        "ok": True,
        "fighter_id": fighter.id,
        "message": (
            "Fighter account activated. "
            "You can now sign in with your "
            "email and password."
        ),
    }





def _require_fighter_portal_admin(user):
    role = str(getattr(user, "role", "") or "").strip().lower()
    if role not in {"admin", "staff"}:
        raise HTTPException(
            status_code=403,
            detail="Admin or staff access required",
        )



@router.post("/admin/fighters/{fighter_id}/preview-token")
def admin_create_fighter_preview_token(
    fighter_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    _require_fighter_portal_admin(user)

    fighter = (
        db.query(BoxingFighter)
        .filter(BoxingFighter.id == fighter_id)
        .first()
    )

    if not fighter:
        raise HTTPException(
            status_code=404,
            detail="Fighter not found",
        )

    account = (
        db.query(FighterAccount)
        .filter(FighterAccount.fighter_id == fighter.id)
        .first()
    )

    if not account:
        raise HTTPException(
            status_code=404,
            detail="This fighter does not have an active portal account",
        )

    fighter_user = (
        db.query(User)
        .filter(User.id == account.user_id)
        .first()
    )

    if not fighter_user:
        raise HTTPException(
            status_code=404,
            detail="Fighter portal user not found",
        )

    if not fighter_user.active:
        raise HTTPException(
            status_code=409,
            detail="Fighter portal access is disabled",
        )

    token = create_token(
        {
            "sub": str(fighter_user.id),
            "role": "fighter",
            "preview": True,
            "admin_sub": str(user.id),
        },
        minutes=10,
    )

    return {
        "fighter_id": fighter.id,
        "fighter_name": fighter.legal_name,
        "token": token,
        "expires_in_minutes": 10,
    }


@router.get("/admin/fighters/{fighter_id}/portal-account")
def admin_get_fighter_portal_account(
    fighter_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    _require_fighter_portal_admin(user)

    fighter = (
        db.query(BoxingFighter)
        .filter(BoxingFighter.id == fighter_id)
        .first()
    )

    if not fighter:
        raise HTTPException(
            status_code=404,
            detail="Fighter not found",
        )

    account = (
        db.query(FighterAccount)
        .filter(FighterAccount.fighter_id == fighter_id)
        .first()
    )

    linked_user = None

    if account:
        linked_user = (
            db.query(User)
            .filter(User.id == account.user_id)
            .first()
        )

    return {
        "fighter_id": fighter.id,
        "fighter_name": fighter.legal_name,
        "fighter_email": fighter.email or "",
        "portal_account_exists": bool(account and linked_user),
        "user_id": linked_user.id if linked_user else None,
        "login_email": linked_user.email if linked_user else "",
        "active": bool(linked_user.active) if linked_user else False,
    }


@router.patch("/admin/fighters/{fighter_id}/portal-account")
def admin_save_fighter_portal_account(
    fighter_id: int,
    data: dict,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    _require_fighter_portal_admin(user)

    fighter = (
        db.query(BoxingFighter)
        .filter(BoxingFighter.id == fighter_id)
        .first()
    )

    if not fighter:
        raise HTTPException(
            status_code=404,
            detail="Fighter not found",
        )

    account = (
        db.query(FighterAccount)
        .filter(FighterAccount.fighter_id == fighter_id)
        .first()
    )

    linked_user = None

    if account:
        linked_user = (
            db.query(User)
            .filter(User.id == account.user_id)
            .first()
        )

    login_email = str(
        data.get("login_email")
        or (linked_user.email if linked_user else "")
        or fighter.email
        or ""
    ).strip().lower()

    if not login_email or "@" not in login_email:
        raise HTTPException(
            status_code=400,
            detail="A valid portal login email is required",
        )

    password = str(data.get("password") or "")

    if password and len(password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters",
        )

    existing_user = (
        db.query(User)
        .filter(User.email.ilike(login_email))
        .first()
    )

    if existing_user and (
        linked_user is None
        or existing_user.id != linked_user.id
    ):
        other_account = (
            db.query(FighterAccount)
            .filter(FighterAccount.user_id == existing_user.id)
            .first()
        )

        if existing_user.role != "fighter" or other_account:
            raise HTTPException(
                status_code=409,
                detail="That login email is already in use",
            )

    if not linked_user:
        if not password:
            raise HTTPException(
                status_code=400,
                detail=(
                    "A password is required when creating "
                    "fighter portal access"
                ),
            )

        if existing_user:
            linked_user = existing_user
            linked_user.name = fighter.legal_name
            linked_user.email = login_email
            linked_user.password_hash = hash_password(password)
            linked_user.role = "fighter"
            linked_user.active = bool(
                data.get("active", True)
            )
            linked_user.failed_login_attempts = 0
            linked_user.locked_until = None
        else:
            linked_user = User(
                name=fighter.legal_name,
                email=login_email,
                password_hash=hash_password(password),
                role="fighter",
                active=bool(data.get("active", True)),
            )

            db.add(linked_user)
            db.flush()

        if account:
            account.user_id = linked_user.id
        else:
            account = FighterAccount(
                fighter_id=fighter.id,
                user_id=linked_user.id,
            )
            db.add(account)

    else:
        duplicate_user = (
            db.query(User)
            .filter(
                User.email.ilike(login_email),
                User.id != linked_user.id,
            )
            .first()
        )

        if duplicate_user:
            raise HTTPException(
                status_code=409,
                detail="That login email is already in use",
            )

        linked_user.name = fighter.legal_name
        linked_user.email = login_email
        linked_user.role = "fighter"

        if "active" in data:
            linked_user.active = bool(data.get("active"))

        if password:
            linked_user.password_hash = hash_password(password)
            linked_user.failed_login_attempts = 0
            linked_user.locked_until = None

    db.commit()
    db.refresh(linked_user)

    return {
        "ok": True,
        "fighter_id": fighter.id,
        "user_id": linked_user.id,
        "login_email": linked_user.email,
        "active": bool(linked_user.active),
        "message": (
            "Fighter portal account updated successfully."
        ),
    }


@router.get("/me/contracts")
def my_contracts(
    db: Session = Depends(get_db),
    user=Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    contracts = (
        db.query(BoxingContract)
        .filter(
            BoxingContract.fighter_id
            == fighter.id
        )
        .order_by(
            BoxingContract.id.desc()
        )
        .all()
    )

    # Fighter Portal should show only the current agreement,
    # not historical/declined/replaced contracts.
    #
    # We preserve every contract in the database for admin
    # history and audit purposes, but hide stale records here.
    visible_contracts = []
    seen_bouts = set()

    hidden_statuses = {
        "declined",
        "cancelled",
        "canceled",
        "completed",
        "replaced",
        "expired",
        "void",
        "deleted",
    }

    hidden_bout_statuses = {
        "cancelled",
        "canceled",
        "completed",
        "void",
        "deleted",
    }

    for contract in contracts:
        contract_status = str(
            contract.status or ""
        ).strip().lower()

        if contract_status in hidden_statuses:
            continue

        bout = None

        if contract.bout_id:
            bout = (
                db.query(BoxingBout)
                .filter(
                    BoxingBout.id == contract.bout_id
                )
                .first()
            )

            # If the bout was removed, the fighter should
            # no longer see its contract.
            if not bout:
                continue

            bout_status = str(
                getattr(bout, "status", "") or ""
            ).strip().lower()

            if bout_status in hidden_bout_statuses:
                continue

        # Query is newest-first, so keeping the first contract
        # for a bout automatically hides superseded duplicates.
        #
        # Fallback key handles older records without a bout_id.
        contract_key = (
            ("bout", contract.bout_id)
            if contract.bout_id
            else (
                "legacy",
                contract.event_id,
                contract.opponent_id,
            )
        )

        if contract_key in seen_bouts:
            continue

        seen_bouts.add(contract_key)
        visible_contracts.append(contract)

    contracts = visible_contracts

    contract_ids = [
        row.id
        for row in contracts
    ]

    signature_ids = {row.contract_id for row in db.query(BoxingContractSignature).filter(
        BoxingContractSignature.contract_id.in_(contract_ids), BoxingContractSignature.agreed.is_(True)
    ).all()} if contract_ids else set()
    documents = {}

    if contract_ids:
        document_rows = (
            db.query(
                BoxingSignedContractDocument
            )
            .filter(
                BoxingSignedContractDocument.contract_id.in_(
                    contract_ids
                )
            )
            .all()
        )

        documents = {
            row.contract_id: row
            for row in document_rows
        }

    return {
        "fighter_id": fighter.id,
        "contracts": [
            {
                "contract_id": row.id,
                "event_id": row.event_id,
                "bout_id": row.bout_id,
                "status": row.status,

                # Adobe Acrobat Sign
                "signature_provider":
                    row.signature_provider or "tng",

                "adobe_agreement_id":
                    row.adobe_agreement_id or "",

                "adobe_status":
                    row.adobe_status or "",

                "adobe_signing_available":
                    bool(
                        row.adobe_agreement_id
                        and str(
                            row.adobe_status or ""
                        ).upper()
                        not in {
                            "SIGNED",
                            "CANCELLED",
                            "ABORTED",
                            "EXPIRED",
                        }
                    ),

                "adobe_signed_at":
                    row.adobe_signed_at,

                # DocuSign
                "docusign_envelope_id":
                    getattr(
                        row,
                        "docusign_envelope_id",
                        "",
                    ) or "",

                "docusign_status":
                    getattr(
                        row,
                        "docusign_status",
                        "",
                    ) or "",

                "docusign_signing_available":
                    bool(
                        getattr(
                            row,
                            "docusign_envelope_id",
                            "",
                        )
                        and str(
                            getattr(
                                row,
                                "docusign_status",
                                "",
                            )
                            or ""
                        ).lower()
                        not in {
                            "completed",
                            "voided",
                            "declined",
                            "deleted",
                        }
                    ),

                "docusign_signed_at":
                    getattr(
                        row,
                        "docusign_signed_at",
                        None,
                    ),

                "contract_date":
                    row.contract_date,
                "boxer_name":
                    row.boxer_name,
                "boxer_federal_id":
                    row.boxer_federal_id,
                "boxer_address":
                    row.boxer_address,
                "boxer_phone":
                    row.boxer_phone,
                "boxer_manager":
                    row.boxer_manager,
                "promoter_name":
                    row.promoter_name,
                "promoter_address":
                    row.promoter_address,
                "promoter_phone":
                    row.promoter_phone,
                "promoter_matchmaker":
                    row.promoter_matchmaker,
                "event_name":
                    row.event_name,
                "event_date":
                    row.event_date,
                "venue":
                    row.venue,
                "venue_address":
                    row.venue_address,
                "opponent_name":
                    row.opponent_name,
                "rounds":
                    row.rounds,
                "maximum_weight":
                    row.maximum_weight,
                "gross_purse":
                    row.gross_purse,
                "ticket_commission_percent":
                    getattr(
                        row,
                        "ticket_commission_percent",
                        0,
                    )
                    or 0,
                "deductions":
                    row.deductions,
                "cancellation_pay":
                    row.cancellation_pay,
                "travel_type":
                    getattr(
                        row,
                        "travel_type",
                        "",
                    ),
                "travel_paid_by":
                    getattr(
                        row,
                        "travel_paid_by",
                        "",
                    ),
                "travel_expense":
                    row.travel_expense,
                "hotel_provided":
                    getattr(
                        row,
                        "hotel_provided",
                        "",
                    ),
                "hotel_name":
                    getattr(
                        row,
                        "hotel_name",
                        "",
                    ),
                "hotel_nights":
                    getattr(
                        row,
                        "hotel_nights",
                        0,
                    ),
                "per_diem_daily":
                    getattr(
                        row,
                        "per_diem_daily",
                        0,
                    ),
                "per_diem_days":
                    getattr(
                        row,
                        "per_diem_days",
                        0,
                    ),
                "per_diem_total":
                    getattr(
                        row,
                        "per_diem_total",
                        0,
                    ),
                "boxer_paid":
                    row.boxer_paid,
                "additional_terms":
                    contract_terms(row.additional_terms),
                "electronic_signature_available": row.id in signature_ids,
                "signed_document":
                    row.id in documents,
                "signed_file_name":
                    (
                        documents[row.id].file_name
                        if row.id in documents
                        else None
                    ),
                "signed_uploaded_at":
                    (
                        documents[row.id].uploaded_at
                        if row.id in documents
                        else None
                    ),
            }
            for row in contracts
        ],
    }



@router.get("/me/contracts/{contract_id}/docusign-signing-url")
def fighter_docusign_signing_url(
    contract_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user),
):
    import requests
    from datetime import datetime

    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    contract = (
        db.query(BoxingContract)
        .filter(
            BoxingContract.id == contract_id,
            BoxingContract.fighter_id == fighter.id,
        )
        .first()
    )

    if not contract:
        raise HTTPException(
            status_code=404,
            detail="Contract not found.",
        )

    envelope_id = str(
        getattr(
            contract,
            "docusign_envelope_id",
            "",
        )
        or ""
    ).strip()

    if not envelope_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "This contract has not been sent "
                "through DocuSign."
            ),
        )

    status = str(
        getattr(
            contract,
            "docusign_status",
            "",
        )
        or ""
    ).strip().lower()

    if status == "completed":
        raise HTTPException(
            status_code=409,
            detail=(
                "This DocuSign contract has already "
                "been signed."
            ),
        )

    if status in {
        "voided",
        "declined",
        "deleted",
    }:
        raise HTTPException(
            status_code=409,
            detail=(
                "This DocuSign envelope is no longer "
                "available for signing."
            ),
        )

    fighter_email = str(
        getattr(fighter, "email", "")
        or ""
    ).strip()

    fighter_name = str(
        getattr(fighter, "legal_name", "")
        or getattr(contract, "boxer_name", "")
        or "Fighter"
    ).strip()

    if not fighter_email:
        raise HTTPException(
            status_code=400,
            detail=(
                "Fighter email address is missing."
            ),
        )

    # Import helpers from matchmaker route module.
    from ..matchmaker.routes import (
        _docusign_access_token,
        _docusign_api_base,
        _docusign_headers,
        _docusign_error,
    )

    token = _docusign_access_token()
    api_base = _docusign_api_base()

    return_url = str(
        os.getenv(
            "DOCUSIGN_RETURN_URL",
            "https://tngos.tngboxinggym.com/fighter",
        )
        or
        "https://tngos.tngboxinggym.com/fighter"
    ).strip()

    payload = {
        "returnUrl":
            return_url,
        "authenticationMethod":
            "none",
        "email":
            fighter_email,
        "userName":
            fighter_name,
        "clientUserId":
            f"tng-fighter-{fighter.id}",
    }

    response = requests.post(
        (
            f"{api_base}/envelopes/"
            f"{envelope_id}/views/recipient"
        ),
        headers=_docusign_headers(token),
        json=payload,
        timeout=30,
    )

    if not response.ok:
        raise HTTPException(
            status_code=502,
            detail=(
                "Could not create DocuSign signing session: "
                + _docusign_error(
                    response,
                    "DocuSign recipient view failed.",
                )
            ),
        )

    body = response.json()

    signing_url = str(
        body.get("url") or ""
    ).strip()

    if not signing_url:
        raise HTTPException(
            status_code=502,
            detail=(
                "DocuSign did not return "
                "a signing URL."
            ),
        )

    contract.docusign_signing_url = signing_url
    contract.docusign_last_synced_at = (
        datetime.utcnow()
    )

    db.commit()

    return {
        "contract_id":
            contract.id,
        "envelope_id":
            envelope_id,
        "signing_url":
            signing_url,
    }


@router.get("/me/contracts/{contract_id}/adobe-signing-url")
def fighter_adobe_signing_url(
    contract_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user),
):
    """
    Return an Acrobat Sign signing URL only when
    this contract belongs to the logged-in fighter.
    """

    import requests

    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    # SECURITY:
    # Contract ID alone is never enough.
    # It must belong to the authenticated fighter.
    contract = (
        db.query(BoxingContract)
        .filter(
            BoxingContract.id == contract_id,
            BoxingContract.fighter_id
            == fighter.id,
        )
        .first()
    )

    if not contract:
        raise HTTPException(
            status_code=404,
            detail="Contract not found.",
        )

    agreement_id = str(
        contract.adobe_agreement_id or ""
    ).strip()

    if not agreement_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "This contract has not been sent "
                "through Adobe Acrobat Sign."
            ),
        )

    adobe_status = str(
        contract.adobe_status or ""
    ).strip().upper()

    if adobe_status == "SIGNED":
        raise HTTPException(
            status_code=409,
            detail=(
                "This Adobe contract has already "
                "been signed."
            ),
        )

    if adobe_status in {
        "CANCELLED",
        "ABORTED",
        "EXPIRED",
    }:
        raise HTTPException(
            status_code=409,
            detail=(
                "This Adobe agreement is no longer "
                "available for signing."
            ),
        )

    token = str(
        os.getenv(
            "ADOBE_SIGN_ACCESS_TOKEN",
            "",
        )
        or ""
    ).strip()

    if not token:
        raise HTTPException(
            status_code=503,
            detail=(
                "Adobe Acrobat Sign is not "
                "configured."
            ),
        )

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    api_base = str(
        os.getenv(
            "ADOBE_SIGN_API_BASE_URL",
            "",
        )
        or ""
    ).strip().rstrip("/")

    if not api_base:
        base_response = requests.get(
            (
                "https://api.adobesign.com"
                "/api/rest/v6/baseUris"
            ),
            headers=headers,
            timeout=30,
        )

        if not base_response.ok:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Could not connect to "
                    "Adobe Acrobat Sign."
                ),
            )

        base_body = base_response.json()

        api_base = str(
            base_body.get("apiAccessPoint")
            or ""
        ).strip().rstrip("/")

        if not api_base:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Adobe did not return an "
                    "API access point."
                ),
            )

    response = requests.get(
        (
            f"{api_base}/api/rest/v6/"
            f"agreements/{agreement_id}/"
            "signingUrls"
        ),
        headers=headers,
        timeout=30,
    )

    if response.status_code == 404:
        raise HTTPException(
            status_code=409,
            detail=(
                "Adobe is still preparing the "
                "agreement. Try again shortly."
            ),
        )

    if not response.ok:
        raise HTTPException(
            status_code=502,
            detail=(
                "Could not retrieve the Adobe "
                "signing link."
            ),
        )

    body = response.json()

    fighter_email = str(
        fighter.email or ""
    ).strip().lower()

    signing_url = ""

    for url_set in (
        body.get("signingUrlSetInfos")
        or []
    ):
        for signer in (
            url_set.get("signingUrls")
            or []
        ):
            candidate = str(
                signer.get("esignUrl")
                or ""
            ).strip()

            signer_email = str(
                signer.get("email")
                or ""
            ).strip().lower()

            if not candidate:
                continue

            if (
                fighter_email
                and signer_email
                == fighter_email
            ):
                signing_url = candidate
                break

            if not signing_url:
                signing_url = candidate

        if signing_url:
            break

    if not signing_url:
        raise HTTPException(
            status_code=409,
            detail=(
                "Adobe has not made the "
                "signing link available yet."
            ),
        )

    contract.adobe_signing_url = signing_url
    contract.adobe_last_synced_at = (
        datetime.utcnow()
    )

    db.commit()

    return {
        "ok": True,
        "contract_id": contract.id,
        "adobe_status":
            contract.adobe_status or "",
        "signing_url": signing_url,
    }


@router.post(
    "/me/contracts/{contract_id}/esign"
)
def fighter_esign_contract(
    contract_id: int,
    data: dict,
    request: Request,
    db: Session = Depends(get_db),
    user=Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    contract = (
        db.query(BoxingContract)
        .filter(
            BoxingContract.id == contract_id,
            BoxingContract.fighter_id
            == fighter.id,
        )
        .first()
    )

    if not contract:
        raise HTTPException(
            status_code=404,
            detail="Contract not found.",
        )

    current_status = str(
        contract.status or ""
    ).strip().lower()

    if current_status not in (
        "accepted",
        "generated",
        "sent",
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "This contract is not currently "
                "eligible for electronic signature."
            ),
        )

    typed_name = str(
        data.get("typed_legal_name") or ""
    ).strip()

    agreed = bool(
        data.get("agreed")
    )

    if not typed_name:
        raise HTTPException(
            status_code=400,
            detail=(
                "Type your legal name to sign "
                "the contract."
            ),
        )

    fighter_name = str(
        fighter.legal_name or ""
    ).strip()

    if fighter_name:
        normalize = lambda value: " ".join(
            str(value)
            .lower()
            .replace(".", "")
            .replace(",", "")
            .split()
        )

        if normalize(typed_name) != normalize(
            fighter_name
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Typed legal name must match "
                    "your fighter profile."
                ),
            )

    if not agreed:
        raise HTTPException(
            status_code=400,
            detail=(
                "You must agree to the contract "
                "before signing."
            ),
        )

    existing = (
        db.query(BoxingContractSignature)
        .filter(
            BoxingContractSignature.contract_id
            == contract.id
        )
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail=(
                "This contract has already been "
                "electronically signed."
            ),
        )

    snapshot_json, snapshot_hash = (
        _contract_signature_snapshot(
            contract
        )
    )

    forwarded_for = (
        request.headers.get(
            "x-forwarded-for",
            "",
        )
        or ""
    )

    signer_ip = (
        forwarded_for.split(",")[0].strip()
        if forwarded_for
        else (
            request.client.host
            if request.client
            else ""
        )
    )

    signature = BoxingContractSignature(
        contract_id=contract.id,
        fighter_id=fighter.id,
        signer_user_id=user.id,
        typed_legal_name=typed_name,
        agreed=True,
        template_version=(
            "oklahoma-boxing-contract-v1"
        ),
        contract_snapshot=snapshot_json,
        snapshot_sha256=snapshot_hash,
        signer_ip=signer_ip,
        signer_user_agent=(
            request.headers.get(
                "user-agent",
                "",
            )
            or ""
        )[:2000],
    )

    db.add(signature)

    contract.status = "signed"

    db.commit()
    db.refresh(signature)

    return {
        "ok": True,
        "contract_id": contract.id,
        "status": contract.status,
        "signed_at": signature.signed_at,
        "typed_legal_name":
            signature.typed_legal_name,
        "snapshot_sha256":
            signature.snapshot_sha256,
        "template_version":
            signature.template_version,
        "message": (
            "Contract electronically signed."
        ),
    }


@router.post(
    "/me/contracts/{contract_id}/signed-upload"
)
async def fighter_upload_signed_contract(
    contract_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    # SECURITY:
    # Contract must belong to the fighter linked
    # to the current logged-in user.
    contract = (
        db.query(BoxingContract)
        .filter(
            BoxingContract.id == contract_id,
            BoxingContract.fighter_id
            == fighter.id,
        )
        .first()
    )

    if not contract:
        raise HTTPException(
            status_code=404,
            detail="Contract not found.",
        )

    file_name = str(
        file.filename
        or "signed-contract.pdf"
    ).strip()

    if not file_name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail=(
                "Signed contract must be a PDF."
            ),
        )

    contents = await file.read()

    if not contents:
        raise HTTPException(
            status_code=400,
            detail="Uploaded PDF is empty.",
        )

    max_size = 10 * 1024 * 1024

    if len(contents) > max_size:
        raise HTTPException(
            status_code=400,
            detail=(
                "Signed contract PDF must be "
                "10 MB or smaller."
            ),
        )

    if not contents.startswith(b"%PDF"):
        raise HTTPException(
            status_code=400,
            detail=(
                "The uploaded file is not "
                "a valid PDF."
            ),
        )

    document = (
        db.query(
            BoxingSignedContractDocument
        )
        .filter(
            BoxingSignedContractDocument.contract_id
            == contract.id
        )
        .first()
    )

    if not document:
        document = (
            BoxingSignedContractDocument(
                contract_id=contract.id,
            )
        )
        db.add(document)

    document.file_name = file_name
    document.content_type = (
        "application/pdf"
    )
    document.file_size = len(contents)
    document.file_data = contents
    document.source = "fighter_upload"

    document.uploaded_by_user_id = user.id
    document.uploaded_by_name = (
        fighter.legal_name
        or getattr(user, "name", "")
        or getattr(user, "email", "")
        or ""
    )

    document.uploaded_at = datetime.utcnow()
    document.updated_at = datetime.utcnow()

    # Uploading the signed agreement advances
    # the contract lifecycle to signed.
    contract.status = "signed"
    contract.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(document)
    db.refresh(contract)

    return {
        "ok": True,
        "contract_id": contract.id,
        "status": contract.status,
        "signed_document": True,
        "file_name": document.file_name,
        "uploaded_at":
            document.uploaded_at,
        "message": (
            "Signed contract uploaded "
            "successfully."
        ),
    }


@router.get(
    "/me/contracts/{contract_id}/signed-file"
)
def fighter_download_signed_contract(
    contract_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    # SECURITY:
    # No fighter_id comes from the browser.
    # Ownership is derived from the login.
    contract = (
        db.query(BoxingContract)
        .filter(
            BoxingContract.id == contract_id,
            BoxingContract.fighter_id
            == fighter.id,
        )
        .first()
    )

    if not contract:
        raise HTTPException(
            status_code=404,
            detail="Contract not found.",
        )

    from app.matchmaker.signed_download import signed_contract_response
    return signed_contract_response(db, contract)


@router.get("/me/fight-offers")
def fighter_fight_offers(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = fighter_account_for_user(
        db,
        user,
    )

    contracts = (
        db.query(BoxingContract)
        .filter(
            BoxingContract.fighter_id
            == account.fighter_id
        )
        .order_by(
            BoxingContract.created_at.desc()
        )
        .all()
    )

    results = []

    for contract in contracts:
        contract_status = str(contract.status or "draft").strip().lower()
        if contract_status in {"declined", "cancelled", "completed"}:
            continue

        opponent = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id
                == contract.opponent_id
            )
            .first()
        )

        event = (
            db.query(BoxingEvent)
            .filter(
                BoxingEvent.id
                == contract.event_id
            )
            .first()
        )

        bout = (
            db.query(BoxingBout)
            .filter(
                BoxingBout.id
                == contract.bout_id
            )
            .first()
        )

        if not bout:
            continue

        bout_status = str(bout.status or "draft").strip().lower()
        if bout_status in {"cancelled", "void"}:
            continue

        results.append({
            "contract_id": contract.id,
            "bout_id": contract.bout_id,
            "status": (
                contract.status or "draft"
            ),
            "opponent": {
                "id": (
                    opponent.id
                    if opponent
                    else contract.opponent_id
                ),
                "name": (
                    opponent.legal_name
                    if opponent
                    else contract.opponent_name
                ),
                "record": (
                    opponent.pro_record
                    if opponent
                    else ""
                ),
                "boxrec_id": (
                    opponent.boxrec_id
                    if opponent
                    else ""
                ),
                "boxrec_url": (
                    opponent.boxrec_url
                    if opponent
                    else ""
                ),
                "gym": (
                    opponent.gym
                    if opponent
                    else ""
                ),
            },
            "event": {
                "id": contract.event_id,
                "name": (
                    contract.event_name
                    or (
                        event.name
                        if event
                        else ""
                    )
                ),
                "date": (
                    contract.event_date
                    or (
                        event.event_date
                        if event
                        else ""
                    )
                ),
                "venue": (
                    contract.venue
                    or (
                        event.venue
                        if event
                        else ""
                    )
                ),
                "venue_address": (
                    contract.venue_address
                    or (
                        event.venue_address
                        if event
                        else ""
                    )
                ),
            },
            "rounds": (
                contract.rounds
                or (
                    bout.rounds
                    if bout
                    else 4
                )
            ),
            "weight": (
                contract.maximum_weight
                if contract.maximum_weight is not None
                else (
                    bout.weight_agreed
                    if bout
                    else None
                )
            ),
            "purse": (
                contract.gross_purse or 0
            ),
            "ticket_commission_percent": (
                getattr(
                    contract,
                    "ticket_commission_percent",
                    0,
                )
                or 0
            ),
            "travel_type": (
                getattr(
                    contract,
                    "travel_type",
                    "",
                )
                or ""
            ),
            "travel_paid_by": (
                getattr(
                    contract,
                    "travel_paid_by",
                    "",
                )
                or ""
            ),
            "travel_expense": (
                contract.travel_expense or 0
            ),
            "hotel_provided": (
                getattr(
                    contract,
                    "hotel_provided",
                    "",
                )
                or ""
            ),
            "hotel_name": (
                getattr(
                    contract,
                    "hotel_name",
                    "",
                )
                or ""
            ),
            "hotel_nights": (
                getattr(
                    contract,
                    "hotel_nights",
                    0,
                )
                or 0
            ),
            "per_diem_daily": (
                getattr(
                    contract,
                    "per_diem_daily",
                    0,
                )
                or 0
            ),
            "per_diem_days": (
                getattr(
                    contract,
                    "per_diem_days",
                    0,
                )
                or 0
            ),
            "per_diem_total": (
                getattr(
                    contract,
                    "per_diem_total",
                    0,
                )
                or 0
            ),
            "cancellation_pay": (
                contract.cancellation_pay or 0
            ),
            "additional_terms": (
                contract_terms(contract.additional_terms) or ""
            ),
            "created_at": contract.created_at,
        })

    return {
        "fighter_id": account.fighter_id,
        "offers": results,
    }


@router.post("/me/fight-offers/{contract_id}/respond")
def fighter_respond_to_offer(
    contract_id: int,
    data: dict,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = fighter_account_for_user(
        db,
        user,
    )

    action = str(
        data.get("action") or ""
    ).strip().lower()

    if action not in (
        "accept",
        "decline",
        "request_change",
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Action must be accept, decline, "
                "or request_change"
            ),
        )

    contract = (
        db.query(BoxingContract)
        .filter(
            BoxingContract.id == contract_id,
            BoxingContract.fighter_id
            == account.fighter_id,
        )
        .first()
    )

    if not contract:
        raise HTTPException(
            status_code=404,
            detail="Fight offer not found",
        )

    current_status = (
        contract.status or "draft"
    ).lower()

    if current_status in (
        "accepted",
        "declined",
        "signed",
        "completed",
        "cancelled",
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                f"This offer is already "
                f"{current_status}."
            ),
        )

    if action == "accept":
        contract.status = "accepted"
        response_message = "Fight offer accepted."

    elif action == "decline":
        contract.status = "declined"
        response_message = "Fight offer declined."

    else:
        request_note = str(
            data.get("message") or ""
        ).strip()

        if not request_note:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Please enter what you want "
                    "changed in the fight offer."
                ),
            )

        existing_terms = str(
            contract_terms(contract.additional_terms) or ""
        ).strip()

        request_block = (
            "[FIGHTER CHANGE REQUEST]\n"
            + request_note
        )

        if existing_terms:
            contract.additional_terms = (
                existing_terms
                + "\n\n"
                + request_block
            )
        else:
            contract.additional_terms = (
                request_block
            )

        contract.status = "change_requested"
        response_message = (
            "Change request sent to TNG."
        )

    db.commit()
    db.refresh(contract)

    return {
        "ok": True,
        "contract_id": contract.id,
        "status": contract.status,
        "additional_terms":
            contract_terms(contract.additional_terms),
        "message": response_message,
    }


@router.get("/me/ticket-sales")
def fighter_ticket_sales(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = fighter_account_for_user(
        db,
        user,
    )

    fighter_id = account.fighter_id

    sellers = (
        db.query(EventSeller)
        .filter(
            EventSeller.seller_type == "fighter",
            EventSeller.seller_ref_id == fighter_id,
        )
        .order_by(EventSeller.created_at.desc())
        .all()
    )

    events = []
    total_tickets = 0
    total_gross_cents = 0
    total_commission_cents = 0
    total_paid_cents = 0

    for seller in sellers:
        event = (
            db.query(BoxingEvent)
            .filter(
                BoxingEvent.id == seller.event_id
            )
            .first()
        )

        tickets = (
            db.query(IssuedTicket)
            .filter(
                IssuedTicket.seller_id == seller.id,
                IssuedTicket.status.in_(["valid", "used"]),
            )
            .all()
        )

        tickets_sold = len(tickets)

        gross_sales_cents = sum(
            int(ticket.price_cents or 0)
            for ticket in tickets
        )

        commission_cents = sum(
            int(ticket.commission_cents or 0)
            for ticket in tickets
        )

        payout = (
            db.query(SellerPayout)
            .filter(
                SellerPayout.event_id == seller.event_id,
                SellerPayout.seller_id == seller.id,
            )
            .order_by(
                SellerPayout.created_at.desc(), SellerPayout.id.desc()
            )
            .first()
        )

        amount_paid_cents = (
            int(payout.amount_paid_cents or 0)
            if payout
            else 0
        )

        payout_status = (
            payout.status
            if payout
            else (
                "unpaid"
                if commission_cents > 0
                else "none"
            )
        )

        balance_due_cents = max(
            commission_cents
            - amount_paid_cents,
            0,
        )

        ticket_url = public_sales_url(seller.event_id, seller.public_code)

        qr_image = qrcode.make(ticket_url)
        qr_buffer = io.BytesIO()
        qr_image.save(qr_buffer, format="PNG")
        qr_png_base64 = base64.b64encode(
            qr_buffer.getvalue()
        ).decode()

        events.append({
            "event_id": seller.event_id,
            "event_name": (
                event.name
                if event
                else f"Event {seller.event_id}"
            ),
            "event_date": (
                event.event_date
                if event
                else None
            ),
            "venue": (
                event.venue
                if event
                else None
            ),
            "seller_id": seller.id,
            "seller_code": seller.public_code,
            "ticket_url": ticket_url,
            "qr_png_base64": qr_png_base64,
            "active": seller.active,
            "tickets_sold": tickets_sold,
            "gross_sales_cents": gross_sales_cents,
            "commission_cents": commission_cents,
            "amount_paid_cents": amount_paid_cents,
            "balance_due_cents": balance_due_cents,
            "payout_status": payout_status,
            "paid_at": (
                payout.paid_at
                if payout
                else None
            ),
        })

        total_tickets += tickets_sold
        total_gross_cents += gross_sales_cents
        total_commission_cents += commission_cents
        total_paid_cents += amount_paid_cents

    return {
        "fighter_id": fighter_id,
        "summary": {
            "tickets_sold": total_tickets,
            "gross_sales_cents": total_gross_cents,
            "commission_cents": total_commission_cents,
            "amount_paid_cents": total_paid_cents,
            "balance_due_cents": max(
                total_commission_cents
                - total_paid_cents,
                0,
            ),
        },
        "events": events,
    }



def _serialize_fighter_photo(photo):
    return {
        "id": photo.id,
        "fighter_id": photo.fighter_id,
        "file_name": photo.file_name,
        "content_type": photo.content_type,
        "file_size": photo.file_size,
        "photo_type": photo.photo_type,
        "is_primary": bool(photo.is_primary),
        "created_at": (
            photo.created_at.isoformat()
            if photo.created_at
            else None
        ),
        "image_url": (
            f"/api/fighter/me/photos/"
            f"{photo.id}/content"
        ),
    }


@router.get("/me/photos")
def fighter_list_photos(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    photos = (
        db.query(FighterPhoto)
        .filter(
            FighterPhoto.fighter_id
            == fighter.id
        )
        .order_by(
            FighterPhoto.is_primary.desc(),
            FighterPhoto.created_at.desc(),
        )
        .all()
    )

    return {
        "photos": [
            _serialize_fighter_photo(photo)
            for photo in photos
        ]
    }


@router.get("/me/photos/{photo_id}/content")
def fighter_photo_content(
    photo_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    photo = (
        db.query(FighterPhoto)
        .filter(
            FighterPhoto.id == photo_id,
            FighterPhoto.fighter_id
            == fighter.id,
        )
        .first()
    )

    if not photo:
        raise HTTPException(
            status_code=404,
            detail="Photo not found.",
        )

    return Response(
        content=photo.file_data,
        media_type=photo.content_type,
        headers={
            "Cache-Control": "private, max-age=300"
        },
    )


@router.post("/me/photos")
async def fighter_upload_photo(
    file: UploadFile = File(...),
    photo_type: str = "headshot",
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    photo_type = str(
        photo_type or "headshot"
    ).strip().lower()

    allowed_types = {
        "profile",
        "marketing",
        "headshot",
        "fight_pose",
        "action_shot",
    }

    if photo_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=(
                "Photo type must be headshot, "
                "fight_pose, or action_shot."
            ),
        )

    file_name = str(
        file.filename or "fighter-photo"
    ).strip()

    contents = await file.read()

    if not contents:
        raise HTTPException(
            status_code=400,
            detail="Uploaded photo is empty.",
        )

    max_size = 5 * 1024 * 1024

    if len(contents) > max_size:
        raise HTTPException(
            status_code=400,
            detail=(
                "Fighter photo must be "
                "5 MB or smaller."
            ),
        )

    detected_type = None

    if contents.startswith(
        (b"\xff\xd8\xff",)
    ):
        detected_type = "image/jpeg"

    elif contents.startswith(b"\x89PNG\r\n\x1a\n"):
        detected_type = "image/png"

    elif (
        len(contents) >= 12
        and contents[0:4] == b"RIFF"
        and contents[8:12] == b"WEBP"
    ):
        detected_type = "image/webp"

    if not detected_type:
        raise HTTPException(
            status_code=400,
            detail=(
                "Photo must be a valid "
                "JPG, PNG, or WEBP image."
            ),
        )

    existing_count = (
        db.query(FighterPhoto)
        .filter(
            FighterPhoto.fighter_id
            == fighter.id
        )
        .count()
    )

    if existing_count >= 5:
        raise HTTPException(
            status_code=400,
            detail=(
                "Maximum of 5 fighter photos."
            ),
        )

    # First uploaded photo becomes primary automatically.
    is_primary = existing_count == 0

    photo = FighterPhoto(
        fighter_id=fighter.id,
        file_name=file_name,
        content_type=detected_type,
        file_size=len(contents),
        file_data=contents,
        photo_type=photo_type,
        is_primary=is_primary,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db.add(photo)
    db.commit()
    db.refresh(photo)

    return {
        "ok": True,
        "message": (
            "Fighter photo uploaded successfully."
        ),
        "photo": _serialize_fighter_photo(photo),
    }


@router.post("/me/photos/{photo_id}/primary")
def fighter_set_primary_photo(
    photo_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    photo = (
        db.query(FighterPhoto)
        .filter(
            FighterPhoto.id == photo_id,
            FighterPhoto.fighter_id
            == fighter.id,
        )
        .first()
    )

    if not photo:
        raise HTTPException(
            status_code=404,
            detail="Photo not found.",
        )

    (
        db.query(FighterPhoto)
        .filter(
            FighterPhoto.fighter_id
            == fighter.id
        )
        .update(
            {
                FighterPhoto.is_primary:
                    False
            },
            synchronize_session=False,
        )
    )

    photo.is_primary = True
    photo.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(photo)

    return {
        "ok": True,
        "message": "Primary flyer photo updated.",
        "photo": _serialize_fighter_photo(photo),
    }


@router.delete("/me/photos/{photo_id}")
def fighter_delete_photo(
    photo_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account, fighter = _linked_fighter_account(
        user,
        db,
    )

    photo = (
        db.query(FighterPhoto)
        .filter(
            FighterPhoto.id == photo_id,
            FighterPhoto.fighter_id
            == fighter.id,
        )
        .first()
    )

    if not photo:
        raise HTTPException(
            status_code=404,
            detail="Photo not found.",
        )

    was_primary = bool(photo.is_primary)

    db.delete(photo)
    db.commit()

    if was_primary:
        replacement = (
            db.query(FighterPhoto)
            .filter(
                FighterPhoto.fighter_id
                == fighter.id
            )
            .order_by(
                FighterPhoto.created_at.desc()
            )
            .first()
        )

        if replacement:
            replacement.is_primary = True
            replacement.updated_at = (
                datetime.utcnow()
            )
            db.commit()

    return {
        "ok": True,
        "message": "Fighter photo deleted.",
    }


@router.get("/me")
def fighter_me(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = fighter_account_for_user(
        db,
        user,
    )

    fighter = (
        db.query(BoxingFighter)
        .filter(
            BoxingFighter.id
            == account.fighter_id
        )
        .first()
    )

    if not fighter:
        raise HTTPException(
            status_code=404,
            detail=(
                "Fighter profile not found"
            ),
        )

    return {
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
        },
        "fighter": {
            "id": fighter.id,
            "legal_name": (
                fighter.legal_name
            ),
            "email": fighter.email,
            "phone": fighter.phone,
            "dob": fighter.dob,
            "city": fighter.city,
            "state": fighter.state,
            "country": fighter.country,
            "gym": fighter.gym,
            "coach": fighter.coach,
            "manager_name": (
                fighter.manager_name
            ),
            "manager_phone": (
                fighter.manager_phone
            ),
            "manager_email": (
                fighter.manager_email
            ),
            "pro_record": (
                fighter.pro_record
            ),
            "amateur_record": (
                fighter.amateur_record
            ),
            "boxrec_id": fighter.boxrec_id,
            "boxrec_url": (
                fighter.boxrec_url
            ),
            "fight_weight": (
                fighter.fight_weight
            ),
            "available_weight_min": (
                fighter.available_weight_min
            ),
            "available_weight_max": (
                fighter.available_weight_max
            ),
            "ok_license_status": (
                fighter.ok_license_status
            ),
            "federal_id_status": (
                fighter.federal_id_status
            ),
            "bloodwork_status": (
                fighter.bloodwork_status
            ),
            "bloodwork_expires": (
                fighter.bloodwork_expires
            ),
        },
    }



@router.get("/admin/videos")
def admin_list_fighter_portal_videos(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    _require_fighter_portal_admin(user)

    rows = (
        db.query(FighterPortalVideo)
        .order_by(
            FighterPortalVideo.sort_order.asc(),
            FighterPortalVideo.id.desc(),
        )
        .all()
    )

    return {
        "videos": [
            {
                "id": row.id,
                "youtube_video_id": row.youtube_video_id,
                "youtube_url": row.youtube_url,
                "title": row.title,
                "thumbnail_url": row.thumbnail_url,
                "category": row.category,
                "event_name": row.event_name,
                "fighter_names": row.fighter_names,
                "approved": bool(row.approved),
                "sort_order": row.sort_order or 0,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
            }
            for row in rows
        ]
    }


@router.post("/admin/videos")
def admin_add_fighter_portal_video(
    data: dict,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    _require_fighter_portal_admin(user)

    youtube_url = str(
        data.get("youtube_url") or ""
    ).strip()

    video_id = _youtube_video_id(
        data.get("youtube_video_id")
        or youtube_url
    )

    if not video_id:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid YouTube video URL or video ID.",
        )

    title = str(
        data.get("title") or ""
    ).strip()

    if not title:
        title = "TNG Boxing Video"

    existing = (
        db.query(FighterPortalVideo)
        .filter(
            FighterPortalVideo.youtube_video_id
            == video_id
        )
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="That YouTube video is already in the library.",
        )

    canonical_url = (
        youtube_url
        or f"https://www.youtube.com/watch?v={video_id}"
    )

    row = FighterPortalVideo(
        youtube_video_id=video_id,
        youtube_url=canonical_url,
        title=title,
        thumbnail_url=(
            data.get("thumbnail_url")
            or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        ),
        category=str(
            data.get("category") or "fight"
        ).strip(),
        event_name=str(
            data.get("event_name") or ""
        ).strip(),
        fighter_names=str(
            data.get("fighter_names") or ""
        ).strip(),
        approved=bool(
            data.get("approved", False)
        ),
        sort_order=int(
            data.get("sort_order") or 0
        ),
    )

    db.add(row)
    db.commit()
    db.refresh(row)

    return {
        "ok": True,
        "id": row.id,
        "youtube_video_id": row.youtube_video_id,
    }


@router.patch("/admin/videos/{video_id}")
def admin_update_fighter_portal_video(
    video_id: int,
    data: dict,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    _require_fighter_portal_admin(user)

    row = (
        db.query(FighterPortalVideo)
        .filter(
            FighterPortalVideo.id == video_id
        )
        .first()
    )

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Video not found.",
        )

    if "title" in data:
        row.title = str(
            data.get("title") or ""
        ).strip() or row.title

    if "category" in data:
        row.category = str(
            data.get("category") or "fight"
        ).strip()

    if "event_name" in data:
        row.event_name = str(
            data.get("event_name") or ""
        ).strip()

    if "fighter_names" in data:
        row.fighter_names = str(
            data.get("fighter_names") or ""
        ).strip()

    if "approved" in data:
        row.approved = bool(
            data.get("approved")
        )

    if "sort_order" in data:
        row.sort_order = int(
            data.get("sort_order") or 0
        )

    row.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(row)

    return {
        "ok": True,
        "id": row.id,
        "approved": bool(row.approved),
    }


@router.delete("/admin/videos/{video_id}")
def admin_delete_fighter_portal_video(
    video_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    _require_fighter_portal_admin(user)

    row = (
        db.query(FighterPortalVideo)
        .filter(
            FighterPortalVideo.id == video_id
        )
        .first()
    )

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Video not found.",
        )

    db.delete(row)
    db.commit()

    return {
        "ok": True,
        "deleted_id": video_id,
    }


@router.get("/me/videos")
def fighter_portal_videos(
    db: Session = Depends(get_db),
    user=Depends(current_user),
):
    _linked_fighter_account(
        user,
        db,
    )

    rows = (
        db.query(FighterPortalVideo)
        .filter(
            FighterPortalVideo.approved
            == True
        )
        .order_by(
            FighterPortalVideo.sort_order.asc(),
            FighterPortalVideo.id.desc(),
        )
        .all()
    )

    return {
        "videos": [
            {
                "id": row.id,
                "youtube_video_id": row.youtube_video_id,
                "youtube_url": row.youtube_url,
                "title": row.title,
                "thumbnail_url": row.thumbnail_url,
                "category": row.category,
                "event_name": row.event_name,
                "fighter_names": row.fighter_names,
            }
            for row in rows
        ]
    }
