"""Separate game identities, opaque auth tokens and versioned/atomic game commands."""
import copy,hashlib,hmac,os,secrets,time
from datetime import datetime,timedelta
from uuid import uuid4
from fastapi import APIRouter,Depends,Header,HTTPException,Request,Response
from sqlalchemy import func,update,delete
from sqlalchemy.exc import IntegrityError
from app.database import get_db
from app.core.dependencies import current_user
from app.core.permissions import require_admin
from .models import Player,Login,Fighter,Fight,Action,World,Audit,Rate
from . import catalog as c,engine as game,travel
from .unity_training import training_manifest
from .schemas import Credentials,Character,Command,WorldBody,StatusBody,CONSENT_VERSION,LinkConsent,DeleteAccount

def enabled():
    if os.getenv('RPG_ENABLED','1').lower()in('0','false','off'):raise HTTPException(404,'RPG is currently offline')
router=APIRouter(prefix='/api/rpg',tags=['TNG RPG · fictional game'],dependencies=[Depends(enabled)])
admin_router=APIRouter(prefix='/api/rpg-admin',tags=['RPG administrative game control'])
def sha(value):return hashlib.sha256(value.encode()).hexdigest()
def audit(db,action,player_id=None,actor='player',detail=''):db.add(Audit(player_id=player_id,actor=actor,action=action,detail=detail[:250]))
def hash_password(password):
    salt=secrets.token_hex(16);key=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex();return salt+':'+key
DUMMY_HASH=hash_password('not-a-real-player-password')
def verify(password,stored):
    try:salt,key=stored.split(':');return hmac.compare_digest(hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex(),key)
    except(ValueError,TypeError):return False

def rate(db,key,limit):
    key=sha('rpg:'+key);now=datetime.utcnow();since=now-timedelta(minutes=1)
    # UPSERT establishes a row; following UPDATE takes a per-key write lock on both databases.
    dialect=db.get_bind().dialect.name
    if dialect=='postgresql':
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    db.execute(insert(Rate).values(key=key,count=0,started=now).on_conflict_do_nothing(index_elements=['key']))
    db.execute(update(Rate).where(Rate.key==key).values(count=Rate.count+1))
    row=db.query(Rate).filter_by(key=key).populate_existing().one()
    if row.started<since:row.count=1;row.started=now
    blocked=row.count>limit;db.commit()
    if blocked:raise HTTPException(429,'Game request limit reached. Please wait one minute.')

def player(authorization:str=Header(default=''),db=Depends(get_db)):
    token=authorization.removeprefix('Bearer ')
    if not token.startswith('rpg_'):raise HTTPException(401,'Sign in to your separate RPG account')
    session=db.get(Login,sha(token))
    if not session or session.expires<=datetime.utcnow():raise HTTPException(401,'RPG session expired. Sign in again.')
    p=db.get(Player,session.player_id)
    if not p or not p.active:raise HTTPException(403,'This game account is suspended')
    return p

def admin(user=Depends(current_user)):
    require_admin(user);return user

def world(db):
    row=db.get(World,1)
    if not row:
        dialect=db.get_bind().dialect.name
        if dialect=='postgresql':
            from sqlalchemy.dialects.postgresql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert
        db.execute(insert(World).values(id=1,data=copy.deepcopy(c.DEFAULT_WORLD),version=1).on_conflict_do_nothing(index_elements=['id']));db.flush();row=db.get(World,1)
    return row

def login_response(db,p):
    token='rpg_'+secrets.token_urlsafe(32);db.add(Login(digest=sha(token),player_id=p.id,expires=datetime.utcnow()+timedelta(days=7)));audit(db,'sign_in',p.id);db.commit();return {'token':token,'expires_days':7,'scope':'rpg_only','handle':p.handle}

@router.get('/catalog')
def catalog(response:Response,db=Depends(get_db)):
    response.headers['Cache-Control']='no-store';w=world(db);db.commit()
    return {'title':'TNG RPG: Earned Not Given','version':'0.1.0','consent_version':CONSENT_VERSION,'styles':c.STYLES,'attributes':c.ATTRIBUTES,'gyms':c.GYMS,'training':c.TRAININGS,'weights':c.WEIGHTS,'appearance':c.APPEARANCE,'actions':game.ACTIONS,'rules':game.RULES,**w.data,'features':{'public_registration':os.getenv('RPG_REGISTRATION_ENABLED','1').lower()not in('0','false','off'),'multiplayer':False,'real_world_rewards':False,'business_mode':False,'three_d':False},'story':travel.config(),'unity_training':training_manifest()}
@router.post('/auth/register',status_code=201)
def register(body:Credentials,request:Request,db=Depends(get_db)):
    if os.getenv('RPG_REGISTRATION_ENABLED','1').lower()in('0','false','off'):raise HTTPException(403,'New RPG registration is paused')
    rate(db,'register:'+request.client.host,5)
    if body.handle.lower().startswith('tngos_'):raise HTTPException(422,'That handle prefix is reserved for TNGOS sign-in')
    if not body.consent:raise HTTPException(422,'Accept fictional-game privacy and play terms first')
    p=Player(id=str(uuid4()),handle=body.handle.lower(),password_hash=hash_password(body.password),consent_version=CONSENT_VERSION);db.add(p)
    try:db.flush()
    except IntegrityError:db.rollback();raise HTTPException(409,'Handle unavailable. Choose another or sign in.')
    audit(db,'account_created',p.id);return login_response(db,p)
@router.post('/auth/login')
def login(body:Credentials,request:Request,db=Depends(get_db)):
    rate(db,'login:'+request.client.host,12);p=db.query(Player).filter_by(handle=body.handle.lower()).first()
    valid=verify(body.password,p.password_hash if p and p.password_hash else DUMMY_HASH)
    if not valid or not p or not p.password_hash:raise HTTPException(401,'Invalid game handle or password')
    if not p.active:raise HTTPException(403,'This game account is suspended')
    return login_response(db,p)
@router.post('/auth/tngos')
def tngos_login(body:LinkConsent,request:Request,user=Depends(current_user),db=Depends(get_db)):
    if user.role not in('admin','staff'):raise HTTPException(403,'Use a separate public RPG account for this MVP')
    rate(db,'sso:'+str(user.id),8);p=db.query(Player).filter_by(tng_user_id=user.id).first()
    if not p:
        p=Player(id=str(uuid4()),handle='tngos_'+str(user.id),password_hash='',tng_user_id=user.id,consent_version=CONSENT_VERSION);db.add(p)
        try:db.flush()
        except IntegrityError:db.rollback();raise HTTPException(409,'Account changed; retry once')
    if not p.active:raise HTTPException(403,'This game account is suspended')
    return login_response(db,p)
@router.post('/auth/logout')
def logout(authorization:str=Header(default=''),p=Depends(player),db=Depends(get_db)):
    db.execute(delete(Login).where(Login.digest==sha(authorization.removeprefix('Bearer '))));audit(db,'sign_out',p.id);db.commit();return {'signed_out':True}

def snapshot(db,p,result=None):
    hero=db.query(Fighter).filter_by(player_id=p.id).first()
    if not hero:return {'handle':p.handle,'fighter':None,'result':result}
    s=copy.deepcopy(hero.state);s['story']=travel.state(s);level=game.level_for(s['xp']);f=db.get(Fight,hero.active_fight)if hero.active_fight else None
    missions=[{**m,'progress':game.mission_progress(s,m),'claimed':m['id']in s['missions_claimed']}for m in world(db).data['missions']]
    return {'handle':p.handle,'fighter':{'id':hero.id,'version':hero.version,'listed':hero.listed,**s,'level':level,'career_band':game.career_band(level),'level_floor':game.xp_floor(level),'next_level_xp':game.xp_floor(level+1)if level<100 else s['xp'],'effective_attributes':game.effective(s,world(db).data['equipment']),'missions':missions},'fight':game.public_fight(f.state)if f else None,'result':result}
@router.get('/me')
def me(response:Response,p=Depends(player),db=Depends(get_db)):
    response.headers['Cache-Control']='private, no-store';data=snapshot(db,p);db.commit();return data
@router.post('/character',status_code=201)
def character(body:Character,p=Depends(player),db=Depends(get_db)):
    if db.query(Fighter).filter_by(player_id=p.id).first():raise HTTPException(409,'This account already has a fighter')
    state=game.new_character(body.model_dump());hero=Fighter(id=str(uuid4()),player_id=p.id,name=body.name,listed=body.listed,state=state);db.add(hero)
    try:db.flush()
    except IntegrityError:db.rollback();raise HTTPException(409,'Fighter already created. Refresh your career.')
    audit(db,'character_created',p.id);result=snapshot(db,p);db.commit();return result

@router.post('/commands/{kind}')
def command(kind:str,body:Command,p=Depends(player),db=Depends(get_db)):
    rate(db,'play:'+p.id,120)
    allowed={'train','rest','attribute','buy','equip','mission','fight','turn','retire_bout','visibility','travel_start','travel_arrive','travel_skip'}
    if kind not in allowed:raise HTTPException(404,'Unknown game command')
    fingerprint=sha(kind+':'+body.model_dump_json());old=db.query(Action).filter_by(player_id=p.id,request_key=str(body.request_id)).first()
    if old:
        if old.fingerprint!=fingerprint:raise HTTPException(409,'Request key already used for a different game action')
        return snapshot(db,p,{**old.result,'replayed':True})
    updated=db.execute(update(Fighter).where(Fighter.player_id==p.id,Fighter.version==body.version).values(version=Fighter.version+1))
    if updated.rowcount!=1:db.rollback();raise HTTPException(409,'Career changed. Refresh before taking another action.')
    hero=db.query(Fighter).filter_by(player_id=p.id).populate_existing().one();s=copy.deepcopy(hero.state);w=world(db).data;result={'kind':kind,'notice':''}
    if hero.active_fight and kind not in('turn','retire_bout'):raise HTTPException(409,'Finish your active bout before changing your career')
    try:
        if kind=='travel_start':
            trip=travel.start(s,body.choice,time.time());result['notice']='Route started. Run to '+travel.POINTS[body.choice]['name']+'.';result['travel_seconds']=trip['seconds']
        elif kind=='travel_arrive':
            xp=travel.arrive(s,body.choice,time.time());result.update(notice=f'Arrived at {travel.POINTS[body.choice]["name"]} · +{xp} travel XP.' if xp else 'Arrived. This gym’s travel XP was already earned today.',travel_xp=xp)
        elif kind=='travel_skip':
            travel.skip(s,body.choice);result.update(notice='Entered '+travel.POINTS[body.choice]['name']+' · skipped travel, no XP.',travel_xp=0)
        elif kind=='train':t=game.train(s,body.choice,w['balance']['training_xp_multiplier']);result['notice']=t['name']+' complete. Recover between virtual sessions.'
        elif kind=='rest':game.rest(s);result['notice']='Virtual rest day complete. Energy restored.'
        elif kind=='attribute':
            if body.choice not in c.ALL_ATTRIBUTES or s['points']<1 or s['attributes'][body.choice]>=100:raise ValueError('No available point or invalid attribute')
            s['points']-=1;s['attributes'][body.choice]+=1;result['notice']='Attribute improved.'
        elif kind in('buy','equip'):
            item=next((i for i in w['equipment']if i['id']==body.choice),None)
            if not item:raise ValueError('Equipment is unavailable')
            if kind=='buy':
                if item['id']in s['inventory']:raise ValueError('Already owned')
                if s['credits']<item['cost']or game.level_for(s['xp'])<item['level']:raise ValueError('Earn the required credits and career level first')
                s['credits']-=item['cost'];s['inventory'].append(item['id']);result['notice']='Equipment added to your locker. Virtual credits only.'
            else:
                if item['id']not in s['inventory']:raise ValueError('Own this item before equipping it')
                s['equipped'][item['slot']]=item['id'];result['notice']='Equipment equipped.'
        elif kind=='mission':
            mission=next((m for m in w['missions']if m['id']==body.choice),None)
            if not mission or mission['id']in s['missions_claimed']or game.mission_progress(s,mission)<mission['target']:raise ValueError('Mission incomplete or already claimed')
            s['missions_claimed'].append(mission['id']);game.award(s,mission['xp'],mission['credits']);result['notice']='Mission claimed: '+mission['name']
        elif kind=='visibility':
            if body.choice not in('private','listed'):raise ValueError('Choose private or listed')
            hero.listed=body.choice=='listed';result['notice']='Fictional fighter '+('listed in public game rankings.'if hero.listed else'removed from public game rankings.')
        elif kind=='fight':
            npc=next((n for n in w['opponents']if n['id']==body.choice),None)
            if not npc:raise ValueError('Choose a fictional opponent')
            data=game.start_fight(s,npc,body.mode,w['equipment'],secrets.token_hex(24));fid=str(uuid4());db.add(Fight(id=fid,player_id=p.id,state=data));hero.active_fight=fid;result['notice']='Answer the bell. This bout is turn-based; take your time.'
        elif kind in('turn','retire_bout'):
            f=db.get(Fight,hero.active_fight)if hero.active_fight else None
            if not f or f.player_id!=p.id or f.status!='active':raise ValueError('No active bout')
            data=copy.deepcopy(f.state)
            if kind=='retire_bout':game.finish(data,'opponent','Corner retirement')
            else:game.turn(data,body.choice)
            f.state=data
            if data['status']=='completed':
                f.status='completed';entry=game.settle(s,data,f.id);hero.active_fight=None;result.update(notice=f'Bout complete · {entry["result"]} · +{entry["xp"]} XP / +{entry["credits"]} virtual credits.',completed_fight=game.public_fight(data))
    except ValueError as exc:raise HTTPException(422,str(exc))
    hero.state=s;db.add(Action(player_id=p.id,request_key=str(body.request_id),fingerprint=fingerprint,result=result));audit(db,'command_'+kind,p.id,detail=body.choice);db.flush();response=snapshot(db,p,result);db.commit();return response

@router.get('/export')
def export_game(response:Response,p=Depends(player),db=Depends(get_db)):
    response.headers['Cache-Control']='private, no-store'
    result={'application':'TNG RPG: Earned Not Given','schema_version':1,'fictional_game_data':True,'credits_have_no_cash_value':True,'career':snapshot(db,p)}
    audit(db,'game_exported',p.id);db.commit();return result
@router.delete('/account')
def delete_game(body:DeleteAccount,p=Depends(player),db=Depends(get_db)):
    pid=p.id
    for model in [Login,Action,Fight,Fighter]:db.query(model).filter_by(player_id=pid).delete(synchronize_session=False)
    db.delete(p);audit(db,'game_account_deleted',pid);db.commit();return {'deleted':True,'scope':'RPG account and game progress only'}

@router.get('/rankings')
def rankings(db=Depends(get_db)):
    rows=db.query(Fighter).join(Player,Player.id==Fighter.player_id).filter(Fighter.listed==True,Player.active==True).order_by(Fighter.state['xp'].as_integer().desc(),Fighter.id).limit(50).all()
    result=[{'name':f.name,'level':game.level_for(f.state['xp']),'xp':f.state['xp'],'record':f.state['record'],'style':f.state['style']}for f in rows]
    return {'scope':'Opt-in fictional player rankings only. NPC district standings are separate.','players':sorted(result,key=lambda r:(r['xp'],r['record']['wins']),reverse=True)[:50]}

@admin_router.get('/overview')
def admin_overview(user=Depends(admin),db=Depends(get_db)):
    w=world(db);db.commit()
    return {'enabled':os.getenv('RPG_ENABLED','1').lower()not in('0','false','off'),'players':db.query(Player).count(),'fighters':db.query(Fighter).count(),'completed_fights':db.query(Fight).filter_by(status='completed').count(),'active_fights':db.query(Fight).filter_by(status='active').count(),'world':{'version':w.version,**w.data},'features':{'real_world_rewards':False,'multiplayer':False,'business_simulation':False}}
@admin_router.get('/players')
def admin_players(user=Depends(admin),db=Depends(get_db)):
    return [{'id':p.id,'handle':p.handle,'active':p.active,'created_at':p.created_at.isoformat()}for p in db.query(Player).order_by(Player.created_at.desc()).limit(100)]
@admin_router.put('/players/{pid}/status')
def moderation(pid:str,body:StatusBody,user=Depends(admin),db=Depends(get_db)):
    p=db.get(Player,pid)
    if not p:raise HTTPException(404,'Game account not found')
    p.active=body.active
    if not body.active:db.execute(delete(Login).where(Login.player_id==pid))
    audit(db,'account_activated'if body.active else'account_suspended',pid,actor='tng_admin:'+str(user.id));db.commit();return {'saved':True,'active':p.active}
@admin_router.put('/world')
def admin_world(body:WorldBody,user=Depends(admin),db=Depends(get_db)):
    world(db);updated=db.execute(update(World).where(World.id==1,World.version==body.version).values(version=World.version+1,data=body.model_dump(exclude={'version'})))
    if updated.rowcount!=1:db.rollback();raise HTTPException(409,'Game content changed. Refresh before saving.')
    audit(db,'world_updated',actor='tng_admin:'+str(user.id));db.commit();return {'saved':True,'version':body.version+1}
@admin_router.get('/activity')
def admin_activity(user=Depends(admin),db=Depends(get_db)):
    return [{'id':r.id,'action':r.action,'actor':r.actor,'player_id':r.player_id,'detail':r.detail,'created_at':r.created_at.isoformat()}for r in db.query(Audit).order_by(Audit.id.desc()).limit(100)]
