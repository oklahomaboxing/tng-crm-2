"""Fictional game content. Credits have no cash value. No official competition licensing implied."""
ATTRIBUTES={
 'physical':['power','hand_speed','footwork','endurance','strength','agility','reaction','durability'],
 'technical':['jab','cross','hook','uppercut','blocking','slipping','counterpunching','distance','ring_iq'],
 'mental':['confidence','discipline','composure','focus','determination']}
ALL_ATTRIBUTES=sum(ATTRIBUTES.values(),[])
STYLES={
 'out_boxer':{'label':'Out-boxer','description':'Range, jab and footwork. Less inside power.','bonuses':{'footwork':8,'distance':8,'jab':6,'power':-5,'strength':-3}},
 'pressure':{'label':'Pressure fighter','description':'Body work and endurance. Gives up some range control.','bonuses':{'endurance':8,'hook':7,'determination':6,'distance':-5,'slipping':-3}},
 'counterpuncher':{'label':'Counterpuncher','description':'Timing, reactions and counters. Lower raw strength.','bonuses':{'counterpunching':9,'reaction':8,'ring_iq':6,'strength':-5,'power':-3}},
 'slugger':{'label':'Slugger','description':'Power and durability. Slower feet and hands.','bonuses':{'power':10,'strength':7,'durability':6,'hand_speed':-6,'footwork':-5}},
 'boxer_puncher':{'label':'Boxer-puncher','description':'Balanced offense. Fewer specialist advantages.','bonuses':{'cross':5,'power':5,'jab':5,'hand_speed':3,'slipping':-3}},
 'defensive':{'label':'Defensive specialist','description':'Guards and slips. Less finishing power.','bonuses':{'blocking':9,'slipping':9,'composure':6,'power':-7,'hook':-3}}}
GYMS=[{'id':'tng_hq','name':'TNG Boxing HQ','focus':'Balanced fundamentals','x':46,'y':56},
 {'id':'eastline','name':'Eastline Boxing Lab','focus':'Footwork and distance','x':74,'y':35},
 {'id':'redbrick','name':'Redbrick Fight Club','focus':'Inside work and endurance','x':25,'y':75}]
TRAININGS=[
 {'id':'heavy_bag','name':'Heavy bag','cost':20,'xp':32,'attrs':['power','cross','hook'],'combo':['jab','cross','lead_hook'],'description':'Work a controlled three-punch sequence.'},
 {'id':'speed_bag','name':'Speed bag','cost':14,'xp':26,'attrs':['hand_speed','reaction'],'combo':['jab','jab','cross'],'description':'Keep a steady rhythm.'},
 {'id':'rope','name':'Jump rope','cost':16,'xp':28,'attrs':['agility','endurance','footwork'],'combo':['circle','circle','slip'],'description':'Find your virtual rhythm.'},
 {'id':'shadow','name':'Shadowboxing','cost':12,'xp':24,'attrs':['jab','distance','composure'],'combo':['jab','slip','cross'],'description':'Practice movement and control.'},
 {'id':'mitts','name':'Mitt work','cost':18,'xp':32,'attrs':['jab','cross','uppercut','focus'],'combo':['jab','slip','uppercut'],'description':'Follow the coach’s combination.'},
 {'id':'sparring','name':'Technical sparring','cost':25,'xp':40,'attrs':['ring_iq','blocking','counterpunching'],'combo':['block','counter','circle'],'description':'Fictional technique drill, not medical or training advice.'},
 {'id':'strength','name':'Strength circuit','cost':20,'xp':30,'attrs':['strength','durability'],'combo':['body','body','block'],'description':'Build game attributes, then recover.'},
 {'id':'roadwork','name':'Roadwork','cost':18,'xp':30,'attrs':['endurance','determination'],'combo':['forward','circle','backward'],'description':'A virtual conditioning route.'},
 {'id':'defense','name':'Defensive drills','cost':15,'xp':28,'attrs':['blocking','slipping','distance'],'combo':['block','slip','circle'],'description':'Guard, evade and change angle.'},
 {'id':'reaction','name':'Reaction lights','cost':14,'xp':27,'attrs':['reaction','hand_speed','agility'],'combo':['slip','jab','counter'],'description':'React to the virtual cues.'},
 {'id':'film','name':'Tactical film study','cost':8,'xp':22,'attrs':['ring_iq','focus','discipline'],'combo':['block','backward','counter'],'description':'Study an opponent’s rhythm.'}]
EQUIPMENT=[
 {'id':'starter_gloves','name':'TNG Founders Gloves','slot':'gloves','cost':0,'level':1,'color':'#e82443','bonuses':{}},
 {'id':'starter_shoes','name':'District Boots','slot':'shoes','cost':0,'level':1,'color':'#e8e8ec','bonuses':{}},
 {'id':'starter_kit','name':'Earned Not Given Kit','slot':'apparel','cost':0,'level':1,'color':'#22232c','bonuses':{}},
 {'id':'precision_gloves','name':'Precision Series Gloves','slot':'gloves','cost':220,'level':2,'color':'#f3f3ef','bonuses':{'jab':2,'cross':1}},
 {'id':'velocity_shoes','name':'Velocity Boxing Boots','slot':'shoes','cost':180,'level':2,'color':'#e82443','bonuses':{'footwork':2,'agility':1}},
 {'id':'redline_kit','name':'Redline Walkout Kit','slot':'apparel','cost':120,'level':1,'color':'#c71d3b','bonuses':{}},
 {'id':'legacy_gloves','name':'Legacy Gold Gloves','slot':'gloves','cost':650,'level':6,'color':'#d5b15e','bonuses':{'power':2,'blocking':1}}]
OPPONENTS=[{'id':f'npc_{i+1}','name':name,'nickname':nick,'style':style,'level':level,'wins':wins,'losses':losses,'personality':persona}for i,(name,nick,style,level,wins,losses,persona)in enumerate([
 ('Miles Mercer','Northside','out_boxer',1,0,1,'Patient jabber'),('Jalen Vale','Redline','pressure',2,1,1,'Relentless body worker'),('Luca Voss','Clockwork','counterpuncher',3,2,1,'Waits for mistakes'),('Owen Slate','Iron','slugger',4,3,2,'Heavy hands, measured feet'),('Dante Rowe','Switchback','defensive',5,4,1,'Protects every point'),('Eli Navarro','Blueprint','boxer_puncher',7,6,2,'Balanced and adaptable'),('Rafael Knox','Skyline','out_boxer',11,9,2,'District prospect'),('Kieran Moss','The Closer','pressure',21,16,3,'National circuit regular'),('Leon Arden','Signal','counterpuncher',31,24,4,'Reads patterns'),('Silas Reed','Summit','boxer_puncher',41,32,3,'Elite amateur'),('Theo Marlow','Night Shift','slugger',51,4,0,'Fictional pro prospect'),('Andre Sol','Crownline','defensive',71,20,1,'Fictional world champion')])]
MISSIONS=[
 {'id':'first_drill','name':'First day in the gym','description':'Complete your first virtual training session.','metric':'training','target':1,'xp':40,'credits':40},
 {'id':'three_drills','name':'Build the habit','description':'Complete three virtual training sessions.','metric':'training','target':3,'xp':60,'credits':60},
 {'id':'debut','name':'Answer the bell','description':'Finish your first fictional bout.','metric':'bouts','target':1,'xp':70,'credits':80},
 {'id':'first_win','name':'Earned, not given','description':'Win a fictional bout.','metric':'wins','target':1,'xp':100,'credits':100},
 {'id':'prospect','name':'District prospect','description':'Reach level 3.','metric':'level','target':3,'xp':70,'credits':80},
 {'id':'kit','name':'Find your colors','description':'Own four equipment items.','metric':'inventory','target':4,'xp':50,'credits':50}]
CAREER_BANDS=[(10,'Rookie'),(20,'Prospect'),(30,'Amateur Contender'),(40,'National Contender'),(50,'Elite Amateur'),(60,'Professional Prospect'),(70,'Professional Contender'),(80,'World Champion'),(100,'Boxing Legend')]
WEIGHTS=['Flyweight','Bantamweight','Featherweight','Lightweight','Welterweight','Middleweight','Light heavyweight','Heavyweight','Super heavyweight']
APPEARANCE={'skin':['#efd1b2','#d7a77d','#aa7455','#714a36','#422f26'],'hair':['crop','curls','shaved'],'kits':['#c91e3b','#22232c','#f1f0e8','#315d91','#5d477b']}
DEFAULT_WORLD={'balance':{'training_xp_multiplier':1.0},'equipment':EQUIPMENT,'missions':MISSIONS,'opponents':OPPONENTS,'season':'District Origins'}
