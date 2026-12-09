"""Public fight reminders for authenticated members; no notifications or purchases."""
from datetime import date,datetime
from zoneinfo import ZoneInfo
from app.matchmaker.models import BoxingEvent,BoxingEventPublication
from app.ticketing.models import EventTicketType,IssuedTicket,PaperTicket,PaperTicketBatch,EventTableStock
from app.ticketing.offline_paper import UNRECORDED
from app.ticketing.sales_access import sales_access
from app.ticketing.sales_links import company_sellers,public_sales_url

CLOSED={'cancelled','canceled','void','archived','completed','finished','deleted','removed','postponed','unscheduled'}

def central_today():
    return datetime.now(ZoneInfo('America/Chicago')).date()


def has_online_stock(db,event_id):
    paper_only={r.ticket_type_id for r in db.query(EventTableStock).filter_by(event_id=event_id)}
    types=db.query(EventTicketType).filter_by(event_id=event_id,active=True).all()
    candidates=[t for t in types if t.id not in paper_only and t.price_cents>=0]
    for kind in candidates:
        if kind.inventory is None:return True,'Buy tickets'
        sold=db.query(IssuedTicket).filter(IssuedTicket.ticket_type_id==kind.id,IssuedTicket.status.in_(['valid','used'])).count()
        held=db.query(PaperTicket).join(PaperTicketBatch).filter(PaperTicketBatch.ticket_type_id==kind.id,PaperTicket.status.in_((*UNRECORDED,'complimentary','complimentary_used'))).count()
        if kind.inventory>sold+held:return True,'Buy tickets'
    return False,'Tickets are sold out' if candidates else 'Tickets coming soon'


def upcoming_fight_reminders(db,today=None):
    today=today or central_today()
    rows=db.query(BoxingEvent,BoxingEventPublication).join(BoxingEventPublication,BoxingEventPublication.event_id==BoxingEvent.id).filter(BoxingEventPublication.published.is_(True),BoxingEvent.event_date>=today.isoformat()).order_by(BoxingEvent.event_date,BoxingEvent.id).all()
    events=[]
    for event,pub in rows:
        if (event.status or '').strip().lower() in CLOSED:continue
        try:day=date.fromisoformat(event.event_date)
        except (TypeError,ValueError):continue
        if day<today:continue
        company=next((s for s in company_sellers(db,event.id) if sales_access(db,event.id,s)['sales_open']),None)
        access=sales_access(db,event.id,company)
        available,message=has_online_stock(db,event.id)
        if not access['sales_open']:available,message=False,'Ticket sales are closed'
        events.append({'id':event.id,'title':pub.public_title or event.name,'event_date':day.isoformat(),
            'date_label':day.strftime('%A, %B ')+str(day.day)+day.strftime(', %Y'),
            'days_until':(day-today).days,'doors_time':pub.doors_time or '',
            'first_bout_time':pub.first_bout_time or '', 'venue':event.venue or '',
            'venue_address':event.venue_address or '', 'tickets_available':available,
            'ticket_url':public_sales_url(event.id,company.public_code if company else None,source='member-portal') if available else None,
            'ticket_message':message})
        if len(events)==3:break
    return {'events':events,'timezone':'America/Chicago','as_of':today.isoformat()}
