"""Pure server-authoritative fictional career and turn-based combat rules."""
import copy,hashlib,random
from .catalog import ALL_ATTRIBUTES,STYLES,CAREER_BANDS,TRAININGS
RULES={'amateur':{'label':'District amateur rules','rounds':3,'seconds':120,'turns_per_round':6,'damage_scale':.78,'three_knockdown_tko':True},'pro':{'label':'Fictional professional rules','rounds':4,'seconds':180,'turns_per_round':8,'damage_scale':1.,'three_knockdown_tko':False}}
PUNCHES={'jab':(5,6,'jab',(2,3)),'cross':(8,9,'cross',(2,)),'lead_hook':(9,11,'hook',(1,)),'rear_hook':(10,12,'hook',(1,)),'uppercut':(10,12,'uppercut',(1,)),'body':(8,8,'hook',(1,2)),'counter':(7,10,'counterpunching',(2,))}
ACTIONS=list(PUNCHES)+['block','slip','forward','backward','circle']
def clamp(n,lo=1,hi=100):return max(lo,min(hi,n))
def xp_floor(level):return 100*(level-1)+25*(level-1)**2
def level_for(xp):
    return next((level-1 for level in range(2,101)if xp<xp_floor(level)),100)
def career_band(level):return next(label for limit,label in CAREER_BANDS if level<=limit)
def award(s,xp=0,credits=0):
    before=level_for(s['xp']);s['xp']+=int(xp);s['credits']+=int(credits);after=level_for(s['xp']);s['points']+=(after-before)*3
    return after-before

def new_character(body):
    s={**body,'xp':0,'credits':160,'points':0,'energy':100,'fatigue':0,'day':1,'record':{'wins':0,'losses':0,'draws':0,'kos':0},'training_count':0,'training_today':0,'missions_claimed':[],
       'attributes':{k:40 for k in ALL_ATTRIBUTES},'inventory':['starter_gloves','starter_shoes','starter_kit'],'equipped':{'gloves':'starter_gloves','shoes':'starter_shoes','apparel':'starter_kit'},'history':[],'rivals':{}}
    for k,v in STYLES[body['style']]['bonuses'].items():s['attributes'][k]=clamp(s['attributes'][k]+v)
    s.pop('listed',None)
    return s

def effective(s,equipment):
    attrs=dict(s['attributes']);catalog={i['id']:i for i in equipment}
    for item_id in s['equipped'].values():
        for key,value in catalog.get(item_id,{}).get('bonuses',{}).items():attrs[key]=clamp(attrs[key]+value)
    return attrs

def train(s,training_id,multiplier=1):
    t=next((t for t in TRAININGS if t['id']==training_id),None)
    if not t:raise ValueError('Choose a known training activity')
    if s['energy']<t['cost'] or s['fatigue']>=75 or s['training_today']>=3:raise ValueError('Take a virtual rest day before more training')
    s['energy']-=t['cost'];s['fatigue']=min(100,s['fatigue']+16);s['training_today']+=1;s['training_count']+=1
    for attr in t['attrs']:s['attributes'][attr]=clamp(s['attributes'][attr]+1)
    s['attributes']['discipline']=clamp(s['attributes']['discipline']+1)
    award(s,round(t['xp']*multiplier*(.9+s['attributes']['discipline']/400)))
    return t

def rest(s):s['day']+=1;s['energy']=100;s['fatigue']=max(0,s['fatigue']-60);s['training_today']=0

def mission_progress(s,m):
    values={'training':s['training_count'],'bouts':sum(s['record'][k]for k in ['wins','losses','draws']),'wins':s['record']['wins'],'level':level_for(s['xp']),'inventory':len(s['inventory'])}
    return values[m['metric']]

def npc_attributes(npc):
    attrs={k:min(91,30+npc['level']) for k in ALL_ATTRIBUTES}
    for k,v in STYLES[npc['style']]['bonuses'].items():attrs[k]=clamp(attrs[k]+v)
    return attrs

def combatant(name,style,attrs,energy=100):
    hp=82+attrs['durability']*.45+attrs['strength']*.1+attrs['determination']*.15
    return {'name':name,'style':style,'attrs':attrs,'hp':round(hp,1),'max_hp':round(hp,1),'stamina':clamp(energy,35,100),'downs':0,'round_downs':0,'round_damage':0.,'landed':0,'thrown':0,'guard':False,'evade':False,'angle':0,'last_action':'block'}

def start_fight(s,npc,mode,equipment,seed):
    if mode not in RULES:raise ValueError('Unsupported game rules')
    if mode=='pro' and level_for(s['xp'])<51:raise ValueError('Professional bouts unlock at level 51')
    if npc['level']>level_for(s['xp'])+5:raise ValueError('Build your career before challenging this opponent')
    if s['energy']<35 or s['fatigue']>=75:raise ValueError('Recover before starting a bout')
    fight={'seed':seed,'npc_id':npc['id'],'npc_level':npc['level'],'mode':mode,'rules':copy.deepcopy(RULES[mode]),'round':1,'turn':0,'total_turns':0,'distance':2,'status':'active','winner':None,'method':None,'judges':[[],[],[]],'round_summary':[],
           'player':combatant(s['name'],s['style'],effective(s,equipment),s['energy']), 'opponent':combatant(npc['name'],npc['style'],npc_attributes(npc)), 'log':['The bell rings. Every champion starts somewhere.'],'last':None}
    s['energy']-=35;s['fatigue']=min(100,s['fatigue']+25)
    return fight

def ai_action(f,rng):
    n=f['opponent'];style=n['style'];d=f['distance']
    if n['stamina']<18:return rng.choice(['block','backward','circle'])
    options={'out_boxer':['jab','jab','cross','backward','circle'], 'pressure':['forward','body','lead_hook','cross','jab'], 'counterpuncher':['slip','block','counter','counter','jab'], 'slugger':['forward','rear_hook','uppercut','cross','body'], 'boxer_puncher':['jab','cross','body','circle','lead_hook'], 'defensive':['block','slip','counter','jab','backward']}[style]
    if d==3 and style in ('pressure','slugger'):return 'forward'
    if d==1 and style in ('out_boxer','counterpuncher','defensive')and rng.random()<.45:return 'backward'
    return rng.choice(options)

def add_log(f,text):f['log']=(f['log']+[text])[-18:]
def finish(f,winner,method):f['status']='completed';f['winner']=winner;f['method']=method;add_log(f,f'{"Draw" if winner=="draw" else f[winner]["name"]+" wins"} · {method}.')

def prepare(f,who,action):
    a=f[who];a['last_action']=action
    if action=='block':a['guard']=True;a['stamina']=min(100,a['stamina']+9+(a['attrs']['endurance']-40)*.05)
    elif action=='slip':a['evade']=True;a['stamina']=min(100,a['stamina']+3)
    elif action=='circle':a['angle']=min(2,a['angle']+1);a['stamina']=min(100,a['stamina']+5)
    elif action in ('forward','backward'):f['distance']=clamp(f['distance']+(-1 if action=='forward' else 1),1,3);a['stamina']=min(100,a['stamina']+3)

def attack(f,who,action,other_action,rng):
    if action not in PUNCHES:return
    other='opponent'if who=='player'else'player';a=f[who];b=f[other];cost,base,skill,ranges=PUNCHES[action]
    if a['stamina']<max(3,cost-int(max(0,a['attrs']['endurance']-40)/25)):add_log(f,a['name']+' needs a breath.');a['stamina']=min(100,a['stamina']+5);return
    if action=='counter'and other_action not in PUNCHES:add_log(f,a['name']+' waits for a counter opening.');a['stamina']=min(100,a['stamina']+3);return
    cost=max(3,cost-int(max(0,a['attrs']['endurance']-40)/25));a['stamina']-=cost;a['thrown']+=1;attrs=a['attrs'];defense=b['attrs']
    chance=.52+(attrs[skill]-defense['slipping'])*.003+(attrs['hand_speed']-defense['reaction'])*.0015+((attrs['focus']+attrs['confidence'])/2-40)*.001+(attrs['distance']-defense['footwork'])*.0015+(attrs['ring_iq']-defense['ring_iq'])*.001
    chance+=(.05+attrs['footwork']*.0005)*a['angle'];a['angle']=0
    if f['distance']not in ranges:chance-=.27
    if b['evade']:chance-=.16+(defense['slipping']+defense['agility'])*.0005
    if b['guard']:chance-=.04
    if action=='counter':chance+=.12
    chance-=max(0,25-a['stamina'])*(.008-attrs['composure']*.00004)
    if rng.random()>clamp(chance,.10,.90):add_log(f,a['name']+' misses the '+action.replace('_',' ')+'.');return
    damage=(base+attrs['power']*.065+attrs['strength']*.025+attrs[skill]*.025)*(1-defense['durability']*.002)
    damage*=f['rules']['damage_scale']*rng.uniform(.85,1.15)
    if b['guard']:damage*=max(.32,.65-defense['blocking']*.002)
    damage=round(max(1,damage),1);b['hp']=round(max(0,b['hp']-damage),1);a['landed']+=1;a['round_damage']+=damage
    if action=='body':b['stamina']=max(0,b['stamina']-7)
    add_log(f,a['name']+' lands '+action.replace('_',' ')+f' · {damage:g}.')
    if b['hp']<=0:
        b['downs']+=1;b['round_downs']+=1
        if f['rules']['three_knockdown_tko']and b['downs']>=3:finish(f,who,'TKO');return
        recovery=clamp(.75+defense['durability']*.0015+defense['determination']*.0005-(b['downs']-1)*.20,.12,.95)
        if rng.random()>recovery:finish(f,who,'KO');return
        b['hp']=round(b['max_hp']*.32,1);b['stamina']=max(35,b['stamina']);add_log(f,b['name']+' beats the count and returns to guard.')

def judge_round(f,rng):
    p,n=f['player'],f['opponent'];round_cards=[]
    for judge in range(3):
        edge=p['round_damage']-n['round_damage']+rng.uniform(-2.5,2.5)
        if abs(edge)<1:ps,ns=10,10
        elif edge>0:ps,ns=10,9
        else:ps,ns=9,10
        ps=max(6,ps-p['round_downs']);ns=max(6,ns-n['round_downs']);f['judges'][judge].append([ps,ns]);round_cards.append([ps,ns])
    f['round_summary'].append({'round':f['round'],'damage':[round(p['round_damage'],1),round(n['round_damage'],1)],'scorecards':round_cards})
    if f['round']>=f['rules']['rounds']:
        votes=[sum(p for p,n in card)-sum(n for p,n in card)for card in f['judges']];pw=sum(v>0 for v in votes);nw=sum(v<0 for v in votes)
        finish(f,'player'if pw>=2 else'opponent'if nw>=2 else'draw','Decision');return
    f['round']+=1;f['turn']=0
    for a in [p,n]:a['round_damage']=0.;a['round_downs']=0;a['stamina']=min(100,a['stamina']+20);a['hp']=min(a['max_hp'],a['hp']+4)
    add_log(f,'Corner: recover, manage distance and keep your guard. Next round.')

def turn(f,action):
    if f['status']!='active':raise ValueError('This bout is already complete')
    if action not in ACTIONS:raise ValueError('Choose a valid boxing action')
    before={side:(f[side]['hp'],f[side]['downs'])for side in ['player','opponent']}
    seed=hashlib.sha256(f'{f["seed"]}:{f["total_turns"]}'.encode()).digest();rng=random.Random(seed);npc=ai_action(f,rng)
    for side in ['player','opponent']:f[side]['guard']=False;f[side]['evade']=False
    prepare(f,'player',action);prepare(f,'opponent',npc)
    order=['player','opponent']if rng.random()<.5+(f['player']['attrs']['reaction']-f['opponent']['attrs']['reaction'])*.003 else['opponent','player']
    for side in order:
        attack(f,side,action if side=='player'else npc,npc if side=='player'else action,rng)
        if f['status']!='active':break
    f['turn']+=1;f['total_turns']+=1;f['last']={'player':action,'opponent':npc,'hits':{side:f[side]['hp']<before[side][0]or f[side]['downs']>before[side][1]for side in ['player','opponent']}}
    if f['status']=='active'and f['turn']>=f['rules']['turns_per_round']:judge_round(f,rng)
    return f

def settle(s,f,fight_id):
    if f['status']!='completed':raise ValueError('Finish the bout first')
    result='draws'if f['winner']=='draw'else'wins'if f['winner']=='player'else'losses';s['record'][result]+=1
    if result=='wins'and f['method']in('KO','TKO'):s['record']['kos']+=1
    xp={'wins':180,'draws':110,'losses':75}[result]+min(200,f['npc_level']*10);credits={'wins':150,'draws':80,'losses':45}[result]+min(100,f['npc_level']*5);award(s,xp,credits)
    s['attributes']['confidence']=clamp(s['attributes']['confidence']+(2 if result=='wins'else 1));s['attributes']['composure']=clamp(s['attributes']['composure']+1)
    rival=s['rivals'].setdefault(f['npc_id'],{'player_wins':0,'player_losses':0,'draws':0});rival['player_wins'if result=='wins'else'player_losses'if result=='losses'else'draws']+=1
    entry={'id':fight_id,'opponent':f['opponent']['name'],'result':result[:-1]if result!='losses'else'loss','method':f['method'],'day':s['day'],'xp':xp,'credits':credits,'scorecards':f['judges'],'mode':f['mode']}
    s['history']=([entry]+s['history'])[:30];return entry

def public_fight(f):
    if not f:return None
    result=copy.deepcopy(f);result.pop('seed',None)
    result['seconds_left']=max(0,int(f['rules']['seconds']*(1-f['turn']/f['rules']['turns_per_round'])))
    return result
