from typing import Literal
from uuid import UUID
from pydantic import BaseModel,Field,ConfigDict,model_validator
from .catalog import STYLES,ALL_ATTRIBUTES,WEIGHTS,GYMS,APPEARANCE
CONSENT_VERSION='rpg-fictional-play-v1'
class Credentials(BaseModel):
    model_config=ConfigDict(extra='forbid')
    handle:str=Field(pattern=r'^[A-Za-z0-9_]{3,24}$')
    password:str=Field(min_length=12,max_length=128)
    consent:bool=False
class Character(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=2,max_length=60)
    nickname:str=Field(default='',max_length=40)
    hometown:str=Field(default='Oklahoma City',max_length=60)
    nationality:str=Field(default='USA',max_length=40)
    height_cm:int=Field(default=175,ge=145,le=220)
    weight_class:str='Lightweight'
    stance:Literal['orthodox','southpaw']='orthodox'
    style:str='boxer_puncher'
    gym:str='tng_hq'
    objective:Literal['fundamentals','district_title','amateur_legacy','future_gym_owner']='fundamentals'
    skin:str='#aa7455'
    hair:str='crop'
    kit:str='#c91e3b'
    listed:bool=False
    @model_validator(mode='after')
    def validate_choices(self):
        self.name=self.name.strip()
        if len(self.name)<2 or self.style not in STYLES or self.weight_class not in WEIGHTS or self.gym not in {g['id']for g in GYMS}:raise ValueError('Choose valid character options')
        if self.skin not in APPEARANCE['skin']or self.hair not in APPEARANCE['hair']or self.kit not in APPEARANCE['kits']:raise ValueError('Choose an available appearance')
        return self
class Command(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1)
    request_id:UUID
    choice:str=Field(default='',max_length=80)
    mode:Literal['amateur','pro']='amateur'
class Mission(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(pattern=r'^[a-z0-9_]{2,40}$')
    name:str=Field(min_length=2,max_length=80)
    description:str=Field(max_length=300)
    metric:Literal['training','bouts','wins','level','inventory']
    target:int=Field(ge=1,le=1000)
    xp:int=Field(ge=0,le=500)
    credits:int=Field(ge=0,le=500)
class Equipment(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(pattern=r'^[a-z0-9_]{2,40}$')
    name:str=Field(min_length=2,max_length=80)
    slot:Literal['gloves','shoes','apparel']
    cost:int=Field(ge=0,le=5000)
    level:int=Field(ge=1,le=100)
    color:str=Field(pattern=r'^#[0-9a-fA-F]{6}$')
    bonuses:dict[str,int]=Field(default_factory=dict)
    @model_validator(mode='after')
    def bounded_bonuses(self):
        if len(self.bonuses)>2 or any(k not in ALL_ATTRIBUTES or not 0<=v<=3 for k,v in self.bonuses.items()):raise ValueError('At most two game attributes, each bonus 0–3')
        return self
class Opponent(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(pattern=r'^[a-z0-9_]{2,40}$')
    name:str=Field(min_length=2,max_length=60)
    nickname:str=Field(max_length=40)
    style:str
    level:int=Field(ge=1,le=100)
    wins:int=Field(ge=0,le=500)
    losses:int=Field(ge=0,le=500)
    personality:str=Field(max_length=160)
    @model_validator(mode='after')
    def valid_style(self):
        if self.style not in STYLES:raise ValueError('Unknown fighting style')
        return self
class Balance(BaseModel):
    model_config=ConfigDict(extra='forbid')
    training_xp_multiplier:float=Field(default=1,ge=.5,le=2)
class WorldBody(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1)
    balance:Balance
    missions:list[Mission]=Field(min_length=1,max_length=40)
    equipment:list[Equipment]=Field(min_length=3,max_length=50)
    opponents:list[Opponent]=Field(min_length=1,max_length=40)
    season:str=Field(min_length=2,max_length=80)
    @model_validator(mode='after')
    def unique_content(self):
        for items in [self.missions,self.equipment,self.opponents]:
            if len({i.id for i in items})!=len(items):raise ValueError('Content IDs must be unique within each list')
        required={'starter_gloves','starter_shoes','starter_kit'}
        if not required<={i.id for i in self.equipment}:raise ValueError('Keep all three starter equipment items')
        return self
class StatusBody(BaseModel):active:bool

class LinkConsent(BaseModel):
    consent:Literal[True]
class DeleteAccount(BaseModel):
    confirmation:Literal['DELETE MY RPG ACCOUNT']
