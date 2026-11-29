"""Fictional OKC map travel; RPG XP only, never physical exercise verification."""
import copy,math
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from .engine import award

POINTS={'outside_tng':{'name':'Outside TNG Boxing','x':340,'y':345},
        'tng_hq':{'name':'TNG Boxing HQ','x':430,'y':268},
        'eastline':{'name':'Eastline Boxing Lab','x':740,'y':110},
        'redbrick':{'name':'Redbrick Fight Club','x':280,'y':375}}
GYM_IDS=set(POINTS)-{'outside_tng'}
RUN_XP=8
MAX_TRIP_AGE=1800

def initial():
    return {'location':'outside_tng','chapter':'The first bell','active':None,'reward_day':'','rewarded_gyms':[],'runs_completed':0}

def state(s):
    return copy.deepcopy(s.get('story') or initial())

def config():
    return {'spawn':'outside_tng','points':POINTS,'run_xp':RUN_XP,'reward_limit':'Once per gym per Oklahoma City calendar day','fictional_map':True,'max_trip_age_seconds':MAX_TRIP_AGE}

def seconds_between(source,destination):
    a,b=POINTS[source],POINTS[destination]
    return max(8,math.ceil((abs(a['x']-b['x'])+abs(a['y']-b['y']))/25))

def start(s,destination,now):
    if destination not in GYM_IDS:raise ValueError('Choose a gym on the story map')
    story=state(s)
    if story['location']==destination:raise ValueError('You are already at this gym. Enter it or choose another destination.')
    source=story['location']
    story['active']={'destination':destination,'source':source,'started_at':now,'seconds':seconds_between(source,destination)}
    s['story']=story
    return story['active']

def arrive(s,destination,now):
    story=state(s);trip=story['active']
    if not trip or destination!=trip['destination']:raise ValueError('Start this gym run from the story map first')
    elapsed=now-trip['started_at']
    if elapsed<trip['seconds']:raise ValueError('Your gym run is not complete yet. Keep following the route.')
    if elapsed>MAX_TRIP_AGE:raise ValueError('This run has expired. Start a new route or skip to the gym.')
    day=datetime.fromtimestamp(now,timezone.utc).astimezone(ZoneInfo('America/Chicago')).date().isoformat()
    if story['reward_day']!=day:story['reward_day']=day;story['rewarded_gyms']=[]
    xp=0
    if destination not in story['rewarded_gyms']:
        xp=RUN_XP;story['rewarded_gyms'].append(destination);award(s,xp)
    story['location']=destination;story['active']=None;story['runs_completed']+=1;s['story']=story
    return xp

def skip(s,destination):
    if destination not in GYM_IDS:raise ValueError('Choose a known gym')
    story=state(s);story['location']=destination;story['active']=None;s['story']=story
