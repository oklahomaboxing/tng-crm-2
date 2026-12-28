"""Staff estimates for bout slots. All stored costs are integer US cents."""
from datetime import datetime, timezone
from io import BytesIO
import json
import os
from base64 import b64encode
from email_validator import validate_email, EmailNotValidError
from pydantic import field_validator, UUID4
from app.mail.delivery import email_configured, send_email

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import Column, ForeignKey, Integer, Text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from app.database import Base
from .models import BoxingBout, BoxingContract
from .ticket_terms import read_terms, with_slot_line

FEE = 30000
LINES = {"purse": "Purse", "hotel": "Hotel", "travel": "Travel",
         "per_diem": "Per diem", "medicals": "Medicals", "other": "Other"}
CORNERS = ("red", "blue")


class SlotQuote(Base):
    __tablename__ = "boxing_slot_quotes"
    bout_id = Column(Integer, ForeignKey("boxing_bouts.id", ondelete="CASCADE"), primary_key=True)
    version = Column(Integer, nullable=False)
    payload = Column(Text, nullable=False)
    __mapper_args__ = {"version_id_col": version}


class Corner(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    fighter_id: int = Field(strict=False, gt=0)
    purse: int = Field(ge=0, le=999999999)
    hotel: int = Field(ge=0, le=999999999)
    travel: int = Field(ge=0, le=999999999)
    per_diem: int = Field(ge=0, le=999999999)
    medicals: int = Field(ge=0, le=999999999)
    other: int = Field(ge=0, le=999999999)


class QuoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    enabled: bool
    version: int = Field(ge=0)
    manager: str = Field(max_length=70, default="")
    manager_email: str = Field(max_length=254, default="")
    red: Corner
    blue: Corner


    @field_validator("manager_email")
    @classmethod
    def clean_address(cls, value):
        if not value:
            return ""
        try:
            return validate_email(value, check_deliverability=False, allow_smtputf8=False).normalized
        except EmailNotValidError as exc:
            raise ValueError("Enter a single valid manager email address.") from exc


class EmailQuote(BaseModel):
    version: int = Field(gt=0)
    recipient: str = Field(min_length=1, max_length=254)
    request_id: UUID4


def matches(data, bout):
    return all(data[c]["fighter_id"] == getattr(bout, c + "_fighter_id") for c in CORNERS)


def workspace_quote(row, bout):
    if not row:
        return None
    data = json.loads(row.payload)
    if not matches(data, bout):
        return {"enabled": False, "version": row.version, "changed": True}
    return {**data, "version": row.version}


def apply_costs(db, bout, corner, costs, contract):
    from .deductions import locked, recorded_total

    if contract is not None:
        if (locked(db, contract) or contract.adobe_signed_at or contract.docusign_signed_at
                or contract.adobe_sent_at or contract.docusign_sent_at
                or (contract.status or "").lower() in {"pending_signature", "delivered", "void", "cancelled", "withdrawn"}):
            return {"skipped": "sent, signed or inactive"}
        if contract.opponent_id and contract.opponent_id != getattr(bout, "blue_fighter_id" if corner == "red" else "red_fighter_id"):
            return {"skipped": "different opponent"}
        if read_terms(contract.additional_terms)[0] and costs["purse"] != 100:
            raise HTTPException(409, f"{corner.title()} has a $1 ticket agreement. Enter $1 or remove that arrangement first.")

    purse = costs["purse"] / 100
    setattr(bout, corner + "_purse", purse)
    if contract is None:
        return {"pending": True, "gross_purse": purse}

    contract.gross_purse = purse
    contract.travel_expense = costs["travel"] / 100
    if costs["hotel"] > 0 and (contract.hotel_provided or "").strip().lower() in {"", "no", "n/a"}:
        contract.hotel_provided = "Yes"
    contract.per_diem_total = costs["per_diem"] / 100
    days = contract.per_diem_days or 0
    if days > 0 and costs["per_diem"] % days == 0:
        contract.per_diem_daily = costs["per_diem"] / days / 100
    else:
        # A quoted total alone does not establish a number of days.
        contract.per_diem_daily = contract.per_diem_days = 0

    details = ", ".join(f"{k} ${costs[k]/100:,.2f}" for k in ("hotel", "medicals", "other"))
    line = f"Slot expenses (separate from cash payout): {details}."
    contract.additional_terms = with_slot_line(contract.additional_terms, line)
    recorded = recorded_total(db, contract)
    if recorded is not None:
        contract.deductions = recorded
    contract.boxer_paid = round((costs["purse"] + costs["travel"] + costs["per_diem"]) / 100
                                - (contract.deductions or 0), 2)
    return {key: getattr(contract, key) for key in (
        "id", "gross_purse", "hotel_provided", "travel_expense", "per_diem_total", "per_diem_daily",
        "per_diem_days", "boxer_paid", "additional_terms"
    )}


def apply_new_contract_quote(db, bout, corner, contract):
    quote = workspace_quote(db.get(SlotQuote, bout.id), bout)
    if quote and quote["enabled"]:
        apply_costs(db, bout, corner, quote[corner], contract)


def sync_corners(db, bout, data):
    updates = {}
    for corner in CORNERS:
        contract = (db.query(BoxingContract)
                    .filter_by(bout_id=bout.id, fighter_id=data[corner]["fighter_id"])
                    .order_by(BoxingContract.id.desc()).with_for_update().first())
        updates[corner] = apply_costs(db, bout, corner, data[corner], contract)
    return updates


def save_quote(db, bout_id, form):
    bout = db.get(BoxingBout, bout_id, with_for_update=True)
    if not bout or not bout.event:
        raise HTTPException(404, "Event bout not found.")
    data = form.model_dump(exclude={"version"})
    row = db.get(SlotQuote, bout_id)
    if not matches(data, bout) or form.version != (row.version if row else 0):
        raise HTTPException(409, "The bout or quote changed. Refresh before saving.")
    previous = json.loads(row.payload) if row else {}
    if "manager_email" not in form.model_fields_set and previous and matches(previous, bout):
        data["manager_email"] = previous.get("manager_email", "")
    contact_only = (previous.get("enabled") and all(previous[c] == data[c] for c in CORNERS)
                    and any(previous.get(k, "") != data[k] for k in ("manager", "manager_email")))
    updates = sync_corners(db, bout, data) if form.enabled and not contact_only else {}
    if not row:
        row = SlotQuote(bout_id=bout_id)
        db.add(row)
    data["issued"] = datetime.now(timezone.utc).date().isoformat()
    row.payload = json.dumps(data)
    try:
        db.flush()
        version = row.version
        db.commit()
    except (StaleDataError, IntegrityError) as exc:
        db.rollback()
        raise HTTPException(409, "Refresh to see the latest quote.") from exc
    return {**data, "version": version, "updates": updates}


def current_quote(db, bout_id, version):
    bout = db.get(BoxingBout, bout_id)
    row = db.get(SlotQuote, bout_id)
    if not row or not bout or not bout.event:
        raise HTTPException(404, "Quote not found.")
    quote = workspace_quote(row, bout)
    if not quote["enabled"] or row.version != version:
        raise HTTPException(409, "Refresh and confirm the current slot quote.")
    return bout, quote


def quote_pdf(db, bout_id, version):
    return render_quote(*current_quote(db, bout_id, version))


def email_quote(db, bout_id, form):
    bout, quote = current_quote(db, bout_id, form.version)
    address = quote.get("manager_email")
    if not address or not quote.get("manager"):
        raise HTTPException(400, "Save a manager name and email before sending.")
    if address != form.recipient:
        raise HTTPException(409, "Manager email changed. Review the saved recipient.")
    if not email_configured():
        raise HTTPException(503, "Email is not configured. Connect a mailbox or download the PDF.")
    total = FEE + sum(quote[c][k] for c in CORNERS for k in LINES)
    event = " ".join(bout.event.name.split())
    payload = {
        "from": os.getenv("RESEND_FROM_EMAIL", "TNG Boxing <marketing@tngboxinggym.com>"),
        "to": [address],
        "subject": f"TNG Boxing | Slot bout estimate for {event}",
        "text": (f"Hello {quote['manager']},\n\n"
                 f"Attached is the slot estimate for {bout.red_fighter.legal_name} vs. "
                 f"{bout.blue_fighter.legal_name} at {event}. "
                 f"The estimated total is ${total/100:,.2f}, including both corners and "
                 f"one ${FEE/100:,.2f} promoter fee.\n\n"
                 "Please reply with any questions about the breakdown.\n\nTNG Boxing"),
        "attachments": [{"filename": f"TNG-Slot-Bout-{bout_id}-v{form.version}.pdf",
                         "content": b64encode(render_quote(bout, quote)).decode("ascii")}],
    }
    try:
        result = send_email(payload, options={"idempotency_key": f"slot-{bout_id}-{form.version}-{form.request_id}"})
        if not result or not result.get("id"):
            raise ValueError("No provider confirmation")
    except Exception as exc:
        raise HTTPException(502, "Email submission was not confirmed. Check sent mail before retrying.") from exc
    return {"recipient": address, "version": form.version}


def render_quote(bout, quote):
    out = BytesIO()
    pdf = Canvas(out, pagesize=(612, 792), invariant=1)
    pdf.setTitle("TNG Boxing | Slot bout estimate")
    ink, muted, gray = "#142237", "#506175", "#EEF3F7"

    def text(x, y, value, size=11, bold=False, color=ink, right=False, width=500):
        font = "Helvetica-Bold" if bold else "Helvetica"
        value = " ".join(str(value).split())
        size = min(size, size * width / max(1, pdf.stringWidth(value, font, size)))
        pdf.setFillColor(color)
        pdf.setFont(font, size)
        (pdf.drawRightString if right else pdf.drawString)(x, y, value)

    def bar(y, height, color):
        pdf.setFillColor(color)
        pdf.rect(42, y, 528, height, stroke=0, fill=1)

    def usd(cents):
        return f"${cents / 100:,.2f}"

    text(42, 742, "TNG BOXING", 13, True)
    text(570, 742, f'ESTIMATE   /   {quote["issued"]}', 10, True, muted, True)
    bar(725, 2, ink)
    text(42, 682, "Slot bout estimate", 28, True)
    text(42, 652, bout.event.name, 16, True, width=524)
    info = [bout.event.event_date, bout.event.venue,
            f"Bout {bout.bout_order}" if bout.bout_order else "", f"{bout.rounds} rounds" if bout.rounds else ""]
    text(42, 631, "   /   ".join(filter(None, info)), 11, color=muted)
    text(42, 604, "Prepared for " + (quote["manager"] or "the bout manager"), 12, True)
    bar(527, 54, gray)
    text(54, 545, "Expense (USD)", 11, True)
    for c, x, color in (("red", 372, "#AD2939"), ("blue", 558, "#1957A5")):
        text(x, 561, c.upper() + " CORNER", 10, True, color, True)
        text(x, 542, getattr(bout, c + "_fighter").legal_name, 12, True, right=True, width=170)
    totals = {c: sum(quote[c][k] for k in LINES) for c in CORNERS}
    for i, (key, name) in enumerate(LINES.items()):
        y = 502 - 34*i
        text(54, y, name)
        for c, x in zip(CORNERS, (372, 558)):
            text(x, y, usd(quote[c][key]), right=True)
        bar(y - 11, 1, gray)
    bar(284, 36, gray)
    text(54, 298, "Corner totals", 12, True)
    for c, x in zip(CORNERS, (372, 558)):
        text(x, 298, usd(totals[c]), 12, True, right=True)
    subtotal = sum(totals.values())
    text(54, 251, "Both corners")
    text(558, 251, usd(subtotal), right=True)
    text(54, 225, "Slot fee payable to the promoter (once per bout)")
    text(558, 225, usd(FEE), right=True)
    bar(149, 54, ink)
    text(54, 170, "Total slot cost", 16, True, "#FFFFFF")
    text(558, 169, usd(subtotal + FEE), 19, True, "#FFFFFF", True)
    text(42, 110, "This estimate includes both fighters’ expenses and one promoter fee.", 10, color=muted)
    text(42, 53, f"TNG BOXING    /    BOUT ID {bout.id}    /    REVISION {quote['version']}", 9, True, muted)
    pdf.save()
    return out.getvalue()
