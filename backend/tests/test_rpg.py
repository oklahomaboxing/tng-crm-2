"""Isolated game tests; no production DB, external providers, or operational player writes."""
import copy,unittest
from uuid import uuid4
from unittest.mock import patch
import test_stabilization as support
from app.rpg import engine as game,catalog as c
from app.rpg.schemas import Character
from app.rpg.models import Player,Fighter,Fight,World,RPG_TABLES
from app.models import Member,Sale,User

class RPGEngineTests(unittest.TestCase):
 def hero(self,**changes):return game.new_character(Character(name='Test Boxer',**changes).model_dump())
 def test_all_career_thresholds_and_caps(self):
  for level in range(1,101):self.assertEqual(game.level_for(game.xp_floor(level)),level)
  for lv,label in [(1,'Rookie'),(11,'Prospect'),(21,'Amateur Contender'),(31,'National Contender'),(41,'Elite Amateur'),(51,'Professional Prospect'),(61,'Professional Contender'),(71,'World Champion'),(81,'Boxing Legend'),(100,'Boxing Legend')]:self.assertEqual(game.career_band(lv),label)
  self.assertEqual(game.level_for(10**9),100)
 def test_styles_training_recovery_and_points(self):
  for style in c.STYLES:
   s=self.hero(style=style);self.assertEqual(len(s['attributes']),22);self.assertTrue(all(1<=v<=100 for v in s['attributes'].values()))
  s=self.hero();before=s['attributes']['cross'];game.train(s,'heavy_bag');self.assertEqual(s['attributes']['cross'],before+1);self.assertEqual(s['energy'],80)
  game.train(s,'heavy_bag');game.train(s,'heavy_bag')
  with self.assertRaises(ValueError):game.train(s,'heavy_bag')
  game.rest(s);self.assertEqual(s['day'],2);self.assertEqual(s['energy'],100);self.assertEqual(s['training_today'],0)
  game.award(s,400);self.assertGreater(s['points'],0)
 def test_bouts_are_finite_deterministic_and_redact_rng(self):
  for seed in range(12):
   a=self.hero();a['xp']=game.xp_floor(3);f=game.start_fight(a,c.OPPONENTS[seed%6],'amateur',c.EQUIPMENT,str(seed));other=copy.deepcopy(f)
   for t in range(24):
    if f['status']!='active':break
    action=['jab','cross','forward','lead_hook','block','counter'][t%6];game.turn(f,action);game.turn(other,action)
   self.assertEqual(f,other);self.assertEqual(f['status'],'completed');self.assertNotIn('seed',game.public_fight(f));self.assertIn(f['winner'],['player','opponent','draw'])
   game.settle(a,f,'test');self.assertEqual(sum(a['record'][k]for k in ['wins','losses','draws']),1);self.assertGreater(a['xp'],0)
 def test_rules_mode_gates_and_stamina(self):
  s=self.hero()
  with self.assertRaises(ValueError):game.start_fight(s,c.OPPONENTS[0],'pro',c.EQUIPMENT,'seed')
  f=game.start_fight(s,c.OPPONENTS[0],'amateur',c.EQUIPMENT,'seed');f['player']['stamina']=0;game.turn(f,'cross');self.assertGreaterEqual(f['player']['stamina'],0);self.assertEqual(f['rules']['rounds'],3)
 def test_migrations_create_only_rpg_tables_and_are_repeatable(self):
  import importlib.util
  from pathlib import Path
  from sqlalchemy import create_engine,inspect
  path=Path(__file__).resolve().parents[1]/'alembic/versions/e2f710c921ab_add_isolated_rpg.py';spec=importlib.util.spec_from_file_location('rpg_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
  db=create_engine('sqlite://')
  with db.begin()as connection,patch.object(module.op,'get_bind',return_value=connection):module.upgrade();module.upgrade();self.assertEqual(set(inspect(connection).get_table_names()),{t.name for t in RPG_TABLES})

class RPGApiTests(unittest.TestCase):
 setUp=support.StabilizationTests.setUp
 tearDown=support.StabilizationTests.tearDown
 headers=support.StabilizationTests.headers
 def register(self,handle='game_player'):
  r=self.client.post('/api/rpg/auth/register',json={'handle':handle,'password':'test-game-password-42','consent':True});self.assertEqual(r.status_code,201,r.text);return {'Authorization':'Bearer '+r.json()['token']}
 def character(self,h,listed=False):
  r=self.client.post('/api/rpg/character',headers=h,json={'name':'Fictional Boxer','listed':listed});self.assertEqual(r.status_code,201,r.text);return r.json()
 def command(self,h,state,kind,choice='',**extras):
  body={'version':state['fighter']['version'],'request_id':str(uuid4()),'choice':choice,**extras};r=self.client.post('/api/rpg/commands/'+kind,headers=h,json=body);return r,body
 def test_nonmember_full_persistent_loop_is_separate_and_owner_scoped(self):
  counts=[self.db.query(m).count()for m in [Member,Sale,User]];h=self.register();state=self.character(h)
  for _ in range(3):r,_=self.command(h,state,'train','heavy_bag');self.assertEqual(r.status_code,200,r.text);state=r.json()
  r,_=self.command(h,state,'mission','first_drill');self.assertEqual(r.status_code,200);state=r.json();r,_=self.command(h,state,'rest');state=r.json()
  r,_=self.command(h,state,'fight','npc_1');self.assertEqual(r.status_code,200,r.text);state=r.json()
  for t in range(24):
   if not state['fight']:break
   r,_=self.command(h,state,'turn',['jab','cross','block'][t%3]);self.assertEqual(r.status_code,200,r.text);state=r.json()
  self.assertIsNone(state['fight']);self.assertEqual(sum(state['fighter']['record'][k]for k in ['wins','losses','draws']),1)
  self.assertGreater(state['fighter']['xp'],0);self.assertEqual(self.client.get('/api/rpg/me',headers=h).json()['fighter']['record'],state['fighter']['record'])
  self.assertEqual(counts,[self.db.query(m).count()for m in [Member,Sale,User]])
  second=self.register('other_player');self.assertIsNone(self.client.get('/api/rpg/me',headers=second).json()['fighter']);self.assertEqual(self.client.get('/api/me',headers=h).status_code,401)
 def test_idempotency_and_stale_versions_stop_duplicate_rewards(self):
  h=self.register();state=self.character(h);r,body=self.command(h,state,'train','heavy_bag');self.assertEqual(r.status_code,200);xp=r.json()['fighter']['xp']
  repeat=self.client.post('/api/rpg/commands/train',headers=h,json=body);self.assertEqual(repeat.status_code,200);self.assertEqual(repeat.json()['fighter']['xp'],xp)
  self.assertEqual(self.client.post('/api/rpg/commands/train',headers=h,json={**body,'request_id':str(uuid4())}).status_code,409)
  self.assertEqual(self.client.post('/api/rpg/commands/train',headers=h,json={**body,'choice':'film'}).status_code,409)
 def test_economy_inventory_visibility_and_no_client_xp(self):
  h=self.register();s=self.character(h);r,_=self.command(h,s,'buy','legacy_gloves');self.assertEqual(r.status_code,422)
  r,_=self.command(h,s,'buy','redline_kit');self.assertEqual(r.status_code,200);s=r.json();self.assertEqual(s['fighter']['credits'],40)
  r,_=self.command(h,s,'equip','redline_kit');self.assertEqual(r.status_code,200);s=r.json();self.assertEqual(s['fighter']['equipped']['apparel'],'redline_kit')
  self.assertEqual(self.client.get('/api/rpg/rankings').json()['players'],[])
  r,_=self.command(h,s,'visibility','listed');self.assertEqual(r.status_code,200);s=r.json();self.assertTrue(s['fighter']['listed']);self.assertEqual(len(self.client.get('/api/rpg/rankings').json()['players']),1)
  r,_=self.command(h,s,'train','film',xp=99999);self.assertEqual(r.status_code,422)
 def test_auth_feature_flags_moderation_and_admin_policy(self):
  self.assertEqual(self.client.get('/api/rpg/me').status_code,401);self.assertEqual(self.client.get('/api/rpg-admin/overview',headers=self.headers('staff')).status_code,403)
  h=self.register();self.assertEqual(self.client.get('/api/rpg-admin/overview',headers=h).status_code,401)
  p=self.db.query(Player).first();self.assertEqual(self.client.put(f'/api/rpg-admin/players/{p.id}/status',headers=self.headers(),json={'active':False}).status_code,200);self.assertEqual(self.client.get('/api/rpg/me',headers=h).status_code,401)
  with patch.dict('os.environ',{'RPG_ENABLED':'0'}):self.assertEqual(self.client.get('/api/rpg/catalog').status_code,404)
  self.assertEqual(self.client.post('/api/rpg/auth/register',json={'handle':'tngos_1','password':'test-game-password-42','consent':True}).status_code,422)
 def test_admin_world_schema_version_and_independent_sso(self):
  r=self.client.get('/api/rpg-admin/overview',headers=self.headers());self.assertEqual(r.status_code,200,r.text);w=r.json()['world'];w['missions'][0]['credits']=45
  self.assertEqual(self.client.put('/api/rpg-admin/world',headers=self.headers(),json=w).status_code,200);self.assertEqual(self.client.put('/api/rpg-admin/world',headers=self.headers(),json=w).status_code,409)
  r=self.client.post('/api/rpg/auth/tngos',headers=self.headers(),json={'consent':True});self.assertEqual(r.status_code,200,r.text);h={'Authorization':'Bearer '+r.json()['token']};self.assertEqual(self.client.get('/api/rpg/me',headers=h).status_code,200);self.assertEqual(self.client.get('/api/me',headers=h).status_code,401)

 def test_game_export_deletion_and_session_revocation_leave_crm_intact(self):
  counts=[self.db.query(m).count()for m in [Member,Sale,User]];h=self.register();self.character(h,listed=True)
  r=self.client.get('/api/rpg/export',headers=h);self.assertEqual(r.status_code,200);self.assertTrue(r.json()['fictional_game_data']);self.assertNotIn('password_hash',r.text);self.assertNotIn('tng_user_id',r.text)
  self.assertEqual(self.client.request('DELETE','/api/rpg/account',headers=h,json={'confirmation':'wrong'}).status_code,422)
  self.assertEqual(self.client.request('DELETE','/api/rpg/account',headers=h,json={'confirmation':'DELETE MY RPG ACCOUNT'}).status_code,200)
  self.assertEqual(self.client.get('/api/rpg/me',headers=h).status_code,401);self.assertEqual(self.client.get('/api/rpg/rankings').json()['players'],[])
  self.assertEqual(counts,[self.db.query(m).count()for m in [Member,Sale,User]])
 def test_mission_rewards_and_bout_settlement_cannot_be_claimed_twice(self):
  h=self.register();s=self.character(h);r,_=self.command(h,s,'train','film');s=r.json();r,_=self.command(h,s,'mission','first_drill');s=r.json();xp=s['fighter']['xp']
  r,_=self.command(h,s,'mission','first_drill');self.assertEqual(r.status_code,422);self.assertEqual(self.client.get('/api/rpg/me',headers=h).json()['fighter']['xp'],xp)
  r,_=self.command(h,s,'fight','npc_1');s=r.json();self.assertNotIn('seed',s['fight']);r,body=self.command(h,s,'retire_bout');s=r.json();self.assertEqual(s['fighter']['record']['losses'],1)
  r=self.client.post('/api/rpg/commands/retire_bout',headers=h,json=body);self.assertEqual(r.status_code,200);self.assertEqual(r.json()['fighter']['record']['losses'],1)
  r,_=self.command(h,s,'turn','jab');self.assertEqual(r.status_code,422)

class RPGCombatEdgeTests(unittest.TestCase):
 def bout(self,mode='amateur'):
  s=game.new_character(Character(name='Edge Tester').model_dump());s['xp']=game.xp_floor(51 if mode=='pro'else 1);return game.start_fight(s,c.OPPONENTS[0],mode,c.EQUIPMENT,'edge')
 def test_guard_reduces_damage_and_knockout_paths_end_match(self):
  class Rng:
   def __init__(self):self.values=iter([0,.999])
   def random(self):return next(self.values)
   def uniform(self,a,b):return 1
  a=self.bout();b=copy.deepcopy(a);b['opponent']['guard']=True;game.attack(a,'player','cross','jab',Rng());game.attack(b,'player','cross','jab',Rng());self.assertLess(a['opponent']['hp'],b['opponent']['hp'])
  for downs,method in [(0,'KO'),(2,'TKO')]:
   f=self.bout();f['opponent']['hp']=1;f['opponent']['downs']=downs;game.attack(f,'player','cross','jab',Rng());self.assertEqual(f['status'],'completed');self.assertEqual(f['winner'],'player');self.assertEqual(f['method'],method)
 def test_professional_rounds_score_all_three_judges_without_amateur_stoppage_rule(self):
  f=self.bout('pro');self.assertEqual(f['rules']['rounds'],4);self.assertFalse(f['rules']['three_knockdown_tko'])
  with patch('app.rpg.engine.ai_action',return_value='block'):
   for _ in range(32):game.turn(f,'block')
  self.assertEqual(f['status'],'completed');self.assertEqual(f['method'],'Decision');self.assertTrue(all(len(card)==4 for card in f['judges']))

class RPGConcurrencyTests(unittest.TestCase):
 setUp=RPGApiTests.setUp
 tearDown=RPGApiTests.tearDown
 headers=RPGApiTests.headers
 register=RPGApiTests.register
 character=RPGApiTests.character
 def test_simultaneous_commands_do_not_duplicate_progress(self):
  from concurrent.futures import ThreadPoolExecutor
  h=self.register();state=self.character(h);version=state['fighter']['version']
  payload={'version':version,'request_id':str(uuid4()),'choice':'heavy_bag'}
  def submit(_):return self.client.post('/api/rpg/commands/train',headers=h,json=payload)
  with ThreadPoolExecutor(max_workers=2)as pool:responses=list(pool.map(submit,range(2)))
  self.assertTrue(any(r.status_code==200 for r in responses));self.assertTrue(all(r.status_code in(200,409)for r in responses),[r.text for r in responses])
  saved=self.client.get('/api/rpg/me',headers=h).json()['fighter'];self.assertEqual(saved['training_count'],1);self.assertEqual(saved['energy'],80);self.assertEqual(saved['version'],version+1)
