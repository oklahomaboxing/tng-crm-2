from datetime import datetime
import uuid
from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, ForeignKey
from app.database import Base


def uid():
    return uuid.uuid4().hex


class Product(Base):
    __tablename__ = "nexgen_products"
    id = Column(String(32), primary_key=True, default=uid)
    sku = Column(String(100), nullable=False, unique=True)
    name = Column(String(180), nullable=False)
    flavor = Column(String(100), nullable=False)
    family = Column(String(100), nullable=False)
    ingredients = Column(Text, nullable=False)
    allergens = Column(Text, nullable=False)
    programs = Column(Text, nullable=False, default="[]")
    dietary_tags = Column(Text, nullable=False, default="[]")
    servings_per_container = Column(String(30), nullable=False)
    plan_daily_servings = Column(String(30), nullable=False)
    max_daily_servings = Column(String(30), nullable=False)
    price_cents = Column(Integer, nullable=True)
    currency = Column(String(3), nullable=False, default="USD")
    source_url = Column(String(700), nullable=False)
    product_url = Column(String(700), nullable=False, default="")
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    professional_review_evidence = Column(String(600), nullable=False)
    verified_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    active = Column(Boolean, nullable=False, default=True)


class ShoppingList(Base):
    __tablename__ = "nexgen_shopping_lists"
    id = Column(String(32), primary_key=True, default=uid)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    supply_days = Column(Integer, nullable=False)
    program = Column(String(80), nullable=False)
    snapshot = Column(Text, nullable=False)
    status = Column(String(30), nullable=False, default="review_required")
    reminder_opt_in = Column(Boolean, nullable=False, default=False)
    reminder_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    approved_at = Column(DateTime, nullable=True)


class Activity(Base):
    __tablename__ = "nexgen_activity"
    id = Column(String(32), primary_key=True, default=uid)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    list_id = Column(String(32), ForeignKey("nexgen_shopping_lists.id"), nullable=True)
    kind = Column(String(50), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class AIUsage(Base):
    __tablename__ = "nexgen_ai_usage"
    member_id = Column(Integer, ForeignKey("members.id"), primary_key=True)
    month = Column(String(7), primary_key=True)
    count = Column(Integer, nullable=False, default=0)


NEXGEN_TABLES = [
    Product.__table__,
    ShoppingList.__table__,
    Activity.__table__,
    AIUsage.__table__,
]
