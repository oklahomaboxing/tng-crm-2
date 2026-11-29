from datetime import datetime
from sqlalchemy import Column,String,Integer,Boolean,DateTime,JSON,ForeignKey,UniqueConstraint
from app.database import Base

class Player(Base):
    __tablename__='rpg_players'
    id=Column(String(36),primary_key=True)
    handle=Column(String(24),unique=True,nullable=False)
    password_hash=Column(String(240),nullable=False,default='')
    tng_user_id=Column(Integer,unique=True,nullable=True) # optional SSO pointer; never joins/edits membership
    active=Column(Boolean,nullable=False,default=True)
    consent_version=Column(String(40),nullable=False)
    created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
class Login(Base):
    __tablename__='rpg_logins'
    digest=Column(String(64),primary_key=True)
    player_id=Column(String(36),ForeignKey('rpg_players.id'),nullable=False,index=True)
    expires=Column(DateTime,nullable=False)
class Fighter(Base):
    __tablename__='rpg_fighters'
    id=Column(String(36),primary_key=True)
    player_id=Column(String(36),ForeignKey('rpg_players.id'),nullable=False,unique=True)
    name=Column(String(60),nullable=False)
    listed=Column(Boolean,default=False,nullable=False)
    state=Column(JSON,nullable=False)
    active_fight=Column(String(36),nullable=True)
    version=Column(Integer,default=1,nullable=False)
class Fight(Base):
    __tablename__='rpg_fights'
    id=Column(String(36),primary_key=True)
    player_id=Column(String(36),ForeignKey('rpg_players.id'),nullable=False,index=True)
    state=Column(JSON,nullable=False)
    status=Column(String(20),default='active',nullable=False)
    created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
class Action(Base):
    __tablename__='rpg_actions'
    __table_args__=(UniqueConstraint('player_id','request_key',name='uq_rpg_player_request'),)
    id=Column(Integer,primary_key=True)
    player_id=Column(String(36),ForeignKey('rpg_players.id'),nullable=False,index=True)
    request_key=Column(String(36),nullable=False)
    fingerprint=Column(String(64),nullable=False)
    result=Column(JSON,nullable=False)
    created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
class World(Base):
    __tablename__='rpg_world'
    id=Column(Integer,primary_key=True)
    data=Column(JSON,nullable=False)
    version=Column(Integer,default=1,nullable=False)
class Audit(Base):
    __tablename__='rpg_audit'
    id=Column(Integer,primary_key=True)
    player_id=Column(String(36),nullable=True,index=True)
    actor=Column(String(60),nullable=False)
    action=Column(String(80),nullable=False)
    detail=Column(String(250),nullable=False,default='')
    created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
class Rate(Base):
    __tablename__='rpg_rate_limits'
    key=Column(String(64),primary_key=True)
    count=Column(Integer,nullable=False)
    started=Column(DateTime,nullable=False)
RPG_TABLES=[Player.__table__,Login.__table__,Fighter.__table__,Fight.__table__,Action.__table__,World.__table__,Audit.__table__,Rate.__table__]
