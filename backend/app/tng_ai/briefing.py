"""Voice-friendly summaries of authorized TNGOS snapshots."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from app.ai.assistant import answer, choose_topic

DESTINATIONS = {
    "members": "Members", "memberships": "Members", "tickets": "TNG BOXING EVENTS",
    "events": "TNG BOXING EVENTS", "fight card": "Promoter", "promoter": "Promoter",
}


def command(question, previous):
    text = re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()
    text = re.sub(r"^(?:(?:hey|ok|jarvis|tng ai|please|can you|could you) )+", "", text)
    text = text.removesuffix(" please")
    nav = re.fullmatch(r"(?:open|go to|take me to|bring up|pull up) (?:the )?(.+)", text)
    if nav and nav[1] in DESTINATIONS:
        return "navigate", DESTINATIONS[nav[1]]
    if re.search(r"\b(delete|charge|send|email|pay|cancel|modify|edit|add|remove|book|refund|deploy|approve|merge|schedule|transfer)\b", text):
        return "help", None
    if text in {"hello", "hi", "jarvis", "tng ai", "are you there", "are you online", "good morning", "good afternoon", "good evening"}:
        return "hello", None
    if text in {"brief me", "status", "status report", "give me a rundown", "report", "what did i miss"}:
        return "overview", None
    if text in {"what s next", "what needs my attention", "what should i do first", "what s urgent"}:
        return "updates", None
    if previous and text in {"details", "go on", "continue", "tell me more", "break it down"}:
        return previous, "detail"
    return choose_topic(question, previous) or "help", None


def brief(topic, facts, detail=False):
    if detail:
        return answer(topic, facts)
    m, t, event, card = (facts[k] for k in ("members", "tickets", "event", "card"))
    queue = facts["updates"]
    priority = "The operations queue is clear."
    if queue:
        first = queue[0]
        page = first["page"].title().replace("Tng", "TNG")
        count = first["count"]
        issue = f"{first['title'].lower()} ({count})"
        if first["title"] == "Paid orders missing tickets":
            issue = "one paid order is missing tickets" if count == 1 else f"{count} paid orders are missing tickets"
        priority = f"My first priority would be {page}. {issue[0].upper()}{issue[1:]}."
    if topic == "updates":
        return priority + (" Say “details” for the rest." if len(queue) > 1 else "")
    if topic == "members":
        return (f"{m['active']} active memberships, sir. Today's attendance is {m['people_checked_in_today']}. "
                f"{m['expiring']} expire within seven days. {m['expired']} have expired.")
    if topic in ("tickets", "card") and not event:
        return "I don't have a saved event to report on, sir."
    if topic == "tickets":
        quantity = "At least " if t["unknown_quantity_orders"] else ""
        line = (f"{event['name']}. {quantity}{t['paid_quantity']} tickets across {t['paid_orders']} fully paid orders. "
                f"Gross receipts are ${t['gross_paid_cents']/100:,.2f}, including any fees.")
        if t["unknown_quantity_orders"]:
            line += f" Orders with missing quantities require review. Count, {t['unknown_quantity_orders']}."
        if t["partially_refunded_orders"]:
            line += f" Partially refunded orders excluded, {t['partially_refunded_orders']}."
        return line
    if topic == "card":
        return (f"{event['name']}, {event['date'] or 'date pending'}. "
                f"{len(card['bouts'])} bouts on file. {card['signatures_outstanding']} signatures outstanding. "
                f"{card['checklist_open']} checklist items remain."
                + (" Say “details” for the lineup." if card['bouts'] else ""))
    hour = datetime.fromisoformat(facts["generated_at"]).astimezone(ZoneInfo("America/Chicago")).hour
    period = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    return (f"Good {period}, sir. {priority} "
            f"Active memberships stand at {m['active']}. Today's attendance is {m['people_checked_in_today']}.")
