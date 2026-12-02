from datetime import datetime, timedelta
from decimal import Decimal
import json
import os
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import update, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database import get_db
from app.core.dependencies import current_user
from app.models import Member, SecurityLog
from .models import Product, ShoppingList, Activity, AIUsage
from .schemas import (
    ProductInput,
    ListInput,
    ApproveInput,
    ReminderInput,
    Selection,
    STOREFRONT,
)
from .engine import generate_list, adult, eligible, review_required, DISCLOSURE
from .recommendations import recommend
from app.social_growth.rate_limit import write_budget


def enabled():
    if os.getenv("NEXGEN_SHOPPING_ENABLED", "0") != "1":
        raise HTTPException(404, "NexGen shopping lists are not enabled")


router = APIRouter(
    prefix="/api/nexgen",
    tags=["NexGen shopping lists"],
    dependencies=[Depends(enabled), Depends(write_budget)],
)


def admin(user=Depends(current_user)):
    if user.role != "admin":
        raise HTTPException(403, "NexGen administrator access required")
    return user


def member(db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role != "member":
        raise HTTPException(403, "Member portal access required")
    from app.member_portal.routes import member_account_for_user

    account = member_account_for_user(db, user)
    row = db.get(Member, account.member_id)
    if not row:
        raise HTTPException(403, "Member profile is unavailable")
    return row


def row_for(db, key, m):
    row = db.query(ShoppingList).filter_by(id=key, member_id=m.id).first()
    if not row:
        raise HTTPException(404, "Shopping list not found")
    return row


def product_dict(p):
    result = {col.name: getattr(p, col.name) for col in p.__table__.columns}
    result["verified_at"] = p.verified_at.isoformat() + "Z"
    for key in ["allergens", "dietary_tags", "programs"]:
        result[key] = json.loads(result[key])
    result.pop("professional_review_evidence", None)
    return result


def list_dict(row):
    return {
        "id": row.id,
        "program": row.program,
        "supply_days": row.supply_days,
        "status": row.status,
        "snapshot": json.loads(row.snapshot),
        "reminder_opt_in": row.reminder_opt_in,
        "reminder_at": row.reminder_at.isoformat() + "Z" if row.reminder_at else None,
        "created_at": row.created_at.isoformat() + "Z",
        "approved_at": row.approved_at.isoformat() + "Z" if row.approved_at else None,
    }


def reserve_ai(db, member_id):
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    factory = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
    month = datetime.utcnow().strftime("%Y-%m")
    db.execute(
        factory(AIUsage)
        .values(member_id=member_id, month=month, count=0)
        .on_conflict_do_nothing(index_elements=["member_id", "month"])
    )
    count = db.execute(
        update(AIUsage)
        .where(
            AIUsage.member_id == member_id, AIUsage.month == month, AIUsage.count < 10
        )
        .values(count=AIUsage.count + 1)
    ).rowcount
    if count != 1:
        db.rollback()
        raise HTTPException(429, "Monthly recommendation attempt limit reached")
    db.commit()


def build(db, m, body):
    products = db.query(Product).filter_by(active=True).order_by(Product.sku).all()
    source = "verified_catalog_rules"
    if (
        body.use_ai
        and not body.selections
        and not body.supplement_free
        and not review_required(m, body)
    ):
        if os.getenv("NEXGEN_AI_ENABLED", "0") == "1" and os.getenv("OPENAI_API_KEY"):
            safe = [
                p
                for p in products
                if body.program in json.loads(p.programs)
                and not eligible(p, body, datetime.utcnow())
                and (
                    not body.preferred_flavors
                    or p.flavor.lower() in body.preferred_flavors
                )
            ]
            reserve_ai(db, m.id)
            ids, source = recommend(safe, body.program, body.dietary_requirements)
            if not body.selections:
                body = body.model_copy(
                    update={
                        "selections": [
                            Selection(
                                product_id=i,
                                daily_servings=Decimal(
                                    next(
                                        p for p in safe if p.id == i
                                    ).plan_daily_servings
                                ),
                            )
                            for i in ids
                        ]
                    }
                )
        else:
            source = "ai_unavailable"
    result = generate_list(m, body, products)
    result["generation_source"] = (
        result["generation_source"] if source == "verified_catalog_rules" else source
    )
    if source in {"ai_unavailable", "ai_failed"}:
        result[
            "notice"
        ] += " AI selection is unavailable; only your selected verified catalog products are used."
    row = ShoppingList(
        member_id=m.id,
        supply_days=body.supply_days,
        program=body.program,
        snapshot=json.dumps(result),
        reminder_opt_in=body.reminder_opt_in,
    )
    db.add(row)
    db.flush()
    db.add(Activity(member_id=m.id, list_id=row.id, kind="list_generated"))
    db.commit()
    return list_dict(row)


@router.get("/catalog")
def catalog(db: Session = Depends(get_db), m=Depends(member)):
    products = (
        db.query(Product).filter_by(active=True).order_by(Product.name).limit(200).all()
        if adult(m)
        else []
    )
    return {
        "products": [product_dict(p) for p in products],
        "adult_eligible": adult(m),
        "storefront": STOREFRONT,
        "disclosure": DISCLOSURE,
        "external_cart_transfer_enabled": False,
        "verified_purchase_confirmation_available": False,
        "ai_configured": bool(os.getenv("OPENAI_API_KEY"))
        and os.getenv("NEXGEN_AI_ENABLED", "0") == "1",
    }


@router.post("/storefront-click")
def direct_store_click(db: Session = Depends(get_db), m=Depends(member)):
    db.add(Activity(member_id=m.id, kind="store_referral_click"))
    db.commit()
    return {"recorded": True, "purchase_confirmed": False}


@router.get("/lists")
def lists(db: Session = Depends(get_db), m=Depends(member)):
    return [
        list_dict(r)
        for r in db.query(ShoppingList)
        .filter_by(member_id=m.id)
        .order_by(ShoppingList.created_at.desc())
        .limit(100)
    ]


@router.post("/lists", status_code=201)
def generate(body: ListInput, db: Session = Depends(get_db), m=Depends(member)):
    return build(db, m, body)


@router.post("/lists/{key}/reorder", status_code=201)
def reorder(
    key: str, body: ListInput, db: Session = Depends(get_db), m=Depends(member)
):
    previous = row_for(db, key, m)
    # New screening and current prices/labels are mandatory. No reuse of a previous approval.
    selections = [
        Selection(
            product_id=i["product_id"], daily_servings=Decimal(i["daily_servings"])
        )
        for i in json.loads(previous.snapshot)["items"]
    ]
    return build(
        db, m, body.model_copy(update={"selections": selections, "use_ai": False})
    )


@router.post("/lists/{key}/approve")
def approve(
    key: str, body: ApproveInput, db: Session = Depends(get_db), m=Depends(member)
):
    row = (
        db.query(ShoppingList)
        .filter_by(id=key, member_id=m.id)
        .with_for_update()
        .first()
    )
    if not row:
        raise HTTPException(404, "Shopping list not found")
    snapshot = json.loads(row.snapshot)
    if snapshot["items"] and not adult(m):
        raise HTTPException(
            409, "Adult eligibility must be verified before product consideration"
        )
    for item in snapshot["items"]:
        p = db.get(Product, item["product_id"])
        if (
            not p
            or not p.active
            or p.verified_at.isoformat() + "Z" != item["verified_at"]
            or p.verified_at < datetime.utcnow() - timedelta(days=30)
        ):
            raise HTTPException(
                409,
                "Catalog information changed or expired. Reorder to regenerate and review a fresh list.",
            )
    approved_at = datetime.utcnow()
    changed = db.execute(
        update(ShoppingList)
        .where(
            ShoppingList.id == key,
            ShoppingList.member_id == m.id,
            ShoppingList.approved_at.is_(None),
        )
        .values(
            status="approved",
            approved_at=approved_at,
            reminder_at=(
                approved_at + timedelta(days=max(1, row.supply_days - 3))
                if row.reminder_opt_in
                else None
            ),
        )
    ).rowcount
    if changed:
        db.add(Activity(member_id=m.id, list_id=row.id, kind="list_approved"))
    db.commit()
    db.refresh(row)
    return list_dict(row)


@router.put("/lists/{key}/reminder")
def reminder(
    key: str, body: ReminderInput, db: Session = Depends(get_db), m=Depends(member)
):
    row = row_for(db, key, m)
    row.reminder_opt_in = body.opt_in
    row.reminder_at = (
        row.approved_at + timedelta(days=max(1, row.supply_days - 3))
        if body.opt_in and row.approved_at
        else None
    )
    db.commit()
    return list_dict(row)


@router.post("/lists/{key}/storefront")
def storefront(key: str, db: Session = Depends(get_db), m=Depends(member)):
    row = row_for(db, key, m)
    if not row.approved_at:
        raise HTTPException(409, "Review and approve the shopping list first")
    db.add(Activity(member_id=m.id, list_id=row.id, kind="store_referral_click"))
    db.commit()
    return {
        "url": STOREFRONT,
        "cart_transferred": False,
        "notice": "Open the official storefront and manually select your products, flavors and quantities. This click is not a purchase.",
    }


@router.post("/lists/{key}/member-reported-purchase")
def report(key: str, db: Session = Depends(get_db), m=Depends(member)):
    row = row_for(db, key, m)
    if not row.approved_at:
        raise HTTPException(409, "Approve the list before reporting a purchase")
    changed = db.execute(
        update(ShoppingList)
        .where(
            ShoppingList.id == key,
            ShoppingList.member_id == m.id,
            ShoppingList.status != "member_reported_purchase",
        )
        .values(status="member_reported_purchase")
    ).rowcount
    if changed:
        db.add(
            Activity(member_id=m.id, list_id=row.id, kind="member_reported_purchase")
        )
    db.commit()
    return {
        "status": "member_reported_purchase",
        "verified": False,
        "notice": "Member report only. No provider confirmation or retail revenue is inferred.",
    }


@router.get("/admin/catalog")
def admin_catalog(db: Session = Depends(get_db), user=Depends(admin)):
    return [
        product_dict(p) for p in db.query(Product).order_by(Product.name).limit(200)
    ]


@router.post("/admin/catalog", status_code=201)
def create_product(
    body: ProductInput, db: Session = Depends(get_db), user=Depends(admin)
):
    if body.plan_daily_servings > body.max_daily_servings:
        raise HTTPException(400, "Plan servings cannot exceed the verified label limit")
    data = body.model_dump(exclude={"label_and_price_verified"})
    for key in ["servings_per_container", "max_daily_servings", "plan_daily_servings"]:
        data[key] = str(data[key])
    for key in ["allergens", "dietary_tags", "programs"]:
        data[key] = json.dumps(data[key])
    row = Product(**data, reviewed_by=user.id)
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "SKU already exists")
    db.add(
        SecurityLog(
            user_id=user.id,
            action="NEXGEN_CATALOG_VERIFIED",
            description="Verified catalog record " + row.id,
            endpoint="/api/nexgen/admin/catalog",
            success=True,
        )
    )
    db.commit()
    return product_dict(row)


@router.put("/admin/catalog/{key}")
def update_product(
    key: str, body: ProductInput, db: Session = Depends(get_db), user=Depends(admin)
):
    row = db.get(Product, key)
    if not row:
        raise HTTPException(404, "Product not found")
    if body.plan_daily_servings > body.max_daily_servings:
        raise HTTPException(400, "Plan servings cannot exceed the verified label limit")
    data = body.model_dump(exclude={"label_and_price_verified"})
    for key, value in data.items():
        if key in [
            "servings_per_container",
            "max_daily_servings",
            "plan_daily_servings",
        ]:
            value = str(value)
        if key in ["allergens", "dietary_tags", "programs"]:
            value = json.dumps(value)
        setattr(row, key, value)
    row.verified_at = datetime.utcnow()
    row.reviewed_by = user.id
    db.add(
        SecurityLog(
            user_id=user.id,
            action="NEXGEN_CATALOG_UPDATED",
            description="Catalog reverified; existing lists require fresh review",
            endpoint="/api/nexgen/admin/catalog",
            success=True,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "SKU already exists")
    return product_dict(row)


@router.get("/admin/overview")
def overview(db: Session = Depends(get_db), user=Depends(admin)):
    lists = (
        db.query(ShoppingList).order_by(ShoppingList.created_at.desc()).limit(200).all()
    )
    counts = dict(
        db.query(Activity.kind, func.count(Activity.id)).group_by(Activity.kind).all()
    )
    popularity = {}
    for row in lists:
        for item in json.loads(row.snapshot)["items"]:
            popularity[item["sku"]] = popularity.get(item["sku"], 0) + 1
    return {
        "generated_program_lists": counts.get("list_generated", 0),
        "referral_clicks": counts.get("store_referral_click", 0),
        "member_reported_purchases": counts.get("member_reported_purchase", 0),
        "verified_purchases": None,
        "verified_retail_revenue_cents": None,
        "cart_transfer_enabled": False,
        "replenishment_due": db.query(ShoppingList)
        .filter(
            ShoppingList.reminder_opt_in == True,
            ShoppingList.reminder_at <= datetime.utcnow(),
        )
        .count(),
        "recent_lists": [
            {
                "id": r.id,
                "member_id": r.member_id,
                "program": r.program,
                "days": r.supply_days,
                "status": r.status,
                "created_at": r.created_at.isoformat() + "Z",
            }
            for r in lists
        ],
        "product_popularity_recent_200_lists": popularity,
        "notice": "Recommendations and referral clicks are not sales. Purchase reports are unverified. Reminders are in-app only; no outbound messages are sent.",
    }
