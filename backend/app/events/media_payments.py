"""Paid media credentials: hosted checkout and signed, verified payment completion."""

import json
import hashlib
import hmac
import os
import re
from datetime import datetime
from urllib.parse import urlsplit

import requests
from fastapi import Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.exc import IntegrityError

from app.database import Base, get_db
from .media import router, MediaApplication, event_for, link

PRICE_CENTS = 6000


class MediaPayment(Base):
    __tablename__ = "event_media_payments"
    application_id = Column(
        Integer, ForeignKey("event_media_applications.id"), primary_key=True
    )
    token_hash = Column(String(64), nullable=False)
    total_cents = Column(Integer, nullable=False)
    state = Column(String(30), nullable=False, default="pending")
    checkout_id = Column(String(255), unique=True)
    checkout_url = Column(Text)
    payment_id = Column(String(255), unique=True)
    paid_at = Column(DateTime)
    order_id = Column(Integer, ForeignKey("ticket_orders.id"), unique=True)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def config():
    merchant = os.getenv("CLOVER_MERCHANT_ID", "").strip()
    token = (
        os.getenv("CLOVER_ECOMMERCE_PRIVATE_KEY") or os.getenv("CLOVER_API_TOKEN") or ""
    ).strip()
    if not merchant or not token or not os.getenv("CLOVER_WEBHOOK_SECRET", "").strip():
        raise HTTPException(
            503,
            "Payment is temporarily unavailable. Your application is saved; please try again later.",
        )
    base = (
        "https://api.clover.com"
        if os.getenv("CLOVER_ENV", "production").lower() == "production"
        else "https://apisandbox.dev.clover.com"
    )
    return merchant, token, base


def safe_checkout_url(url):
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    return (
        parsed.scheme == "https"
        and not parsed.username
        and not parsed.password
        and parsed.port in (None, 443)
        and (
            host == "clover.com"
            or host.endswith(".clover.com")
            or host == "dev.clover.com"
            or host.endswith(".dev.clover.com")
        )
    )


def application_checkout(db, application, key, existing=False):
    if not key:
        return {"received": True}
    payment = db.get(MediaPayment, application.id)
    if payment and not hmac.compare_digest(payment.token_hash, digest(key)):
        return {"received": True}
    if existing and not payment:
        return {"received": True}
    if not payment:
        payment = MediaPayment(
            application_id=application.id,
            token_hash=digest(key),
            total_cents=PRICE_CENTS * application.team_size,
            state="pending",
        )
        db.add(payment)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return {"received": True}
    if payment.state == "paid":
        return {"received": True, "payment_status": "paid"}
    if application.status == "declined":
        raise HTTPException(
            409, "Please contact TNG about this application before paying."
        )
    if payment.checkout_url:
        return {"received": True, "checkout_url": payment.checkout_url}
    merchant, token, base = config()
    # Atomic claim prevents retries or concurrent submissions from charging twice.
    claimed = (
        db.query(MediaPayment)
        .filter_by(application_id=application.id, state="pending")
        .update({MediaPayment.state: "creating"}, synchronize_session=False)
    )
    db.commit()
    if not claimed:
        raise HTTPException(
            409,
            "Checkout is processing or needs confirmation. Do not pay again; contact TNG.",
        )
    event = event_for(db, application.event_id)
    name = application.name.split(maxsplit=1)
    return_url = link(application.event_id) + "?media_payment=return"
    payload = {
        "customer": {
            "firstName": name[0],
            "lastName": name[1] if len(name) > 1 else "",
            "email": application.email,
        },
        "redirectUrls": {"success": return_url, "failure": return_url + "&cancelled=1"},
        "shoppingCart": {
            "lineItems": [
                {
                    "name": f"{event.name} - Media Pass",
                    "note": "TNG media credential, $60 per person",
                    "price": PRICE_CENTS,
                    "unitQty": application.team_size,
                }
            ]
        },
    }
    try:
        result = requests.post(
            base + "/invoicingcheckoutservice/v1/checkouts",
            json=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "X-Clover-Merchant-Id": merchant,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=30,
        )
        if result.status_code >= 400:
            # Only explicit 4xx rejection permits another creation attempt.
            payment.state = "pending" if 400 <= result.status_code < 500 else "unknown"
            db.commit()
            raise HTTPException(
                503,
                "Checkout could not be confirmed. Your application is saved; contact TNG before paying again.",
            )
        data = result.json()
        checkout_id = data.get("checkoutSessionId") or data.get("id")
        url = (
            data.get("href")
            or data.get("url")
            or data.get("checkoutUrl")
            or data.get("checkout_url")
        )
        if not checkout_id or not safe_checkout_url(url):
            raise ValueError()
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        payment.state = "unknown"
        db.commit()
        raise HTTPException(
            503, "Checkout confirmation was interrupted. Do not pay again; contact TNG."
        )
    payment.state = "ready"
    payment.checkout_id = str(checkout_id)
    payment.checkout_url = url
    db.commit()
    return {"received": True, "checkout_url": url}


class PaymentStatusBody(BaseModel):
    checkout_key: str = Field(min_length=32, max_length=100)


@router.post("/{event_id}/media/payment-status")
def payment_status(
    event_id: int, body: PaymentStatusBody, response: Response, db=Depends(get_db)
):
    response.headers["Cache-Control"] = "no-store"
    payment = (
        db.query(MediaPayment)
        .join(MediaApplication, MediaApplication.id == MediaPayment.application_id)
        .filter(
            MediaApplication.event_id == event_id,
            MediaPayment.token_hash == digest(body.checkout_key),
        )
        .first()
    )
    if not payment:
        raise HTTPException(
            404,
            "Payment session not found. Contact TNG if you already submitted a form.",
        )
    application = db.get(MediaApplication, payment.application_id)
    from app.ticketing.models import TicketOrder
    from app.ticketing.delivery import ticket_page_url

    order = db.get(TicketOrder, payment.order_id) if payment.order_id else None
    return {
        "ticket_url": (
            ticket_page_url(order)
            if order and application.status == "approved" and payment.state == "paid"
            else None
        ),
        "payment_status": payment.state,
        "application_status": application.status,
        "total_cents": payment.total_cents,
        "checkout_url": (
            payment.checkout_url
            if payment.state == "ready" and application.status != "declined"
            else None
        ),
    }


def media_payment_summary(db, application_id):
    payment = db.get(MediaPayment, application_id)
    return (
        {
            "status": payment.state,
            "total_cents": payment.total_cents,
            "paid_at": payment.paid_at.isoformat() + "Z" if payment.paid_at else None,
        }
        if payment
        else None
    )


def process_media_payment(db, reference, payment_id, status):
    """Called only AFTER webhook signature and merchant checks. Fail closed on evidence."""
    payment = (
        db.query(MediaPayment)
        .filter_by(checkout_id=reference)
        .with_for_update()
        .first()
    )
    if not payment:
        return None
    if status in ("REFUNDED", "VOIDED"):
        from app.ticketing.models import IssuedTicket, TicketOrder

        if payment.order_id:
            db.query(IssuedTicket).filter_by(order_id=payment.order_id).update(
                {IssuedTicket.status: "void"}
            )
            db.get(TicketOrder, payment.order_id).payment_status = "refunded"
        payment.state = "review_required"
        db.get(MediaApplication, payment.application_id).status = "pending"
        db.commit()
        return {
            "received": True,
            "message": "Media access suspended for payment review",
        }
    if payment.state == "review_required":
        return {"received": True, "message": "Media payment requires staff review"}
    if status != "APPROVED":
        return {"received": True, "message": "Media payment is not approved"}
    if not payment_id or not re.fullmatch(r"[A-Za-z0-9_-]{1,255}", str(payment_id)):
        raise HTTPException(400, "Valid payment ID is required")
    if payment.payment_id and payment.payment_id != str(payment_id):
        raise HTTPException(409, "Media pass already has a different payment")
    # The signed webhook binds checkout and payment IDs. Read the merchant's
    # authoritative payment to verify full amount, success, and refund evidence.
    merchant, _, base = config()
    api_token = os.getenv("CLOVER_API_TOKEN", "").strip()
    if not api_token:
        raise HTTPException(503, "Payment verification is unavailable")
    try:
        result = requests.get(
            f"{base}/v3/merchants/{merchant}/payments/{payment_id}",
            params={"expand": "refunds"},
            headers={"Authorization": f"Bearer {api_token}"},
            timeout=30,
        )
        result.raise_for_status()
        evidence = result.json()
        valid = (
            evidence.get("id") == str(payment_id)
            and evidence.get("result") == "SUCCESS"
            and type(evidence.get("amount")) is int
            and evidence["amount"] == payment.total_cents
            and evidence.get("currency", "USD") == "USD"
            and not evidence.get("voided")
            and not evidence.get("refunded")
            and not evidence.get("refunds", {}).get("elements")
        )
    except (requests.RequestException, ValueError, AttributeError, TypeError):
        raise HTTPException(
            503,
            "Media payment evidence could not be verified; retry payment notification",
        )
    if not valid:
        raise HTTPException(
            409, "Media payment needs review; full payment was not verified"
        )
    application = (
        db.query(MediaApplication)
        .filter_by(id=payment.application_id)
        .with_for_update()
        .one()
    )
    already_paid = payment.state == "paid"
    payment.state = "paid"
    payment.payment_id = str(payment_id)
    payment.paid_at = payment.paid_at or datetime.utcnow()
    # Repeated notifications must not undo a subsequent staff decision.
    if not already_paid and application.status == "pending":
        application.status = "approved"
        application.reviewed_at = datetime.utcnow()
    from app.ticketing.models import EventTicketType, TicketOrder
    from app.ticketing.service import generate_receipt_number, issue_paid_order
    from app.ticketing.delivery import queue_deliveries, deliver_order

    order = db.get(TicketOrder, payment.order_id) if payment.order_id else None
    if application.status == "approved":
        if not order:
            # Serialize type creation across different paid applications for this event.
            from app.matchmaker.models import BoxingEvent

            db.query(BoxingEvent).filter_by(
                id=application.event_id
            ).with_for_update().one()
            ticket_type = (
                db.query(EventTicketType)
                .filter_by(
                    event_id=application.event_id, name="Media Pass", active=False
                )
                .first()
            )
            if not ticket_type:
                ticket_type = EventTicketType(
                    event_id=application.event_id,
                    name="Media Pass",
                    price_cents=PRICE_CENTS,
                    active=False,
                    commission_type="none",
                    commission_value=0,
                )
                db.add(ticket_type)
                db.flush()
            items = [
                {
                    "ticket_type_id": ticket_type.id,
                    "quantity": application.team_size,
                    "price_cents": PRICE_CENTS,
                    "commission_cents": 0,
                }
            ]
            order = TicketOrder(
                event_id=application.event_id,
                buyer_name=application.name,
                buyer_email=application.email,
                buyer_phone=None,
                subtotal_cents=payment.total_cents,
                fee_cents=0,
                total_cents=payment.total_cents,
                payment_provider="clover_media",
                payment_id=str(payment_id),
                payment_status="paid",
                paid_at=payment.paid_at,
                items_json=json.dumps(items),
                receipt_number=generate_receipt_number(application.event_id),
            )
            db.add(order)
            db.flush()
            payment.order_id = order.id
        issue_paid_order(db, order, json.loads(order.items_json))
        queue_deliveries(db, order)
    db.commit()
    if order and application.status == "approved":
        deliver_order(db, order, force=False)
    return {
        "received": True,
        "message": "Media payment verified",
        "already_paid": already_paid,
    }
