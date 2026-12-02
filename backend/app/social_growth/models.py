from datetime import datetime
import uuid
from sqlalchemy import (
    Column,
    String,
    Integer,
    Boolean,
    DateTime,
    Text,
    ForeignKey,
    UniqueConstraint,
    ForeignKeyConstraint,
)
from app.database import Base


def uid():
    return uuid.uuid4().hex


class Organization(Base):
    __tablename__ = "growth_organizations"
    id = Column(String(32), primary_key=True, default=uid)
    name = Column(String(160), nullable=False)
    mode = Column(String(20), nullable=False, default="assisted")
    paused = Column(Boolean, nullable=False, default=True)
    ai_limit = Column(Integer, nullable=False, default=50)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Membership(Base):
    __tablename__ = "growth_memberships"
    org_id = Column(String(32), ForeignKey("growth_organizations.id"), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    role = Column(String(20), nullable=False)


class Brand(Base):
    __tablename__ = "growth_brands"
    id = Column(String(32), primary_key=True, default=uid)
    org_id = Column(
        String(32), ForeignKey("growth_organizations.id"), nullable=False, index=True
    )
    name = Column(String(160), nullable=False)
    voice = Column(Text, nullable=False, default="Clear, welcoming and factual")
    audience = Column(String(600), nullable=False, default="")
    market = Column(String(160), nullable=False, default="")
    website = Column(String(500), nullable=False, default="")
    color = Column(String(7), nullable=False, default="#ed2546")
    __table_args__ = (
        UniqueConstraint("org_id", "id"),
        UniqueConstraint("org_id", "name"),
    )


class Content(Base):
    __tablename__ = "growth_content"
    id = Column(String(32), primary_key=True, default=uid)
    org_id = Column(
        String(32), ForeignKey("growth_organizations.id"), nullable=False, index=True
    )
    brand_id = Column(String(32), nullable=False)
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    platform = Column(String(40), nullable=False)
    audience = Column(String(600), nullable=False, default="")
    objective = Column(String(300), nullable=False, default="")
    keyword = Column(String(200), nullable=False, default="")
    cta = Column(String(300), nullable=False, default="")
    source = Column(String(30), nullable=False, default="manual")
    status = Column(String(30), nullable=False, default="draft")
    version = Column(Integer, nullable=False, default=1)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        UniqueConstraint("org_id", "id"),
        ForeignKeyConstraint(
            ["org_id", "brand_id"], ["growth_brands.org_id", "growth_brands.id"]
        ),
    )


class ContentVersion(Base):
    __tablename__ = "growth_content_versions"
    id = Column(String(32), primary_key=True, default=uid)
    org_id = Column(String(32), nullable=False, index=True)
    content_id = Column(String(32), nullable=False)
    version = Column(Integer, nullable=False)
    snapshot = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "content_id"], ["growth_content.org_id", "growth_content.id"]
        ),
        UniqueConstraint("content_id", "version"),
    )


class Approval(Base):
    __tablename__ = "growth_approvals"
    id = Column(String(32), primary_key=True, default=uid)
    org_id = Column(String(32), nullable=False, index=True)
    content_id = Column(String(32), nullable=False)
    version = Column(Integer, nullable=False)
    reviewer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    decision = Column(String(20), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "content_id"], ["growth_content.org_id", "growth_content.id"]
        ),
    )


class PublishingPlan(Base):
    __tablename__ = "growth_publishing_plans"
    id = Column(String(32), primary_key=True, default=uid)
    org_id = Column(String(32), nullable=False, index=True)
    content_id = Column(String(32), nullable=False)
    version = Column(Integer, nullable=False)
    scheduled_at = Column(DateTime, nullable=False, index=True)
    status = Column(String(20), nullable=False, default="planned")
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "content_id"], ["growth_content.org_id", "growth_content.id"]
        ),
    )


class Campaign(Base):
    __tablename__ = "growth_campaigns"
    id = Column(String(32), primary_key=True, default=uid)
    org_id = Column(
        String(32), ForeignKey("growth_organizations.id"), nullable=False, index=True
    )
    brand_id = Column(String(32), nullable=False)
    name = Column(String(160), nullable=False)
    objective = Column(String(600), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "brand_id"], ["growth_brands.org_id", "growth_brands.id"]
        ),
    )


class Keyword(Base):
    __tablename__ = "growth_keywords"
    id = Column(String(32), primary_key=True, default=uid)
    org_id = Column(
        String(32), ForeignKey("growth_organizations.id"), nullable=False, index=True
    )
    brand_id = Column(String(32), nullable=False)
    phrase = Column(String(200), nullable=False)
    intent = Column(String(40), nullable=False, default="unverified")
    source = Column(String(40), nullable=False, default="user_entered")
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "brand_id"], ["growth_brands.org_id", "growth_brands.id"]
        ),
        UniqueConstraint("brand_id", "phrase"),
    )


class Usage(Base):
    __tablename__ = "growth_ai_usage"
    org_id = Column(String(32), ForeignKey("growth_organizations.id"), primary_key=True)
    month = Column(String(7), primary_key=True)
    count = Column(Integer, nullable=False, default=0)


class Audit(Base):
    __tablename__ = "growth_audit_logs"
    id = Column(String(32), primary_key=True, default=uid)
    org_id = Column(
        String(32), ForeignKey("growth_organizations.id"), nullable=False, index=True
    )
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(80), nullable=False)
    resource_id = Column(String(32), nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class RequestBudget(Base):
    __tablename__ = "growth_request_budgets"
    scope = Column(String(20), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    bucket = Column(String(12), primary_key=True)
    count = Column(Integer, nullable=False, default=0)


GROWTH_TABLES = [
    RequestBudget.__table__,
    Organization.__table__,
    Membership.__table__,
    Brand.__table__,
    Content.__table__,
    ContentVersion.__table__,
    Approval.__table__,
    PublishingPlan.__table__,
    Campaign.__table__,
    Keyword.__table__,
    Usage.__table__,
    Audit.__table__,
]
