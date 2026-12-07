import unittest
from uuid import uuid4
import test_stabilization as support
import test_ticketing as tickets
from app.ticketing.models import EventTicketType,PaperTicketBatch,PaperTicket,FighterPaperPackage,CentralTableStock,IssuedTicket
from app.ticketing.paper import record_sales,PaperSale
from app.ticketing.service import scan_ticket,seller_commission_cents
from app.ticketing.security import decrypt_token

class FighterPackageTests(unittest.TestCase):
 setUp=support.StabilizationTests.setUp
 tearDown=support.StabilizationTests.tearDown
 headers=support.StabilizationTests.headers
 order=tickets.TicketingTests.order
 def prepare(self):
  self.order();self.kind.name='General Admissions';self.kind.price_cents=4500;self.kind.commission_value=20;self.kind.inventory=1000
  self.reserved=EventTicketType(event_id=self.event.id,name='Reserved',price_cents=6500,inventory=200,commission_type='percent',commission_value=20)
  self.db.add(self.reserved);self.db.commit()
 def body(self,target=400000):return {'seller_id':self.seller.id,'ga_type_id':self.kind.id,'reserved_type_id':self.reserved.id,'target_net_cents':target}
 def preview(self,target=400000):
  return self.client.post(f'/api/ticketing/events/{self.event.id}/fighter-packages/preview',headers=self.headers(),json=self.body(target))
 def create(self,preview=None,key=None):
  return self.client.post(f'/api/ticketing/events/{self.event.id}/fighter-packages',headers=self.headers(),json={**self.body(),'request_key':key or str(uuid4()),'expected_plan':preview or self.preview().json()})
 def test_net_target_and_idempotent_atomic_allocations_do_not_record_sales(self):
  self.prepare();p=self.preview();self.assertEqual(p.status_code,200,p.text);p=p.json()
  self.assertEqual([l['quantity'] for l in p['lines']],[75,25]);self.assertEqual(p['face_value_cents'],500000);self.assertEqual(p['estimated_net_cents'],400000)
  conrad=self.preview(300000).json();self.assertEqual(conrad['estimated_net_cents'],300000);self.assertEqual(conrad['face_value_cents'],375000)
  count=self.db.query(IssuedTicket).count();key=str(uuid4());r=self.create(p,key);self.assertEqual(r.status_code,200,r.text)
  self.assertEqual(self.create(p,key).json()['id'],r.json()['id']);self.assertEqual(self.db.query(PaperTicketBatch).count(),2);self.assertEqual(self.db.query(PaperTicket).count(),100)
  self.assertEqual(self.db.query(IssuedTicket).count(),count);self.assertEqual(r.json()['recorded_sales_cents'],0)
 def test_refunded_paper_sale_does_not_count_toward_net_target(self):
  self.prepare();r=self.create();self.assertEqual(r.status_code,200,r.text);package=r.json()
  batch=package['batches'][0];paper=self.db.query(PaperTicket).filter_by(batch_id=batch['id']).first()
  record_sales(batch['id'],PaperSale(ticket_ids=[paper.id],confirm_total_cents=batch['price_cents']),self.db,self.users['admin'])
  from app.ticketing.packages import package_summary
  row=self.db.get(FighterPaperPackage,package['id']);self.assertGreater(package_summary(self.db,row)['recorded_net_cents'],0)
  issued=self.db.query(IssuedTicket).filter_by(order_id=paper.order_id).one();issued.status='refunded';self.db.commit()
  self.assertEqual(package_summary(self.db,row)['recorded_net_cents'],0)

 def test_changed_prices_and_insufficient_inventory_never_leave_partial_package(self):
  self.prepare();p=self.preview().json();self.kind.price_cents=5000;self.db.commit();self.assertEqual(self.create(p).status_code,409)
  self.kind.price_cents=4500;self.reserved.inventory=1;self.db.commit();r=self.create();self.assertEqual(r.status_code,409,r.text)
  self.assertEqual(self.db.query(PaperTicketBatch).count(),0);self.assertEqual(self.db.query(PaperTicket).count(),0);self.assertEqual(self.db.query(FighterPaperPackage).count(),0)
 def test_separate_tables_have_eight_125_seats_with_independent_admission(self):
  from app.ticketing.models import EventTableStock,TableSeatAssignment
  self.prepare();old=EventTicketType(event_id=self.event.id,name='Table of 6',price_cents=100000,inventory=20,active=True);self.db.add(old);self.db.commit()
  path=f'/api/ticketing/events/{self.event.id}/table-stock';body={'request_key':str(uuid4())}
  r=self.client.post(path,headers=self.headers(),json=body);self.assertEqual(r.status_code,200,r.text);d=r.json()
  self.assertEqual((d['table_count'],d['seats_per_table'],d['total_seats']),(11,8,88));self.assertEqual(len(d['tables']),11)
  self.assertEqual(self.db.query(TableSeatAssignment).count(),88)
  self.assertEqual(self.client.post(path,headers=self.headers(),json=body).json()['tables'][0]['batch']['id'],d['tables'][0]['batch']['id']);self.db.refresh(old);self.assertFalse(old.active)
  row=self.db.query(EventTableStock).filter_by(table_number=1).one();assignment=self.db.query(TableSeatAssignment).filter_by(table_stock_id=row.id,seat_number=1).one();paper=self.db.get(PaperTicket,assignment.paper_ticket_id);raw=decrypt_token(paper.qr_token_encrypted)
  self.assertEqual(d['tables'][0]['batch']['price_cents'],12500);self.assertEqual(d['tables'][0]['batch']['allocation_commission_estimate_cents'],0)
  self.assertFalse(scan_ticket(self.db,self.event.id,raw,self.users['admin'].id)['ok'])
  record_sales(row.batch_id,PaperSale(ticket_ids=[paper.id],confirm_total_cents=12500),self.db,self.users['admin'])
  admitted=scan_ticket(self.db,self.event.id,raw,self.users['admin'].id);self.assertTrue(admitted['ok']);self.assertEqual(admitted['admission_count'],1);self.assertEqual((admitted['table_number'],admitted['seat_number']),(1,1))
  self.assertFalse(scan_ticket(self.db,self.event.id,raw,self.users['admin'].id)['ok'])
  second=self.db.query(TableSeatAssignment).filter_by(table_stock_id=row.id,seat_number=2).one();p2=self.db.get(PaperTicket,second.paper_ticket_id)
  record_sales(row.batch_id,PaperSale(ticket_ids=[p2.id],confirm_total_cents=12500),self.db,self.users['admin'])
  next_guest=scan_ticket(self.db,self.event.id,decrypt_token(p2.qr_token_encrypted),self.users['admin'].id);self.assertTrue(next_guest['ok']);self.assertEqual(next_guest['seat_number'],2)
  pdf=self.client.get(f'/api/ticketing/events/{self.event.id}/table-stock/print.pdf',headers=self.headers());self.assertEqual(pdf.status_code,200,pdf.text[:100]);self.assertTrue(pdf.content.startswith(b'%PDF-'))
  direct=self.client.post(f'/api/ticketing/public/events/{self.event.id}/orders',json={'buyer_name':'Seat Buyer','buyer_email':'seat@example.com','items':[{'ticket_type_id':row.ticket_type_id,'quantity':1}]});self.assertEqual(direct.status_code,400,direct.text)
  extra=self.client.post(f'/api/ticketing/events/{self.event.id}/paper-batches',headers=self.headers(),json={'seller_id':row.seller_id,'ticket_type_id':row.ticket_type_id,'quantity':1,'request_key':str(uuid4())});self.assertEqual(extra.status_code,409,extra.text)
  details=self.client.get(f'/api/ticketing/paper-batches/{row.batch_id}',headers=self.headers()).json();self.assertEqual(details['tickets'][0]['seat_number'],1)
  with self.assertRaises(Exception):seller_commission_cents(self.db,self.db.get(EventTicketType,row.ticket_type_id),12500,self.seller.id)
 def test_tables_never_replace_existing_table_stock_and_access_is_staff_only(self):
  self.prepare();kind=EventTicketType(event_id=self.event.id,name='Table Seat',price_cents=12500,active=True);self.db.add(kind);self.db.commit()
  from app.ticketing.models import EventSeller
  central=EventSeller(event_id=self.event.id,seller_type='staff',seller_ref_id=0,display_name='Central',public_code='central-test',active=True);self.db.add(central);self.db.commit()
  batch=self.client.post(f'/api/ticketing/events/{self.event.id}/paper-batches',headers=self.headers(),json={'seller_id':central.id,'ticket_type_id':kind.id,'quantity':1,'request_key':str(uuid4())});self.assertEqual(batch.status_code,200,batch.text)
  # Table sales through a fighter seller are forbidden, including legacy table types.
  with self.assertRaises(Exception):seller_commission_cents(self.db,kind,12500,self.seller.id)
  path=f'/api/ticketing/events/{self.event.id}/table-stock'
  for role in ('member','fighter','rep'):self.assertEqual(self.client.post(path,headers=self.headers(role),json={'request_key':str(uuid4())}).status_code,403)

  r=self.client.post(path,headers=self.headers(),json={'request_key':str(uuid4())});self.assertEqual(r.status_code,409,r.text);self.assertEqual(self.db.query(CentralTableStock).count(),0);self.db.refresh(kind);self.assertTrue(kind.active)
 @unittest.skipUnless(support.TEST_DATABASE_URL,'Requires isolated PostgreSQL')
 def test_concurrent_package_requests_allocate_only_once(self):
  from concurrent.futures import ThreadPoolExecutor
  from threading import Barrier
  from app.database import SessionLocal,get_db
  from app.main import app
  self.prepare();payload={**self.body(),'expected_plan':self.preview().json(),'request_key':str(uuid4())};headers=self.headers();event_id=self.event.id;gate=Barrier(2)
  def separate_db():
   with SessionLocal() as db:yield db
  app.dependency_overrides[get_db]=separate_db
  def run(_):
   gate.wait();r=self.client.post(f'/api/ticketing/events/{event_id}/fighter-packages',headers=headers,json=payload);return r.status_code,r.json()
  with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(run,range(2)))
  self.assertEqual([r[0] for r in results],[200,200],results);self.assertEqual(results[0][1]['id'],results[1][1]['id']);self.assertEqual(self.db.query(PaperTicket).count(),100)
 @unittest.skipUnless(support.TEST_DATABASE_URL,'Requires isolated PostgreSQL')
 def test_table_replacement_serializes_with_inflight_checkout(self):
  from concurrent.futures import ThreadPoolExecutor
  from threading import Barrier
  from app.database import SessionLocal,get_db
  from app.main import app
  self.prepare();old=EventTicketType(event_id=self.event.id,name='Table of 6',price_cents=100000,inventory=20,commission_type='none',commission_value=0,active=True);self.db.add(old);self.db.commit()
  eid,tid=self.event.id,old.id;headers=self.headers();gate=Barrier(2)
  def separate_db():
   with SessionLocal() as db:yield db
  app.dependency_overrides[get_db]=separate_db
  def setup():
   gate.wait();r=self.client.post(f'/api/ticketing/events/{eid}/table-stock',headers=headers,json={'request_key':str(uuid4())});return r.status_code
  def checkout():
   gate.wait();r=self.client.post(f'/api/ticketing/public/events/{eid}/orders',json={'buyer_name':'Table Customer','buyer_email':'fixture@example.com','items':[{'ticket_type_id':tid,'quantity':1}]});return r.status_code
  with ThreadPoolExecutor(max_workers=2) as pool:
   a=pool.submit(setup);b=pool.submit(checkout);outcome=(a.result(),b.result())
  self.assertIn(outcome,[(200,400),(409,200)])
 def test_legacy_group_pass_is_not_changed_into_one_seat(self):
  from app.ticketing.models import EventSeller,EventTableStock
  self.prepare();kind=EventTicketType(event_id=self.event.id,name='Table of 8 — group pass',price_cents=100000,inventory=11,commission_type='none',commission_value=0,active=True)
  seller=EventSeller(event_id=self.event.id,seller_type='staff',seller_ref_id=0,display_name='Central',public_code='legacy-group',active=True);self.db.add_all([kind,seller]);self.db.commit()
  b=self.client.post(f'/api/ticketing/events/{self.event.id}/paper-batches',headers=self.headers(),json={'seller_id':seller.id,'ticket_type_id':kind.id,'quantity':11,'request_key':str(uuid4())});self.assertEqual(b.status_code,200,b.text)
  row=CentralTableStock(event_id=self.event.id,ticket_type_id=kind.id,seller_id=seller.id,batch_id=b.json()['id'],table_count=11,seats_per_table=8);self.db.add(row);self.db.commit()
  ticket=self.db.query(PaperTicket).filter_by(batch_id=row.batch_id).first()
  record_sales(row.batch_id,PaperSale(ticket_ids=[ticket.id],confirm_total_cents=100000),self.db,self.users['admin'])
  r=self.client.post(f'/api/ticketing/events/{self.event.id}/table-stock',headers=self.headers(),json={'request_key':str(uuid4())});self.assertEqual(r.status_code,409,r.text);self.assertEqual(self.db.query(EventTableStock).count(),0)
  result=scan_ticket(self.db,self.event.id,decrypt_token(ticket.qr_token_encrypted),self.users['admin'].id);self.assertTrue(result['ok']);self.assertEqual(result['admission_count'],8)
