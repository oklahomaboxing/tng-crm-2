from datetime import datetime
from fastapi import HTTPException
from decimal import Decimal
from sqlalchemy import func
from sqlalchemy.orm import Session
from .models import EventSeller, EventTicketType, TicketOrder, IssuedTicket, TicketScanLog
from .security import make_raw_token, hash_token, verify_token, encrypt_token
import secrets

def cents_from_commission(ticket_type: EventTicketType, price_cents: int) -> int:
    if ticket_type.commission_type == "none":
        return 0
    if ticket_type.commission_type == "flat":
        return int(Decimal(ticket_type.commission_value) * 100)
    pct = Decimal(ticket_type.commission_value) / Decimal(100)
    return int(Decimal(price_cents) * pct)

def seller_commission_cents(db: Session, ticket_type: EventTicketType, price_cents: int, seller_id: int | None) -> int:
    """Booked fighter terms override the event default; snapshot the result at purchase."""
    from app.matchmaker.models import BoxingContract, BoxingFightOffer
    from .models import CentralTableStock,EventTableStock
    central=db.query(EventTableStock).filter_by(ticket_type_id=ticket_type.id).first() or db.query(CentralTableStock).filter_by(ticket_type_id=ticket_type.id).first()
    if central:
        if seller_id and seller_id!=central.seller_id:
            raise HTTPException(400,'Table passes are sold directly by TNG, not assigned to fighter sellers')
        return 0
    seller = db.get(EventSeller, seller_id) if seller_id else None
    if seller and seller.seller_type == 'fighter' and 'table' in ticket_type.name.lower():
        raise HTTPException(400,'Tables are sold directly by TNG, not through fighter sellers')
    rate = None
    if seller and seller.seller_type == "fighter":
        contracts = db.query(BoxingContract).filter(
            BoxingContract.event_id == ticket_type.event_id,
            BoxingContract.fighter_id == seller.seller_ref_id,
            BoxingContract.ticket_commission_percent > 0,
            ~BoxingContract.status.in_(["declined", "cancelled", "withdrawn", "void", "change_requested"]),
        ).order_by(BoxingContract.id.desc()).all()
        if contracts:
            rate = contracts[0].ticket_commission_percent
        else:
            offer = db.query(BoxingFightOffer).filter(
                BoxingFightOffer.event_id == ticket_type.event_id,
                BoxingFightOffer.fighter_id == seller.seller_ref_id,
                BoxingFightOffer.status == "accepted",
                BoxingFightOffer.ticket_commission_percent > 0,
            ).order_by(BoxingFightOffer.id.desc()).first()
            if offer:
                rate = offer.ticket_commission_percent
    if rate is None:
        return cents_from_commission(ticket_type, price_cents)
    percent = Decimal(str(rate))
    if not percent.is_finite() or not 0 <= percent <= 100:
        raise ValueError("Invalid negotiated ticket commission percentage")
    return int(Decimal(price_cents) * percent / Decimal(100))

def generate_public_code(event_id: int, seller_type: str) -> str:
    return f"{seller_type[:1].upper()}{event_id}-{secrets.token_hex(4).upper()}"

def generate_receipt_number(event_id: int) -> str:
    return f"TNG-{event_id}-{datetime.utcnow().strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"

def generate_ticket_number(event_id: int) -> str:
    return f"TNG-{event_id}-{secrets.token_hex(5).upper()}"

def issue_paid_order(db: Session, order: TicketOrder, line_items: list[dict]) -> list[dict]:
    # A write lock also serializes issuance on SQLite; PostgreSQL holds the row lock
    # until the caller commits both payment and tickets together.
    db.flush()
    db.query(TicketOrder).filter_by(id=order.id).update(
        {TicketOrder.payment_status: TicketOrder.payment_status}, synchronize_session=False)
    order = db.query(TicketOrder).filter_by(id=order.id).populate_existing().one()
    if order.payment_status != "paid":
        raise ValueError("Cannot issue tickets until order is paid")
    existing = db.query(IssuedTicket).filter_by(order_id=order.id).order_by(IssuedTicket.id).all()
    expected = {}
    normalized = []
    for item in line_items:
        ticket_type = db.query(EventTicketType).filter_by(
            id=int(item["ticket_type_id"]), event_id=order.event_id).one()
        qty = int(item["quantity"])
        if qty < 1 or qty > 100:
            raise ValueError("Invalid ticket quantity")
        price = int(item.get("price_cents", ticket_type.price_cents))
        commission = int(item["commission_cents"]) if "commission_cents" in item else seller_commission_cents(db, ticket_type, price, order.seller_id)
        if price < 0 or commission < 0 or commission > price:
            raise ValueError("Invalid ticket price or commission")
        expected[ticket_type.id] = expected.get(ticket_type.id, 0) + qty
        normalized.append((ticket_type, qty, price, commission))
    if not normalized or sum(qty * price for _, qty, price, _ in normalized) != order.subtotal_cents:
        raise ValueError("Ticket items do not match order subtotal")
    if order.total_cents != order.subtotal_cents + order.fee_cents:
        raise ValueError("Ticket order total is invalid")
    counts = {}
    for ticket in existing:
        counts[ticket.ticket_type_id] = counts.get(ticket.ticket_type_id, 0) + 1
    if existing:
        if counts != expected:
            raise ValueError("Partially issued order requires manual review")
        from .security import decrypt_token
        return [{"ticket": t, "raw_qr_token": decrypt_token(t.qr_token_encrypted)} for t in existing]
    issued = []
    for ticket_type, qty, price, commission in normalized:
        for _ in range(qty):
            ticket_number = generate_ticket_number(order.event_id)
            raw = make_raw_token(order.event_id, ticket_number)
            ticket = IssuedTicket(
                order_id=order.id, event_id=order.event_id, ticket_type_id=ticket_type.id,
                seller_id=order.seller_id, ticket_number=ticket_number,
                qr_token_hash=hash_token(raw), qr_token_encrypted=encrypt_token(raw),
                price_cents=price, commission_cents=commission, status="valid",
                attendee_name=order.buyer_name, attendee_email=order.buyer_email)
            db.add(ticket)
            db.flush()
            issued.append({"ticket": ticket, "raw_qr_token": raw})
    # The caller owns the transaction. Never leave paid state committed without tickets.
    return issued

def scan_ticket(db: Session, event_id: int, raw_token: str, scanned_by_user_id: int | None, device_label: str | None = None):
    if not verify_token(raw_token):
        return {"ok": False, "result": "invalid"}

    token_hash = hash_token(raw_token)
    db.query(IssuedTicket).filter_by(qr_token_hash=token_hash).update(
        {IssuedTicket.status: IssuedTicket.status}, synchronize_session=False)
    ticket = db.query(IssuedTicket).filter_by(qr_token_hash=token_hash).populate_existing().first()
    if not ticket:
        from .models import PaperTicket, PaperTicketBatch
        paper = db.query(PaperTicket, PaperTicketBatch.event_id).join(PaperTicketBatch).filter(PaperTicket.qr_token_hash == token_hash).first()
        if paper:
            item, paper_event_id = paper
            if paper_event_id==event_id and item.status in {'released','offline_used','complimentary','complimentary_used'}:
                from app.models import SecurityLog
                db.query(PaperTicketBatch).filter_by(id=item.batch_id).update({PaperTicketBatch.quantity:PaperTicketBatch.quantity},synchronize_session=False)
                db.refresh(item)
                if item.status=='complimentary':
                    item.status='complimentary_used'
                    db.add(SecurityLog(user_id=scanned_by_user_id,action='PAPER_COMPLIMENTARY_ADMITTED',endpoint=f'/api/ticketing/scan/paper/{item.id}',description=f'Complimentary ticket; event {event_id}; batch {item.batch_id}; no sale or commission.',success=True))
                    db.commit()
                    return {'ok':True,'result':'admitted','ticket_number':item.ticket_number,'status':'complimentary_used','complimentary':True,'payment_recorded':False,**paper_admission_details(db,item.batch_id,item.id)}
                if item.status=='released':
                    item.status='offline_used'
                    db.add(SecurityLog(user_id=scanned_by_user_id,action='PAPER_OFFLINE_ADMITTED',endpoint=f'/api/ticketing/scan/paper/{item.id}',description=f'Paper ticket {item.ticket_number}; event {event_id}; batch {item.batch_id}; owner-authorized admission, cash sale not yet recorded.',success=True))
                    db.commit()
                    return {'ok':True,'result':'admitted','ticket_number':item.ticket_number,'status':'offline_used','payment_recorded':False,**paper_admission_details(db,item.batch_id,item.id)}
                if item.status in {'offline_used','complimentary_used'}:
                    db.rollback()
                    return {'ok':False,'result':'already_used','ticket_number':item.ticket_number}
                if item.status=='sold':
                    db.rollback()
                    return scan_ticket(db,event_id,raw_token,scanned_by_user_id,device_label)
            result = "wrong_event" if paper_event_id != event_id else "void" if item.status == "returned" else "not_activated" if item.status == "allocated" else "invalid"
            return {"ok": False, "result": result, "ticket_number": item.ticket_number}
        return {"ok": False, "result": "invalid"}
    if ticket.event_id != event_id:
        result = "wrong_event"
    elif ticket.status == "used":
        result = "already_used"
    elif ticket.status in ("void", "refunded"):
        result = ticket.status
    elif ticket.status != "valid":
        result = "invalid"
    else:
        ticket.status = "used"
        ticket.scanned_at = datetime.utcnow()
        ticket.scanned_by_user_id = scanned_by_user_id
        result = "admitted"

    db.add(TicketScanLog(
        ticket_id=ticket.id,
        event_id=event_id,
        scanned_by_user_id=scanned_by_user_id,
        result=result,
        device_label=device_label,
    ))
    db.commit()
    return {
        "ok": result == "admitted",
        "result": result,
        "ticket_number": ticket.ticket_number,
        "status": ticket.status,
        "ticket_type_id": ticket.ticket_type_id,
        "ticket_type_name": db.get(EventTicketType, ticket.ticket_type_id).name,
        "admission_count": table_admissions(db,ticket.ticket_type_id),
        **seat_details(db,ticket.qr_token_hash),
        "scanned_at": ticket.scanned_at.isoformat() if ticket.scanned_at else None,
    }

def seller_totals(db: Session, event_id: int):
    rows = (
        db.query(
            EventSeller.id.label("seller_id"),
            EventSeller.display_name,
            EventSeller.seller_type,
            EventSeller.public_code,
            EventSeller.email,
            func.count(IssuedTicket.id).label("tickets_sold"),
            func.coalesce(func.sum(IssuedTicket.price_cents), 0).label("gross_sales_cents"),
            func.coalesce(func.sum(IssuedTicket.commission_cents), 0).label("commission_cents"),
        )
        .outerjoin(IssuedTicket, (IssuedTicket.seller_id == EventSeller.id) & (IssuedTicket.status.in_(["valid", "used"])))
        .filter(EventSeller.event_id == event_id)
        .group_by(
            EventSeller.id,
            EventSeller.display_name,
            EventSeller.seller_type,
            EventSeller.public_code,
            EventSeller.email,
        )
        .order_by(func.coalesce(func.sum(IssuedTicket.price_cents), 0).desc())
        .all()
    )
    from .sales_access import sales_access
    sellers = {row.id: row for row in db.query(EventSeller).filter_by(event_id=event_id)}
    return [{**dict(r._mapping), **sales_access(db, event_id, sellers[r.seller_id])} for r in rows]


def table_admissions(db,ticket_type_id):
    from .models import CentralTableStock,EventTableStock
    if db.query(EventTableStock).filter_by(ticket_type_id=ticket_type_id).first():return 1
    row=db.query(CentralTableStock).filter_by(ticket_type_id=ticket_type_id).first()
    return row.seats_per_table if row else 1


def seat_details(db,token_hash):
    from .models import PaperTicket,TableSeatAssignment,EventTableStock
    result=db.query(TableSeatAssignment,EventTableStock).join(PaperTicket,PaperTicket.id==TableSeatAssignment.paper_ticket_id).join(EventTableStock,EventTableStock.id==TableSeatAssignment.table_stock_id).filter(PaperTicket.qr_token_hash==token_hash).first()
    return {'table_number':result[1].table_number,'seat_number':result[0].seat_number} if result else {}


def paper_admission_details(db,batch_id,ticket_id=None):
    from .models import PaperTicketBatch,PaperTicket
    batch=db.get(PaperTicketBatch,batch_id)
    ticket=db.get(PaperTicket,ticket_id) if ticket_id else None
    return {'admission_count':table_admissions(db,batch.ticket_type_id), 'ticket_type_name':db.get(EventTicketType,batch.ticket_type_id).name,**(seat_details(db,ticket.qr_token_hash) if ticket else {})}
