import React,{useEffect,useRef,useState}from'react';
import{trainingMessage}from'./unityTraining.mjs';
export default function UnityTraining({url,onExit}){
 const frame=useRef(null),[status,setStatus]=useState('loading'),[progress,setProgress]=useState(0),[attempt,setAttempt]=useState(0),[slow,setSlow]=useState(false);
 const origin=new URL(url).origin;
 useEffect(()=>{
  setStatus('loading');setProgress(0);setSlow(false);
  const timeout=setTimeout(()=>setSlow(true),60000);
  function receive(event){
   if(!trainingMessage(event,frame.current?.contentWindow,origin))return;
   if(event.data.type==='ready'){setStatus('ready');setProgress(1);clearTimeout(timeout);}
   if(event.data.type==='progress'&&typeof event.data.value==='number')setProgress(Math.max(0,Math.min(1,event.data.value)));
   if(event.data.type==='error'){setStatus('error');clearTimeout(timeout);}
  }
  window.addEventListener('message',receive);return()=>{clearTimeout(timeout);window.removeEventListener('message',receive);};
 },[url,origin,attempt]);
 return <section className="rpg-training-player"><div className="rpg-section-heading"><div><span className="rpg-kicker">UNITY / PRACTICE MODE</span><h2>TRAIN WITH DAVID.</h2><p>Your imported fighter, punches, combinations, movement and guard in the browser.</p></div><button onClick={onExit}>Return to career drills</button></div>
 <div className="rpg-unity-practice-note">Practice mode: career XP, opponent damage and fight results are not linked to this Unity build yet.</div>
 {status!=='ready'&&<div role={status==='error'?'alert':'status'} className="rpg-training-loading">{status==='error'?'The 3D gym could not load. Try reloading the player.':`Loading David’s gym… ${Math.round(progress*100)}%`}{(status==='error'||slow)&&<button onClick={()=>setAttempt(n=>n+1)}>Reload player</button>}{slow&&status!=='error'&&<small>The first download can take longer on a slow connection.</small>}</div>}
 <iframe key={url+attempt} ref={frame} src={url} title="TNG 3D boxing practice with David" allow="fullscreen" allowFullScreen sandbox="allow-scripts allow-same-origin allow-pointer-lock" referrerPolicy="strict-origin-when-cross-origin" className="rpg-training-frame"/>
 <div className="rpg-training-help"><p>Click or tap inside the player to focus its controls. Use its fullscreen icon for a larger view. Leaving this page closes the player.</p><button onClick={()=>{frame.current?.requestFullscreen?.().catch(()=>{});}}>Fullscreen</button></div>
 </section>;
}
