"""Story-map XP is server bounded and isolated from CRM records."""
import copy
import unittest
from datetime import datetime,timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from app.rpg import travel,engine
from app.rpg.schemas import Character
import test_rpg as rpg_support

class TravelRulesTests(unittest.TestCase):
 def hero(self):return engine.new_character(Character(name='Travel Tester').model_dump())
 def test_defaults_do_not_mutate_old_careers_and_skip_does_not_reward(self):
  s=self.hero();old=copy.deepcopy(s);self.assertEqual(travel.state(s)['location'],'outside_tng');self.assertEqual(s,old)
  travel.skip(s,'tng_hq');self.assertEqual(s['xp'],0);self.assertEqual(s['story']['location'],'tng_hq');self.assertIsNone(s['story']['active'])
 def test_requires_real_elapsed_route_and_daily_limit_ignores_virtual_rest(self):
  s=self.hero();trip=travel.start(s,'tng_hq',1000)
  with self.assertRaises(ValueError):travel.arrive(s,'tng_hq',1000+trip['seconds']-1)
  with self.assertRaises(ValueError):travel.arrive(s,'redbrick',1100)
  self.assertEqual(travel.arrive(s,'tng_hq',1010),8)
  engine.rest(s);travel.skip(s,'redbrick');travel.start(s,'tng_hq',1100)
  self.assertEqual(travel.arrive(s,'tng_hq',1130),0);self.assertEqual(s['xp'],8)
  with self.assertRaises(ValueError):travel.arrive(s,'tng_hq',1140)
 def test_oklahoma_city_date_not_utc_or_virtual_day_controls_rewards(self):
  s=self.hero()
  def timestamp(hour):return datetime(2026,11,30,hour,0,tzinfo=timezone.utc).timestamp()
  travel.start(s,'tng_hq',timestamp(3));self.assertEqual(travel.arrive(s,'tng_hq',timestamp(3)+10),8)
  travel.skip(s,'redbrick');travel.start(s,'tng_hq',timestamp(4));self.assertEqual(travel.arrive(s,'tng_hq',timestamp(4)+30),0)
  travel.skip(s,'redbrick');travel.start(s,'tng_hq',timestamp(6));self.assertEqual(travel.arrive(s,'tng_hq',timestamp(6)+30),8)
 def test_expired_same_location_and_unknown_routes_are_rejected(self):
  s=self.hero()
  with self.assertRaises(ValueError):travel.start(s,'unknown',100)
  travel.start(s,'tng_hq',100)
  with self.assertRaises(ValueError):travel.arrive(s,'tng_hq',100+travel.MAX_TRIP_AGE+1)
  travel.skip(s,'tng_hq')
  with self.assertRaises(ValueError):travel.start(s,'tng_hq',200)

class TravelApiTests(unittest.TestCase):
 setUp=rpg_support.RPGApiTests.setUp
 tearDown=rpg_support.RPGApiTests.tearDown
 headers=rpg_support.RPGApiTests.headers
 register=rpg_support.RPGApiTests.register
 character=rpg_support.RPGApiTests.character
 command=rpg_support.RPGApiTests.command
 def timed(self,now,h,s,kind,choice):
  with patch('app.rpg.routes.time',SimpleNamespace(time=lambda:now)):return self.command(h,s,kind,choice)
 def test_persistent_route_early_completion_idempotent_reward_and_skip(self):
  h=self.register();s=self.character(h);self.assertEqual(s['fighter']['story']['location'],'outside_tng')
  r,_=self.timed(1000,h,s,'travel_start','tng_hq');self.assertEqual(r.status_code,200,r.text);s=r.json()
  r,_=self.timed(1001,h,s,'travel_arrive','tng_hq');self.assertEqual(r.status_code,422)
  saved=self.client.get('/api/rpg/me',headers=h).json();self.assertEqual(saved['fighter']['version'],s['fighter']['version']);self.assertIsNotNone(saved['fighter']['story']['active'])
  r,body=self.timed(1020,h,s,'travel_arrive','tng_hq');self.assertEqual(r.status_code,200,r.text);s=r.json();self.assertEqual(s['fighter']['xp'],8)
  r=self.client.post('/api/rpg/commands/travel_arrive',headers=h,json=body);self.assertEqual(r.status_code,200);self.assertEqual(r.json()['fighter']['xp'],8)
  r,_=self.command(h,s,'travel_skip','redbrick');self.assertEqual(r.status_code,200);s=r.json();self.assertEqual(s['result']['travel_xp'],0);self.assertEqual(s['fighter']['xp'],8)
  r,_=self.timed(1100,h,s,'travel_start','tng_hq');s=r.json();r,_=self.timed(1130,h,s,'travel_arrive','tng_hq');self.assertEqual(r.json()['result']['travel_xp'],0)
 def test_bad_routes_payloads_and_active_bout_do_not_grant_xp(self):
  h=self.register();s=self.character(h)
  for kind,choice in [('travel_start','fake_gym'),('travel_arrive','tng_hq'),('travel_skip','fake_gym')]:
   r,_=self.command(h,s,kind,choice);self.assertEqual(r.status_code,422,r.text)
  r,_=self.command(h,s,'travel_start','tng_hq',xp=99999);self.assertEqual(r.status_code,422)
  r,_=self.command(h,s,'fight','npc_1');self.assertEqual(r.status_code,200);s=r.json()
  r,_=self.command(h,s,'travel_skip','tng_hq');self.assertEqual(r.status_code,409);self.assertEqual(self.client.get('/api/rpg/me',headers=h).json()['fighter']['xp'],0)
 def test_simultaneous_arrivals_award_once(self):
  from concurrent.futures import ThreadPoolExecutor
  h=self.register();s=self.character(h);r,_=self.timed(1000,h,s,'travel_start','tng_hq');s=r.json()
  payload={'version':s['fighter']['version'],'choice':'tng_hq','request_id':str(uuid4())}
  def arrive():return self.client.post('/api/rpg/commands/travel_arrive',headers=h,json=payload)
  with patch('app.rpg.routes.time',SimpleNamespace(time=lambda:1020)),ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(lambda _:arrive(),range(2)))
  self.assertTrue(any(r.status_code==200 for r in responses));self.assertTrue(all(r.status_code in (200,409) for r in responses))
  self.assertEqual(self.client.get('/api/rpg/me',headers=h).json()['fighter']['xp'],8)
