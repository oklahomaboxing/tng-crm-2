"""Keep the allocation in the signed terms, separate from seller commissions."""
import re
from decimal import Decimal

PREFIX = "Ticket allocation: In addition to a $1.00 cash purse, the Promoter will provide the Boxer with event tickets totaling $"
SUFFIX = " in face value. The Boxer keeps 100% of gross sales proceeds from these tickets. Any separate ticket commission applies only to other tickets."
REQUEST = "[FIGHTER CHANGE REQUEST]"


SLOT_LINE = re.compile(
    r"^Slot expenses \(separate from cash payout\): hotel \$[0-9,.]+, medicals \$[0-9,.]+, other \$[0-9,.]+\.$",
    re.MULTILINE,
)


def with_slot_line(text, line):
    body, marker, request = (text or "").partition(REQUEST)
    return "\n".join(filter(None, (SLOT_LINE.sub("", body).strip(), line, marker + request)))


def read_terms(text):
    body, _, _ = (text or "").partition(REQUEST)
    body = SLOT_LINE.sub("", body)
    first, _, rest = body.strip().partition("\n")
    if first.startswith(PREFIX) and first.endswith(SUFFIX):
        return first[len(PREFIX):-len(SUFFIX)], rest.strip()
    return "", body.strip()


def editor_fields(contract):
    amount, notes = read_terms(contract.additional_terms)
    return dict(ticket_allocation=bool(amount), ticket_face_value=amount, fighter_terms=notes)


def compose_terms(previous, data):
    amount, notes = read_terms(previous)
    enabled = data.get("ticket_allocation", bool(amount))
    if not isinstance(enabled, bool):
        raise ValueError("Choose a valid ticket arrangement.")
    notes = data.get("fighter_terms", data.get("additional_terms", notes))
    if not isinstance(notes, str) or REQUEST in notes or notes.strip().startswith(PREFIX):
        raise ValueError("Use the ticket arrangement controls and enter plain additional terms.")
    parts = []
    if enabled:
        raw = str(data.get("ticket_face_value", amount)).strip()
        if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", raw) or Decimal(raw) <= 0:
            raise ValueError("Enter a positive total ticket face value with up to two decimal places.")
        parts.append(f"{PREFIX}{Decimal(raw):.2f}{SUFFIX}")
    parts.append(notes.strip())
    expense = SLOT_LINE.search((previous or "").partition(REQUEST)[0])
    if expense:
        parts.append(expense.group())
    _, marker, request = (previous or "").partition(REQUEST)
    if marker:
        parts.append(marker + request)
    return "\n".join(part for part in parts if part)
