import resend
import httpx
import os
import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Header, Request, UploadFile, File, Response
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..database import Base, engine, get_db
from ..models import User, Member, MembershipProduct, Sale, SecurityLog
from ..core.dependencies import current_user
from ..auth import hash_password, decode_token, create_token
from .models import MemberAccount, MemberInvite, InBodyScan, MemberProfilePhoto, MembershipRenewal
from ..fighter_portal.models import FighterPortalVideo
from ..services.portal_accounts import needs_password_setup
from ..services.memberships import effective_membership_status, membership_months
from .schemas import ActivateMemberIn, InviteMemberIn, LinkInBodyIn, ManualInBodyScanIn

# The main project currently creates tables before feature routers are loaded.
# This makes the new feature safe to install without an Alembic migration.
Base.metadata.create_all(bind=engine)

router = APIRouter(prefix="/api/member", tags=["Member Portal"])


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()



def require_admin(user: User):
    if user.role not in ("admin", "staff"):
        raise HTTPException(status_code=403, detail="Admin/staff only")


def member_account_for_user(db: Session, user: User) -> MemberAccount:
    account = db.query(MemberAccount).filter(MemberAccount.user_id == user.id).first()
    if not account:
        from app.services.contact_consolidation import MergedMemberLogin
        alias=db.query(MergedMemberLogin).filter_by(user_id=user.id).first()
        account=db.query(MemberAccount).filter_by(member_id=alias.member_id).first() if alias else None
        if account:
            owner=db.get(User,account.user_id)
            if not owner or not owner.active:raise HTTPException(403,'Member portal access is disabled')
    if not account:
        raise HTTPException(status_code=403, detail="Member account not linked")
    return account



@router.post("/admin/{member_id}/preview-token")
def admin_create_member_preview_token(
    member_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)

    member = (
        db.query(Member)
        .filter(Member.id == member_id)
        .first()
    )

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Member not found",
        )

    account = (
        db.query(MemberAccount)
        .filter(MemberAccount.member_id == member.id)
        .first()
    )

    if not account:
        raise HTTPException(
            status_code=404,
            detail="This member does not have an active portal account",
        )

    member_user = (
        db.query(User)
        .filter(User.id == account.user_id)
        .first()
    )

    if not member_user:
        raise HTTPException(
            status_code=404,
            detail="Member portal user not found",
        )

    if not member_user.active:
        raise HTTPException(
            status_code=409,
            detail="Member portal access is disabled",
        )

    token = create_token(
        {
            "sub": str(member_user.id),
            "role": "member",
            "preview": True,
            "admin_sub": str(user.id),
        },
        minutes=10,
    )

    return {
        "member_id": member.id,
        "member_name": (
            f"{member.first_name or ''} "
            f"{member.last_name or ''}"
        ).strip(),
        "token": token,
        "expires_in_minutes": 10,
    }


@router.get("/admin/{member_id}/invite-status")
def member_invite_status(
    member_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)

    member = db.query(Member).filter(Member.id == member_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    account = (
        db.query(MemberAccount)
        .filter(MemberAccount.member_id == member_id)
        .first()
    )

    if account:
        member_user = (
            db.query(User)
            .filter(User.id == account.user_id)
            .first()
        )

        portal_enabled = bool(
            member_user and member_user.active
        )

        return {
            "status": "active" if portal_enabled else "disabled",
            "activated": True,
            "portal_enabled": portal_enabled,
            "needs_password_setup":needs_password_setup(db,account,member_user) if member_user else False,
            "invite_pending": False,
            "message": (
                "Member login is active."
                if portal_enabled
                else "Member portal access is disabled."
            ),
        }

    active_invite = (
        db.query(MemberInvite)
        .filter(
            MemberInvite.member_id == member_id,
            MemberInvite.used_at == None,
            MemberInvite.expires_at > datetime.utcnow(),
        )
        .order_by(MemberInvite.created_at.desc())
        .first()
    )

    if active_invite:
        return {
            "status": "invite_sent",
            "activated": False,
            "invite_pending": True,
            "email": member.email,
            "sent_at": active_invite.created_at,
            "expires_at": active_invite.expires_at,
            "message": "Activation email already sent.",
        }

    return {
        "status": "not_invited",
        "activated": False,
        "invite_pending": False,
        "email": member.email,
        "message": "Member login has not been activated.",
    }

@router.post("/admin/{member_id}/portal-access")
def set_member_portal_access(
    member_id: int,
    data: dict,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)

    member = (
        db.query(Member)
        .filter(Member.id == member_id)
        .first()
    )
    if not member:
        raise HTTPException(
            status_code=404,
            detail="Member not found",
        )

    account = (
        db.query(MemberAccount)
        .filter(MemberAccount.member_id == member_id)
        .first()
    )
    if not account:
        raise HTTPException(
            status_code=404,
            detail=(
                "This member has not activated a portal account yet. "
                "Send an activation invitation first."
            ),
        )

    member_user = (
        db.query(User)
        .filter(User.id == account.user_id)
        .first()
    )
    if not member_user:
        raise HTTPException(
            status_code=404,
            detail="Member portal user not found",
        )

    enabled = data.get("enabled")
    if not isinstance(enabled, bool):
        raise HTTPException(
            status_code=400,
            detail="enabled must be true or false",
        )

    member_user.active = enabled
    db.commit()

    return {
        "ok": True,
        "member_id": member.id,
        "portal_enabled": enabled,
        "status": "active" if enabled else "disabled",
        "message": (
            "Member portal account activated."
            if enabled
            else "Member portal account deactivated."
        ),
    }


@router.post("/admin/invite")
def create_member_invite(
    data: InviteMemberIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)
    member = db.query(Member).filter(Member.id == data.member_id).with_for_update().first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    existing_account = db.query(MemberAccount).filter(MemberAccount.member_id == member.id).first()
    if existing_account:
        account_user=db.get(User,existing_account.user_id)
        if not account_user or not needs_password_setup(db,existing_account,account_user):
            raise HTTPException(status_code=409, detail="Member account already activated")

    if data.email is not None:
        corrected=str(data.email).strip().lower()
        if not data.replace_existing:raise HTTPException(400,'Use reset and resend to change an activation email.')
        if db.query(Member).filter(Member.id!=member.id,func.lower(func.trim(Member.email))==corrected).first():
            raise HTTPException(409,'This email belongs to another member profile.')
        conflicts=db.query(User).filter(func.lower(func.trim(User.email))==corrected)
        if existing_account:conflicts=conflicts.filter(User.id!=existing_account.user_id)
        if conflicts.first():
            raise HTTPException(409,'This email is already assigned to another TNGOS account.')
        member.email=corrected
        if existing_account:account_user.email=corrected
    if not (member.email or '').strip():raise HTTPException(400,'Member needs an email address')
    if data.replace_existing:
        db.query(MemberInvite).filter(MemberInvite.member_id==member.id,MemberInvite.used_at.is_(None)).update({'expires_at':datetime.utcnow()-timedelta(seconds=1)},synchronize_session=False)
        db.add(SecurityLog(user_id=user.id,action='MEMBER_ACTIVATION_RESET',description=f'Corrected/resubmitted activation for member #{member.id}',success=True))
        db.flush()

    email_user = db.query(User).filter(func.lower(User.email) == member.email.strip().lower()).first()
    if email_user and (email_user.role != "member" or (not existing_account and db.query(MemberAccount).filter_by(user_id=email_user.id).first())):
        raise HTTPException(409, "This email is already used by another TNGOS account. Review the profile's email before sending access.")

    active_invite = (
        db.query(MemberInvite)
        .filter(
            MemberInvite.member_id == member.id,
            MemberInvite.used_at == None,
            MemberInvite.expires_at > datetime.utcnow(),
        )
        .order_by(MemberInvite.created_at.desc())
        .first()
    )

    if active_invite:
        return {
            "member_id": member.id,
            "email": member.email,
            "already_sent": True,
            "email_sent": False,
            "message": "Activation email has already been sent. A new invitation cannot be sent until the current 7-day invitation expires.",
            "expires_at": active_invite.expires_at,
        }

    raw_token = secrets.token_urlsafe(32)
    invite = MemberInvite(
        member_id=member.id,
        token_hash=_token_hash(raw_token),
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db.add(invite)
    db.flush()

    activation_path = f"/member/activate?token={raw_token}"
    frontend_url = os.getenv(
        "FRONTEND_URL",
        "https://tngos.tngboxinggym.com",
    ).rstrip("/")
    activation_url = f"{frontend_url}{activation_path}"

    resend_api_key = os.getenv("RESEND_API_KEY")
    sender_email = os.getenv(
        "RESEND_FROM_EMAIL",
        "TNG Boxing <marketing@tngboxinggym.com>",
    )

    email_sent = False
    email_error = None

    if resend_api_key:
        try:
            email_response = httpx.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {resend_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": sender_email,
                    "to": [member.email],
                    "subject": "Activate Your TNG Boxing Member Account",
                    "html": f"""
                    <div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;">
                      <h2>Welcome to TNG Boxing</h2>

                      <p>Your TNG Boxing member account is ready.</p>

                      <p>
                        Use the button below to create your password and activate
                        access to your member portal.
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
                          Activate My Account
                        </a>
                      </p>

                      <p>This activation link expires in 7 days.</p>

                      <p>
                        After activation, sign in at
                        <strong>tngos.tngboxinggym.com</strong>
                        using your email and new password.
                      </p>

                      <p><strong>TNG Boxing ? Earned Not Given</strong></p>
                    </div>
                    """,
                },
                timeout=10.0,
            )

            if email_response.status_code >= 400:
                raise RuntimeError(
                    "Resend returned "
                    f"{email_response.status_code}: "
                    f"{email_response.text[:500]}"
                )

            email_sent = True

        except Exception as exc:
            email_error = str(exc)

    else:
        email_error = "RESEND_API_KEY is not configured"

    if not email_sent:
        print(
            f"MEMBER ACTIVATION EMAIL ERROR: {email_error}",
            flush=True,
        )
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail=f"Activation email could not be sent: {email_error}",
        )
    db.commit()

    return {
        "member_id": member.id,
        "email": member.email,
        "activation_token": raw_token,
        "activation_path": activation_path,
        "activation_url": activation_url,
        "expires_at": invite.expires_at,
        "email_sent": email_sent,
        "email_error": email_error,
    }



@router.post('/admin/reset-activation')
def reset_member_activation(data:InviteMemberIn,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_admin(user)
    if not data.replace_existing or data.email is None:raise HTTPException(400,'Provide the corrected email and request a fresh activation link.')
    return create_member_invite(data,db,user)


@router.post("/admin/invite-all")
def invite_all_members(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)

    members = (
        db.query(Member)
        .order_by(Member.id.asc())
        .all()
    )

    results = {
        "total_members": len(members),
        "sent": 0,
        "already_active": 0,
        "already_invited": 0,
        "missing_email": 0,
        "failed": 0,
    }

    failures = []

    for member in members:
        email = (member.email or "").strip()

        if not email:
            results["missing_email"] += 1
            continue

        existing_account = (
            db.query(MemberAccount)
            .filter(MemberAccount.member_id == member.id)
            .first()
        )

        if existing_account and not needs_password_setup(db,existing_account,db.get(User,existing_account.user_id)):
            results["already_active"] += 1
            continue

        active_invite = (
            db.query(MemberInvite)
            .filter(
                MemberInvite.member_id == member.id,
                MemberInvite.used_at == None,
                MemberInvite.expires_at > datetime.utcnow(),
            )
            .order_by(MemberInvite.created_at.desc())
            .first()
        )

        if active_invite:
            results["already_invited"] += 1
            continue

        try:
            response = create_member_invite(
                InviteMemberIn(member_id=member.id),
                db=db,
                user=user,
            )

            if response.get("email_sent"):
                results["sent"] += 1
            elif response.get("already_sent"):
                results["already_invited"] += 1
            else:
                results["failed"] += 1

        except HTTPException as exc:
            results["failed"] += 1
            failures.append({
                "member_id": member.id,
                "email": email,
                "error": str(exc.detail),
            })

        except Exception as exc:
            results["failed"] += 1
            failures.append({
                "member_id": member.id,
                "email": email,
                "error": str(exc),
            })

    results["message"] = (
        f'Portal access sent to {results["sent"]} members. '
        f'{results["already_active"]} already active, '
        f'{results["already_invited"]} already invited, '
        f'{results["missing_email"]} missing email, '
        f'{results["failed"]} failed.'
    )

    results["failures"] = failures[:50]

    return results


@router.post("/activate")
def activate_member(data: ActivateMemberIn, db: Session = Depends(get_db)):
    hint=db.query(MemberInvite.member_id).filter(MemberInvite.token_hash==_token_hash(data.token)).first()
    if not hint:raise HTTPException(400,'Activation link is invalid or expired')
    member=db.query(Member).filter(Member.id==hint[0]).with_for_update().first()
    if not member:raise HTTPException(404,'Member not found')
    invite=db.query(MemberInvite).filter(MemberInvite.token_hash==_token_hash(data.token)).with_for_update().populate_existing().first()
    if not invite or invite.used_at is not None or invite.expires_at<datetime.utcnow():
        raise HTTPException(400,'Activation link is invalid or expired')

    email = (member.email or "").strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="Member does not have an email address")

    user = db.query(User).filter(func.lower(User.email) == email).with_for_update().first()
    if user and user.role != "member":
        raise HTTPException(
            status_code=409,
            detail="That email is already used by a non-member TNGOS account",
        )

    linked=db.query(MemberAccount).filter_by(user_id=user.id).first() if user else None
    from app.services.contact_consolidation import MergedMemberLogin
    if user and db.query(MergedMemberLogin).filter_by(user_id=user.id).first():
        raise HTTPException(409,'That email already has member access. Use password reset to sign in.')
    prepared=bool(linked and linked.member_id==member.id and needs_password_setup(db,linked,user))
    if linked and not prepared:
        raise HTTPException(status_code=409, detail="That email is already linked to a member account")

    if not user:
        user = User(
            name=f"{member.first_name} {member.last_name}".strip(),
            email=email,
            password_hash=hash_password(data.password),
            role="member",
        )
        db.add(user)
        db.flush()
    else:
        user.password_hash = hash_password(data.password)
        user.role = "member"

    existing = db.query(MemberAccount).filter(MemberAccount.member_id == member.id).first()
    if existing and not prepared:
        raise HTTPException(status_code=409, detail="Member account already activated")

    if not existing: db.add(MemberAccount(member_id=member.id, user_id=user.id))
    else:
        from .models import PortalAccountSetup
        setup=db.query(PortalAccountSetup).filter_by(member_id=member.id).one()
        setup.claimed_at=datetime.utcnow()
    invite.used_at = datetime.utcnow()
    db.commit()

    return {
        "ok": True,
        "message": "Member account activated. You can now sign in with your email and password.",
    }



@router.get("/me/photo")
def member_profile_photo(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = member_account_for_user(db, user)

    photo = (
        db.query(MemberProfilePhoto)
        .filter(
            MemberProfilePhoto.member_id
            == account.member_id
        )
        .first()
    )

    if not photo:
        raise HTTPException(
            status_code=404,
            detail="Profile photo not found.",
        )

    return Response(
        content=photo.file_data,
        media_type=photo.content_type,
        headers={
            "Cache-Control": "private, max-age=300"
        },
    )


@router.post("/me/photo")
async def upload_member_profile_photo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = member_account_for_user(db, user)

    member = (
        db.query(Member)
        .filter(Member.id == account.member_id)
        .first()
    )

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Member profile not found.",
        )

    file_name = str(
        file.filename or "profile-photo"
    ).strip()

    contents = await file.read()

    if not contents:
        raise HTTPException(
            status_code=400,
            detail="Uploaded photo is empty.",
        )

    if len(contents) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="Profile photo must be 5 MB or smaller.",
        )

    detected_type = None

    if contents.startswith(b"\xff\xd8\xff"):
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
            detail="Photo must be JPG, PNG, or WEBP.",
        )

    photo = (
        db.query(MemberProfilePhoto)
        .filter(
            MemberProfilePhoto.member_id
            == member.id
        )
        .first()
    )

    if not photo:
        photo = MemberProfilePhoto(
            member_id=member.id,
        )
        db.add(photo)

    photo.file_name = file_name
    photo.content_type = detected_type
    photo.file_size = len(contents)
    photo.file_data = contents
    photo.updated_at = datetime.utcnow()

    db.commit()

    return {
        "ok": True,
        "message": "Profile photo updated.",
        "photo_url": "/api/member/me/photo",
    }


@router.delete("/me/photo")
def delete_member_profile_photo(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = member_account_for_user(db, user)

    photo = (
        db.query(MemberProfilePhoto)
        .filter(
            MemberProfilePhoto.member_id
            == account.member_id
        )
        .first()
    )

    if not photo:
        raise HTTPException(
            status_code=404,
            detail="Profile photo not found.",
        )

    db.delete(photo)
    db.commit()

    return {
        "ok": True,
        "message": "Profile photo removed.",
    }




@router.get("/me/renewal-options")
def member_renewal_options(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    member_account_for_user(db, user)

    from .models import AssignedMembership
    account=member_account_for_user(db,user)
    assigned=db.query(AssignedMembership).filter_by(member_id=account.member_id).first()
    if assigned:
        product=db.get(MembershipProduct,assigned.product_id)
        return {'options':[{'id':product.id,'name':product.name,'price':assigned.rate,'months':assigned.months}],'assigned':True}

    products = (
        db.query(MembershipProduct)
        .filter(
            MembershipProduct.active == True,
            MembershipProduct.is_membership == True,
            MembershipProduct.price.in_([150, 300, 999]),
        )
        .order_by(
            MembershipProduct.price.asc(),
            MembershipProduct.id.asc(),
        )
        .all()
    )

    # Production currently contains duplicate products at some prices.
    # Only expose one renewal option per standard TNG price.
    by_price = {}

    for product in products:
        price = round(float(product.price or 0), 2)

        if price not in by_price:
            by_price[price] = {
                "id": product.id,
                "name": product.name,
                "price": price,
                "months": membership_months(product),
            }

    return {
        "options": [
            by_price[price]
            for price in (150.0, 300.0, 999.0)
            if price in by_price
        ]
    }


@router.post("/me/renew-checkout")
def create_member_renewal_checkout(
    data: dict = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = member_account_for_user(db, user)

    member = (
        db.query(Member)
        .filter(Member.id == account.member_id)
        .first()
    )

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Member profile not found.",
        )

    data = data or {}
    selected_product_id = data.get("product_id")

    from .models import AssignedMembership
    assigned=db.query(AssignedMembership).filter_by(member_id=member.id).first()
    if assigned:
        if selected_product_id and str(selected_product_id)!=str(assigned.product_id):
            raise HTTPException(400,'Use your assigned plan or contact the front desk to change it.')
        selected_product_id=assigned.product_id

    product = None

    if selected_product_id:
        try:
            selected_product_id = int(selected_product_id)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail="Invalid membership selection.",
            )

        product = (
            db.query(MembershipProduct)
            .filter(
                MembershipProduct.id == selected_product_id,
                MembershipProduct.active == True,
                MembershipProduct.is_membership == True,
            )
            .first()
        )

        if (
            not product
            or round(float(product.price or 0), 2)
            not in (150.0, 300.0, 999.0) and not (assigned and product.id==assigned.product_id)
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "That membership plan is not available "
                    "for online renewal."
                ),
            )

    else:
        # Backward-compatible fallback for older frontend builds:
        # renew the member's currently assigned plan.
        current_plan = (
            member.membership_type
            or member.membership_level
            or ""
        ).strip().lower()

        products = (
            db.query(MembershipProduct)
            .filter(
                MembershipProduct.active == True,
                MembershipProduct.is_membership == True,
            )
            .all()
        )

        for candidate in products:
            candidate_name = (
                candidate.name or ""
            ).strip().lower()

            if candidate_name == current_plan:
                product = candidate
                break

        if not product:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Select an available membership plan "
                    "to continue."
                ),
            )

    checkout_price=assigned.rate if assigned else float(product.price or 0)
    if checkout_price<=0:
        raise HTTPException(400,'This no-charge membership is managed at the front desk.')

    merchant_id = os.getenv(
        "CLOVER_MERCHANT_ID",
        "",
    ).strip()

    api_token = (
        os.getenv(
            "CLOVER_ECOMMERCE_PRIVATE_KEY",
            "",
        ).strip()
        or os.getenv(
            "CLOVER_API_TOKEN",
            "",
        ).strip()
    )

    clover_env = os.getenv(
        "CLOVER_ENV",
        "production",
    ).lower()

    if not merchant_id or not api_token:
        raise HTTPException(
            status_code=500,
            detail="Clover credentials missing.",
        )

    base_url = (
        "https://api.clover.com"
        if clover_env == "production"
        else "https://apisandbox.dev.clover.com"
    )

    app_url = os.getenv(
        "TNG_APP_URL",
        "https://tngos.tngboxinggym.com",
    ).rstrip("/")

    payload = {
        "customer": {
            "firstName": member.first_name or "",
            "lastName": member.last_name or "",
            "email": member.email or user.email or "",
            "phoneNumber": member.phone or "",
        },
        "redirectUrls": {
            "success": (
                f"{app_url}/"
                "?member_renewal=success"
            ),
            "failure": (
                f"{app_url}/"
                "?member_renewal=failed"
            ),
        },
        "shoppingCart": {
            "lineItems": [
                {
                    "name": product.name,
                    "price": int(
                        round(checkout_price * 100)
                    ),
                    "unitQty": 1,
                }
            ]
        },
    }

    headers = {
        "Authorization": f"Bearer {api_token}",
        "X-Clover-Merchant-Id": merchant_id,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        response = httpx.post(
            (
                f"{base_url}"
                "/invoicingcheckoutservice/v1/checkouts"
            ),
            json=payload,
            headers=headers,
            timeout=20.0,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=(
                "Could not connect to Clover."
            ),
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail=(
                "Clover could not create "
                "the renewal checkout."
            ),
        )

    try:
        checkout = response.json()
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Invalid response from Clover.",
        ) from exc

    checkout_id = (
        checkout.get("checkoutSessionId")
        or checkout.get("id")
    )

    checkout_url = (
        checkout.get("href")
        or checkout.get("url")
        or checkout.get("checkoutUrl")
        or checkout.get("checkout_url")
    )

    if not checkout_id or not checkout_url:
        raise HTTPException(
            status_code=502,
            detail=(
                "Clover did not return "
                "a checkout link."
            ),
        )

    db.add(MembershipRenewal(
        member_id=member.id, product_id=product.id,
        checkout_id=str(checkout_id), amount=checkout_price,
    ))
    db.commit()

    return {
        "success": True,
        "checkout_id": str(checkout_id),
        "checkout_url": checkout_url,
        "membership": {
            "id": product.id,
            "name": product.name,
            "price": checkout_price,
        },
    }




@router.get("/me/transactions")
def member_transactions(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = member_account_for_user(db, user)

    sales = (
        db.query(Sale)
        .filter(Sale.member_id == account.member_id)
        .order_by(
            Sale.sale_date.desc(),
            Sale.id.desc(),
        )
        .all()
    )

    from ..services.purchase_history import purchase_details
    return {
        "transactions": [
            {
                "id": sale.id,
                **purchase_details(db,sale),
                "amount": float(sale.amount or 0),
                "sale_date": (
                    sale.sale_date.isoformat()
                    if sale.sale_date
                    else None
                ),
                "payment_status": sale.payment_status,
                "transaction_status": sale.transaction_status,
                "payment_method": sale.payment_method,
                "product": (
                    sale.product.name
                    if sale.product
                    else "TNG Payment"
                ),
                "clover_payment_id":
                    sale.clover_payment_id,
                "clover_order_id":
                    sale.clover_order_id,
            }
            for sale in sales
        ]
    }


@router.get("/me/videos")
def member_portal_videos(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    # Require a real linked member account.
    member_account_for_user(db, user)

    return approved_member_video_library(db)


@router.get('/admin/{member_id}/videos')
def admin_member_video_library(member_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_admin(user)
    if not db.get(Member,member_id):raise HTTPException(404,'Member profile not found')
    return approved_member_video_library(db)


def approved_member_video_library(db):
    rows = (
        db.query(FighterPortalVideo)
        .filter(
            FighterPortalVideo.approved == True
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


@router.get("/me")
def member_me(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = member_account_for_user(db, user)
    member = db.query(Member).filter(Member.id == account.member_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member profile not found")

    profile_photo = (
        db.query(MemberProfilePhoto)
        .filter(
            MemberProfilePhoto.member_id
            == member.id
        )
        .first()
    )

    latest_scan = (
        db.query(InBodyScan)
        .filter(InBodyScan.member_id == member.id)
        .order_by(InBodyScan.scan_date.desc())
        .first()
    )

    from ..services.member_reporting import membership_report,membership_evidence
    from .models import AssignedMembership
    category=membership_report(member,membership_evidence(db))['membership_category']
    status_label={'active':'Active','expiring':'Active — expiring soon','expired':'Expired','inactive':'Inactive','contact':'No membership assigned','review':'Membership review'}[category]
    assigned=db.query(AssignedMembership).filter_by(member_id=member.id).first()

    return {
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
        },
        "member": {
            "id": member.id,
            "first_name": member.first_name,
            "last_name": member.last_name,
            "email": member.email,
            "phone": member.phone,
            "member_number": member.member_number,
            "digital_member_id": member.digital_member_id,
            "barcode": member.barcode,
            "qr_code": member.qr_code,
            "membership_start": member.membership_start,
            "membership_end": member.membership_end,
            "last_payment_date": member.last_payment_date,
            "next_billing_date": member.next_billing_date,
            "autopay_enabled": member.autopay_enabled,
            "billing_status": member.billing_status,
            "membership_status": 'not_enrolled' if category=='contact' else 'needs_review' if category=='review' else effective_membership_status(member),
            "membership_status_label":status_label,
            "account_status":"active",
            "assigned_rate":assigned.rate if assigned else member.monthly_rate,
            "assigned_months":assigned.months if assigned else None,
            "membership_type": member.membership_type,
            "membership_level": member.membership_level,
            "waiver_signed": member.waiver_signed,
            "assigned_coach": member.assigned_coach,
            "last_checkin": member.last_checkin,
            "total_checkins": member.total_checkins,
            "billing_cycle": member.billing_cycle,
            "monthly_rate": member.monthly_rate,
            "next_billing_date": member.next_billing_date,
            "autopay_enabled": member.autopay_enabled,
            "billing_status": member.billing_status,
            "photo_url": (
                "/api/member/me/photo"
                if profile_photo
                else member.photo_url
            ),
        },
        "inbody": {
            "linked": bool(account.inbody_user_id),
            "inbody_user_id": account.inbody_user_id,
            "consent": account.member_consent_inbody,
            "last_synced_at": account.inbody_last_synced_at,
            "latest_scan": serialize_scan(latest_scan) if latest_scan else None,
        },
    }


def serialize_scan(s: InBodyScan):
    return {
        "id": s.id,
        "scan_date": s.scan_date,
        "weight": s.weight,
        "skeletal_muscle_mass": s.skeletal_muscle_mass,
        "body_fat_mass": s.body_fat_mass,
        "percent_body_fat": s.percent_body_fat,
        "bmi": s.bmi,
        "visceral_fat_level": s.visceral_fat_level,
        "bmr": s.bmr,
        "inbody_score": s.inbody_score,
        "source": s.source,
    }




def _inbody_result_config():
    return {
        "api_key": os.getenv("INBODY_API_KEY", "").strip(),
        "account": os.getenv("INBODY_ACCOUNT", "").strip(),
        "result_url": os.getenv("INBODY_RESULT_URL", "").strip(),
    }


def _inbody_response_shape(value, depth=0):
    """
    Return field names / structure only.
    Never return health measurement values.
    """
    if depth > 3:
        return "..."

    if isinstance(value, dict):
        return {
            str(key): _inbody_response_shape(child, depth + 1)
            for key, child in list(value.items())[:50]
        }

    if isinstance(value, list):
        if not value:
            return []

        return [
            _inbody_response_shape(value[0], depth + 1)
        ]

    return type(value).__name__


async def _fetch_inbody_result(
    user_token: str,
    test_datetime: str,
):
    config = _inbody_result_config()

    missing = [
        key
        for key, value in config.items()
        if not value
    ]

    if missing:
        raise RuntimeError(
            "Missing InBody configuration: "
            + ", ".join(missing)
        )

    headers = {
        "Content-Type": "application/json",
        "api-key": config["api_key"],
        "Account": config["account"],
    }

    body = {
        "UserToken": user_token,
        "Datetimes": test_datetime,
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            config["result_url"],
            headers=headers,
            json=body,
        )

    response.raise_for_status()

    try:
        return response.json()
    except Exception as exc:
        raise RuntimeError(
            "InBody result API did not return JSON"
        ) from exc


@router.post("/inbody/webhook")
async def inbody_webhook(request: Request):
    """
    LookinBody Web -> TNGOS callback.

    InBody can be configured with a custom webhook header.
    We use X-TNG-InBody-Webhook and compare it to an
    environment variable stored securely on the backend.
    """
    expected_secret = os.getenv("INBODY_WEBHOOK_SECRET", "").strip()

    if not expected_secret:
        raise HTTPException(
            status_code=503,
            detail="InBody webhook is not configured",
        )

    supplied_secret = request.headers.get(
        "X-TNG-InBody-Webhook",
        "",
    ).strip()

    if supplied_secret != expected_secret:
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook credentials",
        )

    # Parse incoming JSON without logging the body because
    # it may contain member health/body-composition information.
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook payload",
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Webhook payload must be a JSON object",
        )

    # LookinBody webhook identifiers.
    # UserID = member ID stored in LookinBody Web.
    # TelHP = UserToken / mobile phone identifier.
    user_id = str(payload.get("UserID") or "").strip()
    user_token = str(payload.get("TelHP") or "").strip()
    test_datetime = str(
        payload.get("TestDatetimes") or ""
    ).strip()

    is_temp_raw = str(
        payload.get("IsTempData") or ""
    ).strip().lower()

    is_temp = is_temp_raw in {
        "true",
        "1",
        "yes",
        "y",
    }

    # Temporary measurements are not available through the
    # result API until reviewed/corrected in LookinBody Web.
    if is_temp:
        return {
            "ok": True,
            "received": True,
            "status": "temporary_data_ignored",
            "user_id_present": bool(user_id),
            "user_token_present": bool(user_token),
            "test_datetime_present": bool(test_datetime),
        }

    if not user_id and not user_token:
        raise HTTPException(
            status_code=400,
            detail="Webhook contains no UserID or UserToken",
        )

    config = _inbody_result_config()

    if not all(config.values()):
        return {
            "ok": True,
            "received": True,
            "status": "result_sync_not_configured",
            "user_id_present": bool(user_id),
            "user_token_present": bool(user_token),
            "test_datetime_present": bool(test_datetime),
        }

    # The documented GetInBodyData request uses UserToken
    # (TelHP) and Datetimes.
    if not user_token or not test_datetime:
        return {
            "ok": True,
            "received": True,
            "status": "result_sync_missing_identifier",
            "user_id_present": bool(user_id),
            "user_token_present": bool(user_token),
            "test_datetime_present": bool(test_datetime),
        }

    try:
        result = await _fetch_inbody_result(
            user_token=user_token,
            test_datetime=test_datetime,
        )
    except httpx.HTTPStatusError as exc:
        # Always acknowledge the webhook so InBody does not
        # treat a result-API permission issue as a webhook failure.
        return {
            "ok": True,
            "received": True,
            "status": "result_sync_pending",
            "result_api_status": exc.response.status_code,
            "user_id_present": bool(user_id),
            "user_token_present": bool(user_token),
            "test_datetime_present": bool(test_datetime),
        }
    except (httpx.RequestError, RuntimeError):
        return {
            "ok": True,
            "received": True,
            "status": "result_sync_pending",
            "user_id_present": bool(user_id),
            "user_token_present": bool(user_token),
            "test_datetime_present": bool(test_datetime),
        }

    return {
        "ok": True,
        "received": True,
        "status": "result_received",
        "user_id_present": bool(user_id),
        "user_token_present": bool(user_token),
        "test_datetime_present": bool(test_datetime),
        "result_shape": _inbody_response_shape(result),
    }


@router.get("/inbody/scans")
def my_inbody_scans(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    account = member_account_for_user(db, user)
    scans = (
        db.query(InBodyScan)
        .filter(InBodyScan.member_id == account.member_id)
        .order_by(InBodyScan.scan_date.asc())
        .all()
    )
    return [serialize_scan(x) for x in scans]


@router.post("/admin/{member_id}/inbody/link")
def link_inbody(
    member_id: int,
    data: LinkInBodyIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)
    account = db.query(MemberAccount).filter(MemberAccount.member_id == member_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Member account has not been activated")
    account.inbody_user_id = data.inbody_user_id.strip()
    account.member_consent_inbody = data.consent
    account.inbody_linked_at = datetime.utcnow()
    db.commit()
    return {"ok": True, "member_id": member_id, "inbody_user_id": account.inbody_user_id}


@router.post("/admin/{member_id}/inbody/scans")
def add_manual_scan(
    member_id: int,
    data: ManualInBodyScanIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require_admin(user)
    member = db.query(Member).filter(Member.id == member_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    scan = InBodyScan(
        member_id=member_id,
        scan_date=data.scan_date,
        weight=data.weight,
        skeletal_muscle_mass=data.skeletal_muscle_mass,
        body_fat_mass=data.body_fat_mass,
        percent_body_fat=data.percent_body_fat,
        bmi=data.bmi,
        visceral_fat_level=data.visceral_fat_level,
        bmr=data.bmr,
        inbody_score=data.inbody_score,
        source="manual",
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)
    return serialize_scan(scan)



