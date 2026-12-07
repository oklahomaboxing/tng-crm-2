"""Net-target fighter paper packages. Allocations never count as paid revenue."""
import json
from uuid import UUID,uuid5
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.core.dependencies import staff_user
from .paper import router,create_batch,BatchCreate,batch_summary
from .models import EventSeller,EventTicketType,FighterPaperPackage,PaperTicketBatch
from .service import seller_commission_cents

class PackagePlan(BaseModel):
    seller_id:int
    ga_type_id:int
    reserved_type_id:int
    target_net_cents:int=Field(ge=100,le=10000000,strict=True)

class PackageCreate(PackagePlan):
    request_key:UUID
    expected_plan:dict


def plan(db,event_id,body):
    seller=db.query(EventSeller).filter_by(id=body.seller_id,event_id=event_id,active=True,seller_type='fighter').first()
    if not seller:raise HTTPException(400,'Choose an active fighter seller for this event')
    ga=db.query(EventTicketType).filter_by(id=body.ga_type_id,event_id=event_id,active=True).first()
    reserved=db.query(EventTicketType).filter_by(id=body.reserved_type_id,event_id=event_id,active=True).first()
    if not ga or not reserved or ga.id==reserved.id or 'table' in ga.name.lower() or 'table' in reserved.name.lower():
        raise HTTPException(400,'Choose distinct active GA and Reserved types. Tables are sold by TNG separately.')
    if not any(w in ga.name.lower() for w in ('general','ga')) or 'reserved' not in reserved.name.lower():
        raise HTTPException(400,'Select the General Admission and Reserved ticket types')
    prices=[t.price_cents for t in (ga,reserved)]
    commissions=[seller_commission_cents(db,t,t.price_cents,seller.id) for t in (ga,reserved)]
    net=[p-c for p,c in zip(prices,commissions)]
    if any(c<0 or c>p for p,c in zip(prices,commissions)) or min(net)<=0:raise HTTPException(409,'Prices and commissions must leave positive net revenue')
    options=[]
    for a in range(1,201):
        for b in range(1,201):
            amount=a*net[0]+b*net[1]
            if amount>=body.target_net_cents:
                options.append(((amount-body.target_net_cents,abs(a-3*b),a+b),a,b))
    if not options:raise HTTPException(409,'Target exceeds the supported 200 tickets per type. Split the package after review.')
    _,a,b=min(options)
    lines=[{'ticket_type_id':t.id,'name':t.name,'quantity':q,'price_cents':p,'commission_per_ticket_cents':c} for t,q,p,c in zip((ga,reserved),(a,b),prices,commissions)]
    gross=sum(l['quantity']*l['price_cents'] for l in lines);commission=sum(l['quantity']*l['commission_per_ticket_cents'] for l in lines)
    return {'seller_id':seller.id,'seller_name':seller.display_name,'target_net_cents':body.target_net_cents,'lines':lines,'face_value_cents':gross,'estimated_commission_cents':commission,'estimated_net_cents':gross-commission,'notice':'Estimates assume every ticket sells at face value. Net is before fight expenses, fees and taxes. Printing is not a sale.'}

@router.post('/events/{event_id}/fighter-packages/preview')
def preview_package(event_id:int,body:PackagePlan,db:Session=Depends(get_db),user=Depends(staff_user)):
    return plan(db,event_id,body)

@router.post('/events/{event_id}/fighter-packages')
def create_package(event_id:int,body:PackageCreate,db:Session=Depends(get_db),user=Depends(staff_user)):
    seller=db.query(EventSeller).filter_by(id=body.seller_id,event_id=event_id).with_for_update().first()
    if not seller:raise HTTPException(404,'Seller not found')
    signature=json.dumps(body.model_dump(exclude={'request_key','expected_plan'}),sort_keys=True)
    existing=db.query(FighterPaperPackage).filter_by(request_key=str(body.request_key)).first()
    if existing:
        if existing.event_id!=event_id or existing.plan_json!=signature:raise HTTPException(409,'Request key belongs to another package')
        return package_summary(db,existing)
    assigned=db.query(FighterPaperPackage).filter_by(event_id=event_id,seller_id=seller.id).first()
    if assigned:
        if assigned.plan_json!=signature:raise HTTPException(409,'This fighter already has a package. Reconcile existing stock before changing its target or ticket types.')
        return package_summary(db,assigned)
    # Lock both price records in a deterministic order before price review and stock allocation.
    db.query(EventTicketType).filter(EventTicketType.id.in_([body.ga_type_id,body.reserved_type_id])).order_by(EventTicketType.id).with_for_update().all()
    preview=plan(db,event_id,body)
    if preview!=body.expected_plan:raise HTTPException(409,'Prices, commission or package quantities changed. Preview again before allocating.')
    try:
        db.info['defer_paper_batch_commit']=True
        batches=[]
        for line in preview['lines']:
            result=create_batch(event_id,BatchCreate(seller_id=seller.id,ticket_type_id=line['ticket_type_id'],quantity=line['quantity'],request_key=uuid5(body.request_key,str(line['ticket_type_id']))),db,user)
            batches.append(result['id'])
        package=FighterPaperPackage(event_id=event_id,seller_id=seller.id,target_net_cents=body.target_net_cents,batch_ids_json=json.dumps(batches),request_key=str(body.request_key),plan_json=signature)
        db.add(package);db.commit()
        return package_summary(db,package)
    except Exception:
        db.rollback();raise
    finally:db.info.pop('defer_paper_batch_commit',None)


def package_summary(db,row):
    batches=[batch_summary(db,db.get(PaperTicketBatch,bid)) for bid in json.loads(row.batch_ids_json)]
    gross=sum(b['quantity']*b['price_cents'] for b in batches)
    commission=sum(b['quantity']*b['allocation_commission_estimate_cents'] for b in batches)
    from .models import IssuedTicket,PaperTicket
    sold,earned=db.query(func.coalesce(func.sum(IssuedTicket.price_cents),0),func.coalesce(func.sum(IssuedTicket.commission_cents),0)).join(PaperTicket,PaperTicket.order_id==IssuedTicket.order_id).filter(PaperTicket.batch_id.in_(json.loads(row.batch_ids_json)),IssuedTicket.status.in_(['valid','used'])).one()
    sold,earned=int(sold),int(earned)
    return {'id':row.id,'seller_id':row.seller_id,'seller_name':batches[0]['seller_name'],'target_net_cents':row.target_net_cents,'face_value_cents':gross,'estimated_commission_cents':commission,'estimated_net_cents':gross-commission,'recorded_sales_cents':sold,'earned_commission_cents':earned,'recorded_net_cents':sold-earned,'net_target_remaining_cents':max(0,row.target_net_cents-(sold-earned)),'batches':batches}

@router.get('/events/{event_id}/fighter-packages')
def list_packages(event_id:int,db:Session=Depends(get_db),user=Depends(staff_user)):
    return [package_summary(db,row) for row in db.query(FighterPaperPackage).filter_by(event_id=event_id).order_by(FighterPaperPackage.id.desc()).all()]

class TableStockCreate(BaseModel):
    request_key:UUID
    table_count:int=Field(default=11,ge=11,le=11)
    seats_per_table:int=Field(default=8,ge=8,le=8)
    price_cents:int=Field(default=12500,ge=12500,le=12500)

@router.get('/events/{event_id}/table-stock')
def table_stock(event_id:int,db:Session=Depends(get_db),user=Depends(staff_user)):
    from .models import CentralTableStock,EventTableStock
    rows=db.query(EventTableStock).filter_by(event_id=event_id).order_by(EventTableStock.table_number).all()
    if rows:return seat_stock_summary(db,rows)
    row=db.get(CentralTableStock,event_id)
    return table_summary(db,row) if row else None

def table_summary(db,row):
    return {'mode':'legacy_group','table_count':row.table_count,'seats_per_table':row.seats_per_table,'total_seats':row.table_count*row.seats_per_table,'batch':batch_summary(db,db.get(PaperTicketBatch,row.batch_id)),'admission_policy':'One QR pass admits one complete table of 8 together. Do not split, copy or sell this pass as individual seat tickets.'}

@router.post('/events/{event_id}/table-stock')
def create_table_stock(event_id:int,body:TableStockCreate,db:Session=Depends(get_db),user=Depends(staff_user)):
    from app.matchmaker.models import BoxingEvent
    from .models import EventTableStock,TableSeatAssignment,IssuedTicket,PaperTicket,TicketOrder
    from .service import generate_public_code
    event=db.query(BoxingEvent).filter_by(id=event_id).with_for_update(key_share=True).first()
    if not event:raise HTTPException(404,'Event not found')
    existing=db.query(EventTableStock).filter_by(event_id=event_id).order_by(EventTableStock.table_number).all()
    if existing:
        if len(existing)!=11:raise HTTPException(409,'Partial table setup needs staff review')
        return seat_stock_summary(db,existing)
    old=db.query(EventTicketType).filter(EventTicketType.event_id==event_id,EventTicketType.name.ilike('%table%')).order_by(EventTicketType.id).with_for_update().all()
    old_ids=[t.id for t in old]
    # Never relabel sold/held table products, since those QR passes encode different admission terms.
    if old_ids:
        issued=db.query(IssuedTicket).filter(IssuedTicket.ticket_type_id.in_(old_ids),IssuedTicket.status.in_(['valid','used'])).first()
        held=db.query(PaperTicket).join(PaperTicketBatch).filter(PaperTicketBatch.ticket_type_id.in_(old_ids),PaperTicket.status!='returned').first()
        orders=db.query(TicketOrder).filter_by(event_id=event_id).filter(TicketOrder.payment_status.in_(['pending','paid','partial_refund'])).all()
        pending=any(any(int(item.get('ticket_type_id',0)) in old_ids for item in json.loads(o.items_json or '[]')) for o in orders)
        if issued or held or pending:raise HTTPException(409,'Existing table sales, checkouts or printed stock need review before replacing them with 11 eight-seat tables. Nothing was changed.')
    try:
        for kind in old:kind.active=False
        seller=db.query(EventSeller).filter_by(event_id=event_id,seller_type='staff',seller_ref_id=0).first()
        if seller and not seller.active:raise HTTPException(409,'TNG central seller is disabled. Review seller settings first.')
        if not seller:
            seller=EventSeller(event_id=event_id,seller_type='staff',seller_ref_id=0,display_name='TNG — Central table sales',public_code=generate_public_code(event_id,'staff'),active=True);db.add(seller)
        db.flush();db.info['defer_paper_batch_commit']=True
        rows=[]
        for number in range(1,12):
            kind=EventTicketType(event_id=event_id,name=f'Table {number} — Seat',price_cents=12500,inventory=8,commission_type='none',commission_value=0,active=True)
            db.add(kind);db.flush()
            batch=create_batch(event_id,BatchCreate(seller_id=seller.id,ticket_type_id=kind.id,quantity=8,request_key=uuid5(body.request_key,str(number))),db,user)
            row=EventTableStock(event_id=event_id,table_number=number,ticket_type_id=kind.id,seller_id=seller.id,batch_id=batch['id'])
            db.add(row);db.flush();rows.append(row)
            tickets=db.query(PaperTicket).filter_by(batch_id=batch['id']).order_by(PaperTicket.id).all()
            for seat,ticket in enumerate(tickets,1):db.add(TableSeatAssignment(paper_ticket_id=ticket.id,table_stock_id=row.id,seat_number=seat))
        db.commit();return seat_stock_summary(db,rows)
    except Exception:db.rollback();raise
    finally:db.info.pop('defer_paper_batch_commit',None)

@router.get('/fighter-packages/{package_id}/print.pdf')
def print_package(package_id:int,db:Session=Depends(get_db),user=Depends(staff_user)):
    from fastapi.responses import Response
    from app.matchmaker.models import BoxingEvent
    from .models import PaperTicket
    from .security import decrypt_token
    from .paper import event_schedule
    from .paper_design import render_tickets
    package=db.get(FighterPaperPackage,package_id)
    if not package:raise HTTPException(404,'Package not found')
    items=[]
    for bid in json.loads(package.batch_ids_json):
        batch=db.get(PaperTicketBatch,bid);kind=db.get(EventTicketType,batch.ticket_type_id)
        for ticket in db.query(PaperTicket).filter(PaperTicket.batch_id==bid,PaperTicket.status!='returned').order_by(PaperTicket.id):
            items.append({'number':ticket.ticket_number,'raw':decrypt_token(ticket.qr_token_encrypted),'status':ticket.status,'kind':kind.name,'price_cents':batch.price_cents})
    if not items:raise HTTPException(409,'No printable stock remains in this package')
    event=db.get(BoxingEvent,package.event_id);seller=db.get(EventSeller,package.seller_id)
    content=render_tickets(event,seller.display_name,'',0,items,schedule=event_schedule(db,event.id),batch_id=f'PACKAGE {package.id}')
    return Response(content,media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="TNG-fighter-package-{package.id}.pdf"','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})


def seat_stock_summary(db,rows):
    from .models import TableSeatAssignment,PaperTicket
    tables=[]
    for row in rows:
        batch=batch_summary(db,db.get(PaperTicketBatch,row.batch_id))
        seats=db.query(TableSeatAssignment,PaperTicket).join(PaperTicket,PaperTicket.id==TableSeatAssignment.paper_ticket_id).filter(TableSeatAssignment.table_stock_id==row.id).order_by(TableSeatAssignment.seat_number).all()
        tables.append({'table_number':row.table_number,'batch':batch,'seats':[{'seat_number':s.seat_number,'ticket_id':t.id,'ticket_number':t.ticket_number,'status':t.status} for s,t in seats]})
    return {'mode':'individual_seats','table_count':len(rows),'seats_per_table':8,'total_seats':len(rows)*8,'seat_price_cents':12500,'tables':tables,'admission_policy':'Each numbered seat has its own single-admission QR. Guests can arrive separately.'}

@router.get('/events/{event_id}/table-stock/print.pdf')
def print_table_seats(event_id:int,db:Session=Depends(get_db),user=Depends(staff_user)):
    from fastapi.responses import Response
    from app.matchmaker.models import BoxingEvent
    from .models import EventTableStock,TableSeatAssignment,PaperTicket
    from .security import decrypt_token
    from .paper import event_schedule
    from .paper_design import render_tickets
    rows=db.query(EventTableStock).filter_by(event_id=event_id).order_by(EventTableStock.table_number).all()
    if not rows:raise HTTPException(404,'Individual table-seat stock has not been allocated')
    items=[]
    for row in rows:
        seats=db.query(TableSeatAssignment,PaperTicket).join(PaperTicket,PaperTicket.id==TableSeatAssignment.paper_ticket_id).filter(TableSeatAssignment.table_stock_id==row.id,PaperTicket.status!='returned').order_by(TableSeatAssignment.seat_number).all()
        batch=db.get(PaperTicketBatch,row.batch_id)
        for seat,t in seats:items.append({'number':t.ticket_number,'raw':decrypt_token(t.qr_token_encrypted),'status':t.status,'kind':f'TABLE {row.table_number} / SEAT {seat.seat_number} — ADMIT ONE','price_cents':batch.price_cents})
    if not items:raise HTTPException(409,'No printable table seats remain')
    content=render_tickets(db.get(BoxingEvent,event_id),'TNG — Central table sales','',0,items,schedule=event_schedule(db,event_id),batch_id='TABLE SEATS')
    return Response(content,media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="TNG-event-{event_id}-table-seats.pdf"','Cache-Control':'private, no-store'})
