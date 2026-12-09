import unittest
from datetime import date,datetime,timedelta
from unittest.mock import patch
import test_stabilization as support
from app.matchmaker.models import BoxingEvent,BoxingEventPublication
from app.ticketing.models import EventTicketType,EventSalesWindow,EventSeller,PaperTicketBatch,PaperTicket,TicketOrder
from app.member_portal.fight_reminders import upcoming_fight_reminders

class MemberFightReminderTests(unittest.TestCase):
 setUp=support.StabilizationTests.setUp
 tearDown=support.StabilizationTests.tearDown
 headers=support.StabilizationTests.headers
 today=date(2026,12,9)
 def event(self,day='2027-01-30',status='planning',published=True,name='Saturday Night Fights',inventory=100):
  event=BoxingEvent(name=name,slug=f'fixture-{self.db.query(BoxingEvent).count()}',event_date=day,status=status,venue='TNG Boxing');self.db.add(event);self.db.flush()
  pub=BoxingEventPublication(event_id=event.id,published=published,public_title=name,doors_time='18:00',first_bout_time='19:00',ticket_url='javascript:untrusted-stored-link')
  kind=EventTicketType(event_id=event.id,name='General Admission',price_cents=4500,inventory=inventory,active=True)
  self.db.add_all([pub,kind]);self.db.commit();return event,pub,kind
 def read(self,role='member'):
  with patch('app.member_portal.fight_reminders.central_today',return_value=self.today):
   return self.client.get('/api/member/me/fight-reminders',headers=self.headers(role))
 def test_member_sees_published_upcoming_fight_with_real_purchase_url_and_no_sale(self):
  event,_,_=self.event();r=self.read();self.assertEqual(r.status_code,200,r.text)
  self.assertEqual(r.headers['cache-control'],'private, no-store')
  item=r.json()['events'][0];self.assertEqual(item['days_until'],52);self.assertEqual(item['title'],'Saturday Night Fights');self.assertTrue(item['tickets_available'])
  self.assertIn(f'/events/{event.id}/tickets?source=member-portal',item['ticket_url']);self.assertNotIn('javascript:',item['ticket_url'])
  self.assertEqual(self.db.query(TicketOrder).count(),0)
 def test_empty_past_unpublished_cancelled_completed_and_invalid_dates_are_hidden(self):
  self.assertEqual(self.read().json()['events'],[])
  for options in ({'day':'2026-12-08'},{'published':False},{'status':'cancelled'},{'status':'completed'},{'status':'postponed'},{'day':'not-a-date'}):self.event(**options)
  self.assertEqual(self.read().json()['events'],[])
 def test_today_is_visible_then_automatically_expires_by_chicago_date(self):
  event,_,_=self.event(day='2026-12-09');self.assertEqual(self.read().json()['events'][0]['days_until'],0)
  self.assertEqual(upcoming_fight_reminders(self.db,date(2026,12,10))['events'],[])
 def test_publishing_cancellation_and_inventory_changes_take_effect_on_next_read(self):
  event,pub,kind=self.event();self.assertTrue(self.read().json()['events'])
  pub.published=False;self.db.commit();self.assertEqual(self.read().json()['events'],[])
  pub.published=True;kind.inventory=0;self.db.commit();item=self.read().json()['events'][0];self.assertFalse(item['tickets_available']);self.assertIsNone(item['ticket_url'])
  event.status='cancelled';self.db.commit();self.assertEqual(self.read().json()['events'],[])
 def test_sales_cutoff_respects_open_central_exemption(self):
  event,_,_=self.event();window=EventSalesWindow(event_id=event.id,cutoff_at=datetime.utcnow()-timedelta(hours=1));self.db.add(window);self.db.commit()
  self.assertFalse(self.read().json()['events'][0]['tickets_available'])
  seller=EventSeller(event_id=event.id,seller_type='staff',seller_ref_id=0,display_name='TNG Promotions',public_code='CENTRAL-FIXTURE',active=True);self.db.add(seller);self.db.flush();window.exempt_seller_ids_json=f'[{seller.id}]';self.db.commit()
  item=self.read().json()['events'][0];self.assertTrue(item['tickets_available']);self.assertIn('/tickets/CENTRAL-FIXTURE',item['ticket_url'])
 def test_held_paper_inventory_does_not_advertise_stock_as_online_available(self):
  event,_,kind=self.event(inventory=1)
  seller=EventSeller(event_id=event.id,seller_type='staff',seller_ref_id=0,display_name='Central',public_code='HOLD',active=True);self.db.add(seller);self.db.flush()
  batch=PaperTicketBatch(event_id=event.id,seller_id=seller.id,ticket_type_id=kind.id,quantity=1,price_cents=4500,commission_cents=0,request_key='reminder-stock',created_by_user_id=self.users['admin'].id);self.db.add(batch);self.db.flush()
  self.db.add(PaperTicket(batch_id=batch.id,ticket_number='HOLD-1',qr_token_hash='test-only-hash',qr_token_encrypted='test-only-cipher',status='allocated'));self.db.commit()
  item=self.read().json()['events'][0];self.assertFalse(item['tickets_available']);self.assertIsNone(item['ticket_url'])
 def test_member_account_required_and_only_three_nearest_events_returned(self):
  self.assertEqual(self.client.get('/api/member/me/fight-reminders').status_code,401)
  for role in ('rep','fighter','staff'):self.assertEqual(self.read(role).status_code,403)
  for day in ('2027-03-01','2027-02-01','2027-01-01','2027-04-01'):self.event(day=day,name=day)
  self.assertEqual([x['event_date'] for x in self.read().json()['events']],['2027-01-01','2027-02-01','2027-03-01'])
