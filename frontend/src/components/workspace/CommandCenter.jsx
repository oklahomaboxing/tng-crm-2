import React,{useEffect,useRef,useState} from 'react';
import {Alert,Box,Button,Card,CardContent,Checkbox,Chip,FormControlLabel,Stack,TextField,Typography} from '@mui/material';
import PeopleAltRoundedIcon from '@mui/icons-material/PeopleAltRounded';
import SportsMmaRoundedIcon from '@mui/icons-material/SportsMmaRounded';
import EventRoundedIcon from '@mui/icons-material/EventRounded';
import ConfirmationNumberRoundedIcon from '@mui/icons-material/ConfirmationNumberRounded';
import MicRoundedIcon from '@mui/icons-material/MicRounded';
import {API,authHeaders} from '../../services/api';
export default function CommandCenter({onNavigate}){
 const[facts,setFacts]=useState(null),[error,setError]=useState(''),[question,setQuestion]=useState(''),[answer,setAnswer]=useState(''),[busy,setBusy]=useState(false),[listening,setListening]=useState(false),[speaking,setSpeaking]=useState(false),[speak,setSpeak]=useState(false);
 const speechEnabled=useRef(false);
 const previousTopic=useRef(null);
 const recognition=useRef(null),alive=useRef(true),pending=useRef(false);
 async function refresh(){try{const r=await fetch(`${API}/api/assistant/snapshot`,{headers:authHeaders(),cache:'no-store'});const d=await r.json();if(!r.ok)throw Error('Live command briefing could not be refreshed.');if(alive.current){setFacts(d);setError('')}}catch(e){if(alive.current)setError(e.message)}}
 useEffect(()=>{alive.current=true;refresh();const timer=setInterval(()=>{if(!document.hidden)refresh()},30000);function stop(){if(document.hidden){recognition.current?.abort();window.speechSynthesis?.cancel();setListening(false);setSpeaking(false)}}document.addEventListener('visibilitychange',stop);return()=>{alive.current=false;clearInterval(timer);recognition.current?.abort();window.speechSynthesis?.cancel();document.removeEventListener('visibilitychange',stop)}},[]);
 async function ask(text){if(!text.trim()||pending.current)return;pending.current=true;setBusy(true);setError('');try{const options = {
   method:'POST', headers:{...authHeaders(),'Content-Type':'application/json'},
   body:JSON.stringify({question:text, concise:true, previous_topic:previousTopic.current})
 };
 let r=await fetch(`${API}/api/tng-ai/v1/ask`,options);
 // Allow either component to deploy first.
 if(r.status===404) r=await fetch(`${API}/api/assistant/briefing`,options);
 const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Could not read the command briefing.');if(!alive.current)return;previousTopic.current=d.topic || null;
 setAnswer(d.answer);
 if (['Members','Promoter','TNG BOXING EVENTS'].includes(d.navigate)) {
   onNavigate(d.navigate);
   return;
 }
 if(d.facts) setFacts(d.facts);
 if(speechEnabled.current&&!document.hidden&&window.speechSynthesis){window.speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(d.answer);u.lang='en-GB';
 const voice=window.speechSynthesis.getVoices().find(v=>v.localService && /^en[-_]GB/i.test(v.lang));
 if(voice) u.voice=voice;
 u.rate=0.97;
 u.onstart=()=>alive.current&&setSpeaking(true);u.onend=u.onerror=()=>alive.current&&setSpeaking(false);window.speechSynthesis.speak(u)}}catch(e){if(alive.current)setError(e.message)}finally{pending.current=false;if(alive.current)setBusy(false)}}
 function listen(){const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;if(!Speech)return;if(listening){recognition.current?.stop();return}window.speechSynthesis?.cancel();const r=new Speech();recognition.current=r;r.lang='en-US';r.continuous=false;r.interimResults=false;r.onstart=()=>alive.current&&setListening(true);r.onend=()=>alive.current&&setListening(false);r.onerror=()=>{if(alive.current){setListening(false);setError('Microphone input is unavailable. You can type your question.')}};r.onresult=e=>{const text=e.results[0][0].transcript;if(alive.current){setQuestion(text);ask(text)}};try{r.start()}catch{setError('Could not start microphone input. Type your question instead.')}}
 const fighters=new Set((facts?.card?.bouts||[]).flatMap(b=>[b.red,b.blue]).filter(n=>n&&n!=='TBD'));
 const tiles=[{title:'Active members',value:facts?.members?.active,page:'Members',icon:<PeopleAltRoundedIcon/>},{title:'Fighters on card',value:facts?fighters.size:null,page:'Promoter',icon:<SportsMmaRoundedIcon/>},{title:'Saved events',value:facts?.events?.length,page:'TNG BOXING EVENTS',icon:<EventRoundedIcon/>},{title:'Paid tickets',value:facts?.tickets?.paid_quantity,page:'TNG BOXING EVENTS',icon:<ConfirmationNumberRoundedIcon/>}];
 const speechSupported=!!(window.SpeechRecognition||window.webkitSpeechRecognition);
 return <Card className="tng-command-center" sx={{mb:3}}><CardContent><Stack spacing={2}><Box sx={{display:'flex',justifyContent:'space-between',gap:2,flexWrap:'wrap'}}><Box><Typography sx={{letterSpacing:3,fontSize:12,color:'primary.main',fontWeight:850}}>TNG // COMMAND MODE</Typography><Typography variant="h4">Operational overview</Typography></Box><Chip label={facts?'Updated '+new Date(facts.generated_at).toLocaleTimeString('en-US',{timeZone:'America/Chicago',hour:'numeric',minute:'2-digit'})+' CT':'Connecting to TNGOS reports'} variant="outlined"/></Box>{error&&<Alert severity="warning">{error}</Alert>}<Box sx={{display:'grid',gridTemplateColumns:{xs:'repeat(2,minmax(0,1fr))',lg:'repeat(4,minmax(0,1fr))'},gap:2}}>{tiles.map(t=><Button key={t.title} className="tng-holo-tile" onClick={()=>onNavigate(t.page,t.page==='TNG BOXING EVENTS'&&facts?.event?{eventId:facts.event.id}:{})} sx={{display:'flex',flexDirection:'column',alignItems:'flex-start',p:2,textAlign:'left',minWidth:0,color:'text.primary'}}><Box sx={{position:'relative',mb:1,color:'primary.main'}}><svg className="tng-holo-ring" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="29"/><path d="M4 32H20M44 32H60M32 4V20M32 44V60"/></svg><Box sx={{position:'relative',p:1}}>{t.icon}</Box></Box><Typography sx={{fontSize:30,fontWeight:850}}>{t.value==null?'—':t.value}</Typography><Typography sx={{fontSize:14}}>{t.title}</Typography></Button>)}</Box>
 <Typography color="text.secondary">{facts?.event?`${facts.event.name} · ${facts.event.date}`:'Live briefing from saved TNGOS reports.'}</Typography>
 <Box sx={{display:'flex',alignItems:'center',gap:2,flexWrap:'wrap'}}><Box className={`tng-voice-orb ${listening||speaking?'is-active':''}`} aria-hidden="true"/><Box><Typography fontWeight={850}>TNG AI · At your service</Typography><Typography role="status" color="text.secondary">{listening?'Listening…':speaking?'Speaking…':busy?'Reading live reports…':'Ready · Try “Brief me” or “Open events”'}</Typography></Box></Box>
 <Box component="form" onSubmit={e=>{e.preventDefault();ask(question)}} sx={{display:'flex',gap:1,flexWrap:'wrap'}}><TextField label="Ask about members, tickets, fight card or updates" value={question} disabled={busy} onChange={e=>setQuestion(e.target.value)} sx={{flex:'1 1 260px'}}/><Button type="submit" variant="contained" disabled={busy||!question.trim()}>Ask TNG</Button><Button startIcon={<MicRoundedIcon/>} disabled={!speechSupported||busy} onClick={listen}>{listening?'Stop microphone':'Press to talk'}</Button></Box>
 <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>{['Brief me','What needs my attention?','Details','How many active members?','How many tickets sold?','How is the fight card coming?'].map(q=><Button key={q} variant="outlined" disabled={busy} onClick={()=>{setQuestion(q);ask(q)}}>{q}</Button>)}</Stack>
 <FormControlLabel control={<Checkbox checked={speak} onChange={e=>{speechEnabled.current=e.target.checked;setSpeak(e.target.checked);if(!e.target.checked)window.speechSynthesis?.cancel()}}/>} label="Read answers aloud"/>{speaking&&<Button onClick={()=>{window.speechSynthesis.cancel();setSpeaking(false)}}>Stop speaking</Button>}
 {answer&&<Alert severity="info"><Typography sx={{whiteSpace:'pre-wrap'}}>{answer}</Typography></Alert>}
 <Typography variant="caption" color="text.secondary">Read-only reports and navigation. Say “Open members”, “Open events” or “Open fight card”. Microphone access starts only when you press to talk. Voice support depends on your browser. Report emails and record changes use their own controls.</Typography>
 </Stack></CardContent></Card>
}
