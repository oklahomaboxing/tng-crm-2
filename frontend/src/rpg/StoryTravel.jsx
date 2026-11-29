import React,{useEffect,useRef,useState}from'react';
import CityMap from'./CityMap';
import{routeNodes,routePoint,advanceRun}from'./storyTravel.mjs';

export default function StoryTravel({hero,config,busy,blocked,onTravel,onEnter,onVisit}){
 const story=hero.story||{location:'outside_tng',active:null};
 const trip=story.active,tripKey=trip?`${trip.started_at}:${trip.destination}`:'';
 const[target,setTarget]=useState(trip?.destination||'tng_hq'),[progress,setProgress]=useState(0),[held,setHeld]=useState(false),[retry,setRetry]=useState(false);
 const input=useRef({keyboard:false,pointer:false}),progressRef=useRef(0),submitted=useRef(false),mounted=useRef(true);
 const points=config.points,source=points[trip?.source||story.location]||points.outside_tng,destination=points[trip?.destination||target];
 const atGym=!trip&&story.location===target;
 const expired=trip&&Date.now()/1000-trip.started_at>config.max_trip_age_seconds;
 const marker=trip?routePoint(source,destination,progress):source;
 const line=routeNodes(source,destination).map(p=>`${p.x},${p.y}`).join(' ');
 function release(){input.current={keyboard:false,pointer:false};setHeld(false);}
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 useEffect(()=>{setProgress(0);progressRef.current=0;submitted.current=false;setRetry(false);release();if(trip)setTarget(trip.destination);},[tripKey]);
 useEffect(()=>{
  if(!trip||blocked||expired)return;
  let frame,last;
  const clear=()=>release();
  function key(e){if(/INPUT|TEXTAREA|SELECT/.test(e.target?.tagName)||!['r','R','ArrowUp'].includes(e.key))return;e.preventDefault();input.current.keyboard=e.type==='keydown';setHeld(input.current.keyboard||input.current.pointer);}
  function visibility(){if(document.hidden)clear();}
  function tick(now){
   const dt=last===undefined?0:(now-last)/1000;last=now;
   progressRef.current=advanceRun(progressRef.current,dt,!document.hidden&&(input.current.keyboard||input.current.pointer),trip.seconds);
   setProgress(progressRef.current);frame=requestAnimationFrame(tick);
  }
  frame=requestAnimationFrame(tick);window.addEventListener('keydown',key);window.addEventListener('keyup',key);window.addEventListener('blur',clear);document.addEventListener('visibilitychange',visibility);
  return()=>{cancelAnimationFrame(frame);window.removeEventListener('keydown',key);window.removeEventListener('keyup',key);window.removeEventListener('blur',clear);document.removeEventListener('visibilitychange',visibility);input.current={keyboard:false,pointer:false};};
 },[tripKey,blocked,expired]);
 async function finish(){submitted.current=true;setRetry(false);release();const next=await onTravel('travel_arrive',trip.destination);if(!next&&mounted.current)setRetry(true);}
 useEffect(()=>{if(trip&&progress>=1&&!busy&&!blocked&&!expired&&!submitted.current)finish();},[progress,busy,blocked,expired,tripKey]);
 function choose(p){if(p.id==='gym'){if(!trip&&!busy)setTarget(p.gymId||'tng_hq');}else if(!trip)onVisit(p);}
 const gymEntries=Object.entries(points).filter(([id])=>id!=='outside_tng');
 return <section className="rpg-story"><div className="rpg-section-heading"><div><span className="rpg-kicker">STORY MODE / OKLAHOMA CITY</span><h2>{story.location==='outside_tng'?'YOUR STORY STARTS OUTSIDE TNG.':'THE NEXT CHAPTER IS A SHORT RUN AWAY.'}</h2><p>{hero.name}, your next session is waiting. Follow the route for travel XP or enter the gym immediately.</p></div><span className="rpg-story-location">{points[story.location]?.name||'Outside TNG Boxing'}</span></div>
 <div className="rpg-story-console"><div><label htmlFor="rpg-story-gym">Gym destination</label><select id="rpg-story-gym" value={target} disabled={!!trip||busy||blocked} onChange={e=>setTarget(e.target.value)}>{gymEntries.map(([id,p])=><option value={id} key={id}>{p.name}</option>)}</select><small>{config.reward_limit}. Skipping earns no XP.</small></div><div className="rpg-story-actions">{trip?<><span role="status">{expired?'Run expired—restart or skip.':`${Math.round(progress*100)}% · ${held?'RUNNING':'PAUSED'}`}</span>{!expired&&progress<1&&<button className="rpg-primary rpg-run-hold" disabled={busy||blocked} onPointerDown={e=>{e.preventDefault();e.currentTarget.setPointerCapture(e.pointerId);input.current.pointer=true;setHeld(true);}} onPointerUp={e=>{input.current.pointer=false;setHeld(input.current.keyboard);}} onPointerCancel={release} onLostPointerCapture={()=>{input.current.pointer=false;setHeld(input.current.keyboard);}}>HOLD TO RUN · R / ↑</button>}{retry&&<button className="rpg-primary" disabled={busy||blocked} onClick={finish}>Retry arrival & save XP</button>}{expired&&<button disabled={busy||blocked} onClick={()=>onTravel('travel_start',target)}>Restart run</button>}</>:atGym?<button className="rpg-primary" disabled={busy||blocked} onClick={onEnter}>Enter gym</button>:<button className="rpg-primary" disabled={busy||blocked} onClick={()=>onTravel('travel_start',target)}>Run to gym · up to {config.run_xp} XP</button>}{!atGym&&<button disabled={busy||blocked} onClick={()=>onTravel('travel_skip',trip?.destination||target)}>Skip to gym · no XP</button>}</div></div>
 {trip&&!expired&&<div className="rpg-story-progress" role="progressbar" aria-label="Gym run progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress*100)}><span style={{width:`${progress*100}%`}}/></div>}
 <CityMap level={hero.level} onVisit={choose} overlay={<g className="rpg-story-route"><polyline points={line} fill="none" stroke="#f8c44f" strokeWidth="4" strokeDasharray="7 6"/><circle cx={marker.x} cy={marker.y} r="12" fill="#fff" stroke="#e32745" strokeWidth="4"/><text x={marker.x} y={marker.y-23} fill="#fff" textAnchor="middle" fontSize="12" fontWeight="800">YOU</text></g>}/>
 <p className="rpg-fine">Fictionalized Oklahoma City map, not real-world navigation. Running here means moving your game marker. Routes and XP save to your separate RPG career. Interrupted runs restart their on-screen distance when reopened; no reward is lost or duplicated. Free-roaming 3D streets and David’s Unity scene are separate work.</p>
 </section>;
}
