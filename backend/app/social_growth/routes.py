"""Phase 1 planning workspace. No external publishing, ads, billing or credential endpoints."""

from datetime import datetime, timedelta, timezone
import json
import os
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, update
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database import get_db
from app.core.dependencies import staff_user
from app.models import User
from .models import (
    Organization,
    Membership,
    Brand,
    Content,
    ContentVersion,
    Approval,
    PublishingPlan,
    Campaign,
    Keyword,
    Usage,
    Audit,
)
from .schemas import (
    OrgInput,
    MemberInput,
    BrandInput,
    ContentInput,
    ContentEdit,
    VersionInput,
    ReviewInput,
    ScheduleInput,
    GenerateInput,
    KeywordInput,
    CampaignInput,
    SettingsInput,
)
from .integrations import catalog
from .generation import draft
from .rate_limit import write_budget


def enabled():
    if os.getenv("GROWTH_ENABLED", "0") != "1":
        raise HTTPException(
            404, "Marketing and Growth is not enabled in this environment"
        )


router = APIRouter(
    prefix="/api/growth",
    tags=["Marketing and Growth"],
    dependencies=[Depends(enabled), Depends(write_budget)],
)
SEED_BRANDS = [
    "TNG Boxing",
    "TNG Promotions",
    "TNG Foundation – The Next Generation",
    "Oklahoma Boxing",
    "NexGen Nutrition",
    "Personal creator accounts",
]
EDIT = {"owner", "editor"}
REVIEW = {"owner", "reviewer"}


def stamp(value):
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def audit(db, org, user, action, resource=""):
    db.add(Audit(org_id=org, user_id=user.id, action=action, resource_id=resource))


def access(db, org, user, roles=None):
    membership = db.get(Membership, (org, user.id))
    if not membership:
        raise HTTPException(404, "Workspace not found")
    if roles and membership.role not in roles:
        raise HTTPException(403, "Your workspace role cannot perform this action")
    return membership


def owned(db, model, org, key):
    row = db.query(model).filter_by(org_id=org, id=key).first()
    if not row:
        raise HTTPException(404, "Resource not found")
    return row


def serialize(row):
    return {
        c.name: (
            stamp(getattr(row, c.name))
            if isinstance(getattr(row, c.name), datetime)
            else getattr(row, c.name)
        )
        for c in row.__table__.columns
    }


def flush(db):
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That name or item already exists")


def commit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "That name, item or version already exists. Refresh before retrying."
        )


def versioned(db, item, version, **changes):
    changes["version"] = version + 1
    changes["updated_at"] = datetime.utcnow()
    count = db.execute(
        update(Content)
        .where(
            Content.id == item.id,
            Content.org_id == item.org_id,
            Content.version == version,
        )
        .values(**changes)
        .execution_options(synchronize_session=False)
    ).rowcount
    if count != 1:
        db.rollback()
        raise HTTPException(
            409, "Content changed. Reload the latest version before continuing."
        )
    db.expire(item)
    db.refresh(item)
    db.add(
        ContentVersion(
            org_id=item.org_id,
            content_id=item.id,
            version=item.version,
            snapshot=json.dumps(serialize(item)),
        )
    )
    return item


@router.get("/organizations")
def organizations(db: Session = Depends(get_db), user=Depends(staff_user)):
    rows = (
        db.query(Organization, Membership)
        .join(Membership, Membership.org_id == Organization.id)
        .filter(Membership.user_id == user.id)
        .order_by(Organization.created_at)
        .all()
    )
    return [
        {
            "id": o.id,
            "name": o.name,
            "role": m.role,
            "mode": o.mode,
            "paused": o.paused,
            "ai_limit": o.ai_limit,
        }
        for o, m in rows
    ]


@router.post("/organizations", status_code=201)
def create_org(body: OrgInput, db: Session = Depends(get_db), user=Depends(staff_user)):
    if user.role != "admin":
        raise HTTPException(403, "An administrator must create the workspace")
    if db.query(Membership).filter_by(user_id=user.id, role="owner").count() >= 10:
        raise HTTPException(409, "Workspace creation limit reached")
    org = Organization(name=body.name)
    db.add(org)
    flush(db)
    db.add(Membership(org_id=org.id, user_id=user.id, role="owner"))
    if body.seed_tng_brands:
        for name in SEED_BRANDS:
            db.add(Brand(org_id=org.id, name=name, market="Oklahoma City"))
    audit(db, org.id, user, "workspace.created", org.id)
    commit(db)
    return serialize(org) | {"role": "owner"}


@router.get("/organizations/{org}/members")
def members(org: str, db: Session = Depends(get_db), user=Depends(staff_user)):
    access(db, org, user, {"owner"})
    return [
        {"user_id": m.user_id, "name": u.name, "role": m.role}
        for m, u in db.query(Membership, User)
        .join(User, User.id == Membership.user_id)
        .filter(Membership.org_id == org)
        .all()
    ]


@router.put("/organizations/{org}/members")
def member_add(
    org: str, body: MemberInput, db: Session = Depends(get_db), user=Depends(staff_user)
):
    access(db, org, user, {"owner"})
    target = db.get(User, body.user_id)
    if not target or not target.active or target.role not in {"admin", "staff"}:
        raise HTTPException(400, "Select an active TNGOS admin or staff account")
    row = db.get(Membership, (org, body.user_id))
    if row and row.role == "owner":
        raise HTTPException(409, "Owner membership cannot be changed here")
    if not row:
        row = Membership(org_id=org, user_id=body.user_id)
        db.add(row)
    row.role = body.role
    audit(db, org, user, "member.updated")
    commit(db)
    return {"user_id": row.user_id, "role": row.role}


@router.delete("/organizations/{org}/members/{user_id}")
def member_remove(
    org: str, user_id: int, db: Session = Depends(get_db), user=Depends(staff_user)
):
    access(db, org, user, {"owner"})
    row = db.get(Membership, (org, user_id))
    if not row:
        raise HTTPException(404, "Membership not found")
    if row.role == "owner":
        raise HTTPException(409, "Owner membership cannot be removed here")
    db.delete(row)
    audit(db, org, user, "member.removed")
    commit(db)
    return {"removed": True}


@router.get("/organizations/{org}/brands")
def brands(org: str, db: Session = Depends(get_db), user=Depends(staff_user)):
    access(db, org, user)
    return [
        serialize(b)
        for b in db.query(Brand).filter_by(org_id=org).order_by(Brand.name).all()
    ]


@router.post("/organizations/{org}/brands", status_code=201)
def brand_create(
    org: str, body: BrandInput, db: Session = Depends(get_db), user=Depends(staff_user)
):
    access(db, org, user, {"owner"})
    db.query(Organization).filter_by(id=org).with_for_update().one()
    if db.query(Brand).filter_by(org_id=org).count() >= 20:
        raise HTTPException(
            409, "This foundation supports up to 20 brands per workspace"
        )
    row = Brand(org_id=org, **body.model_dump())
    db.add(row)
    flush(db)
    audit(db, org, user, "brand.created", row.id)
    commit(db)
    return serialize(row)


@router.put("/organizations/{org}/brands/{key}")
def brand_edit(
    org: str,
    key: str,
    body: BrandInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, {"owner"})
    row = owned(db, Brand, org, key)
    for field, value in body.model_dump().items():
        setattr(row, field, value)
    audit(db, org, user, "brand.updated", key)
    commit(db)
    return serialize(row)


@router.get("/organizations/{org}/content")
def content_list(
    org: str,
    brand_id: str | None = None,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user)
    q = db.query(Content).filter_by(org_id=org)
    if brand_id:
        owned(db, Brand, org, brand_id)
        q = q.filter_by(brand_id=brand_id)
    return [serialize(c) for c in q.order_by(Content.updated_at.desc()).limit(200)]


@router.post("/organizations/{org}/content", status_code=201)
def content_create(
    org: str,
    body: ContentInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, EDIT)
    owned(db, Brand, org, body.brand_id)
    row = Content(org_id=org, created_by=user.id, **body.model_dump())
    db.add(row)
    flush(db)
    db.add(
        ContentVersion(
            org_id=org,
            content_id=row.id,
            version=row.version,
            snapshot=json.dumps(serialize(row)),
        )
    )
    audit(db, org, user, "content.created", row.id)
    commit(db)
    return serialize(row)


@router.put("/organizations/{org}/content/{key}")
def content_edit(
    org: str,
    key: str,
    body: ContentEdit,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, EDIT)
    row = owned(db, Content, org, key)
    owned(db, Brand, org, body.brand_id)
    row = versioned(
        db, row, body.version, **body.model_dump(exclude={"version"}), status="draft"
    )
    db.query(PublishingPlan).filter_by(
        org_id=org, content_id=key, status="planned"
    ).update({"status": "cancelled"})
    audit(db, org, user, "content.edited_approval_reset", key)
    commit(db)
    return serialize(row)


@router.get("/organizations/{org}/content/{key}/history")
def history(
    org: str, key: str, db: Session = Depends(get_db), user=Depends(staff_user)
):
    access(db, org, user)
    owned(db, Content, org, key)
    return {
        "versions": [
            serialize(v)
            for v in db.query(ContentVersion)
            .filter_by(org_id=org, content_id=key)
            .order_by(ContentVersion.version.desc())
            .limit(100)
        ],
        "approvals": [
            serialize(a)
            for a in db.query(Approval)
            .filter_by(org_id=org, content_id=key)
            .order_by(Approval.created_at.desc())
            .limit(100)
        ],
    }


@router.post("/organizations/{org}/content/{key}/submit")
def submit(
    org: str,
    key: str,
    body: VersionInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, EDIT)
    row = owned(db, Content, org, key)
    if row.status != "draft":
        raise HTTPException(409, "Only drafts can be submitted")
    row = versioned(db, row, body.version, status="in_review")
    audit(db, org, user, "content.submitted", key)
    commit(db)
    return serialize(row)


@router.post("/organizations/{org}/content/{key}/review")
def review(
    org: str,
    key: str,
    body: ReviewInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, REVIEW)
    row = owned(db, Content, org, key)
    if row.status != "in_review":
        raise HTTPException(409, "Content must be submitted for review first")
    row = versioned(
        db,
        row,
        body.version,
        status="approved" if body.decision == "approve" else "draft",
    )
    db.add(
        Approval(
            org_id=org,
            content_id=key,
            version=row.version,
            reviewer_id=user.id,
            decision=body.decision,
        )
    )
    audit(db, org, user, "content." + body.decision, key)
    commit(db)
    return serialize(row)


@router.post("/organizations/{org}/content/{key}/schedule", status_code=201)
def schedule(
    org: str,
    key: str,
    body: ScheduleInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, REVIEW)
    row = owned(db, Content, org, key)
    if row.status != "approved":
        raise HTTPException(
            409, "Only approved content can be added to the publishing plan"
        )
    when = body.scheduled_at.astimezone(timezone.utc).replace(tzinfo=None)
    if when <= datetime.utcnow() or when > datetime.utcnow() + timedelta(days=730):
        raise HTTPException(400, "Choose a future time within two years")
    approved = (
        db.query(Approval)
        .filter_by(org_id=org, content_id=key, version=body.version, decision="approve")
        .first()
    )
    if not approved:
        raise HTTPException(409, "Approval does not match the current version")
    row = versioned(db, row, body.version, status="scheduled")
    plan = PublishingPlan(
        org_id=org, content_id=key, version=body.version, scheduled_at=when
    )
    db.add(plan)
    audit(db, org, user, "plan.created_manual_only", key)
    commit(db)
    return serialize(plan) | {
        "notice": "Planning only. Nothing will be published automatically."
    }


@router.post("/organizations/{org}/content/{key}/archive")
def archive(
    org: str,
    key: str,
    body: VersionInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, EDIT)
    row = owned(db, Content, org, key)
    row = versioned(db, row, body.version, status="archived")
    db.query(PublishingPlan).filter_by(
        org_id=org, content_id=key, status="planned"
    ).update({"status": "cancelled"})
    audit(db, org, user, "content.archived", key)
    commit(db)
    return serialize(row)


@router.get("/organizations/{org}/calendar")
def calendar(org: str, db: Session = Depends(get_db), user=Depends(staff_user)):
    access(db, org, user)
    return [
        serialize(p)
        | {
            "title": c.title,
            "brand_id": c.brand_id,
            "platform": c.platform,
            "manual_only": True,
        }
        for p, c in db.query(PublishingPlan, Content)
        .join(
            Content,
            (Content.id == PublishingPlan.content_id)
            & (Content.org_id == PublishingPlan.org_id),
        )
        .filter(PublishingPlan.org_id == org)
        .order_by(PublishingPlan.scheduled_at)
        .limit(200)
    ]


@router.post("/organizations/{org}/generate")
def generate(
    org: str,
    body: GenerateInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, EDIT)
    brand = owned(db, Brand, org, body.brand_id)
    if body.use_ai:
        month = datetime.utcnow().strftime("%Y-%m")
        # Upsert + conditional increment reserve quota atomically on both supported databases.
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        factory = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
        org_row = db.query(Organization).filter_by(id=org).with_for_update().one()
        statement = (
            factory(Usage)
            .values(org_id=org, month=month, count=0)
            .on_conflict_do_nothing(index_elements=["org_id", "month"])
        )
        db.execute(statement)
        reserved = db.execute(
            update(Usage)
            .where(
                Usage.org_id == org,
                Usage.month == month,
                Usage.count < org_row.ai_limit,
            )
            .values(count=Usage.count + 1)
        ).rowcount
        if reserved != 1:
            db.rollback()
            raise HTTPException(429, "Monthly AI attempt limit reached")
        audit(db, org, user, "generation.ai_attempt_reserved", brand.id)
        commit(db)
    result = draft(brand, body.brief, body.platform, body.use_ai)
    row = Content(
        org_id=org,
        brand_id=brand.id,
        created_by=user.id,
        title=result["title"],
        body=result["body"],
        platform=body.platform,
        audience=brand.audience,
        source=result["source"],
    )
    db.add(row)
    flush(db)
    db.add(
        ContentVersion(
            org_id=org,
            content_id=row.id,
            version=row.version,
            snapshot=json.dumps(serialize(row)),
        )
    )
    audit(db, org, user, "generation." + result["source"], row.id)
    commit(db)
    return result | {"saved": True, "content": serialize(row)}


@router.get("/organizations/{org}/keywords")
def keywords(org: str, db: Session = Depends(get_db), user=Depends(staff_user)):
    access(db, org, user)
    return [
        serialize(k)
        | {
            "monthly_volume": None,
            "difficulty": None,
            "cpc": None,
            "ranking": None,
            "verified": False,
        }
        for k in db.query(Keyword)
        .filter_by(org_id=org)
        .order_by(Keyword.phrase)
        .limit(200)
    ]


@router.post("/organizations/{org}/keywords", status_code=201)
def keyword_add(
    org: str,
    body: KeywordInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, EDIT)
    owned(db, Brand, org, body.brand_id)
    row = Keyword(org_id=org, **body.model_dump())
    db.add(row)
    flush(db)
    audit(db, org, user, "keyword.saved", row.id)
    commit(db)
    return serialize(row)


@router.get("/organizations/{org}/campaigns")
def campaigns(org: str, db: Session = Depends(get_db), user=Depends(staff_user)):
    access(db, org, user)
    return [
        serialize(c)
        for c in db.query(Campaign)
        .filter_by(org_id=org)
        .order_by(Campaign.created_at.desc())
        .limit(200)
    ]


@router.post("/organizations/{org}/campaigns", status_code=201)
def campaign_add(
    org: str,
    body: CampaignInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, EDIT)
    owned(db, Brand, org, body.brand_id)
    row = Campaign(org_id=org, **body.model_dump())
    db.add(row)
    flush(db)
    audit(db, org, user, "campaign.created", row.id)
    commit(db)
    return serialize(row)


@router.get("/organizations/{org}/integrations")
def integrations(org: str, db: Session = Depends(get_db), user=Depends(staff_user)):
    access(db, org, user)
    return {
        "providers": catalog(),
        "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
        "publishing_enabled": False,
        "billing_enabled": False,
    }


@router.put("/organizations/{org}/settings")
def settings(
    org: str,
    body: SettingsInput,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    access(db, org, user, {"owner"})
    row = db.get(Organization, org)
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    audit(db, org, user, "settings.updated", org)
    commit(db)
    return serialize(row)


@router.get("/organizations/{org}/audit")
def logs(org: str, db: Session = Depends(get_db), user=Depends(staff_user)):
    access(db, org, user, REVIEW)
    return [
        serialize(a)
        for a in db.query(Audit)
        .filter_by(org_id=org)
        .order_by(Audit.created_at.desc(), Audit.id)
        .limit(200)
    ]


@router.get("/organizations/{org}/overview")
def overview(
    org: str,
    start: datetime | None = None,
    end: datetime | None = None,
    brand_id: str | None = None,
    db: Session = Depends(get_db),
    user=Depends(staff_user),
):
    membership = access(db, org, user)
    if (start and start.utcoffset() is None) or (end and end.utcoffset() is None):
        raise HTTPException(400, "Date filters require timezone offsets")
    finish = (
        end.astimezone(timezone.utc).replace(tzinfo=None) if end else datetime.utcnow()
    )
    begin = (
        start.astimezone(timezone.utc).replace(tzinfo=None)
        if start
        else finish - timedelta(days=30)
    )
    if begin >= finish or finish - begin > timedelta(days=366 * 3):
        raise HTTPException(400, "Choose a valid range up to three years")
    query = db.query(Content).filter(
        Content.org_id == org, Content.created_at >= begin, Content.created_at < finish
    )
    if brand_id:
        owned(db, Brand, org, brand_id)
        query = query.filter(Content.brand_id == brand_id)
    counts = {
        status: count
        for status, count in query.with_entities(
            Content.status, func.count(Content.id)
        ).group_by(Content.status)
    }
    trend = [
        {"date": str(date), "count": count}
        for date, count in query.with_entities(
            func.date(Content.created_at), func.count(Content.id)
        )
        .group_by(func.date(Content.created_at))
        .order_by(func.date(Content.created_at))
    ]
    row = db.get(Organization, org)
    used = db.get(Usage, (org, datetime.utcnow().strftime("%Y-%m")))
    return {
        "workflow_counts": counts,
        "draft_activity": trend,
        "start": stamp(begin),
        "end": stamp(finish),
        "role": membership.role,
        "mode": row.mode,
        "paused": row.paused,
        "ai_attempts_used": used.count if used else 0,
        "ai_attempt_limit": row.ai_limit,
        "metrics": {
            key: None
            for key in [
                "followers",
                "new_followers",
                "growth_rate",
                "impressions",
                "reach",
                "video_views",
                "watch_time",
                "engagement_rate",
                "website_traffic",
                "keyword_rankings",
                "organic_traffic",
                "conversion_rate",
                "earnings",
                "sponsorship_revenue",
                "ad_spend",
                "roas",
            ]
        },
        "last_synced_at": None,
        "notice": "Workflow counts are stored workspace records. Social/search/revenue metrics are unavailable until authorized integrations exist.",
    }
