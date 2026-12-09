import React,{useEffect,useState} from 'react';
import {Box,Button,Container,Typography} from '@mui/material';
import ConfirmationNumberRoundedIcon from '@mui/icons-material/ConfirmationNumberRounded';
const API=(import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/,'');
function timeLabel(value){const match=/^(\d{1,2}):(\d{2})$/.exec(value);if(!match)return value;const h=Number(match[1]);return `${h%12||12}:${match[2]} ${h<12?'AM':'PM'} CT`;}
export default function MemberFightReminder({token}){
 const [events,setEvents]=useState([]);
 useEffect(()=>{
  let alive=true,controller;
  setEvents([]);
  async function refresh(){
   if(!token)return;
   controller?.abort();controller=new AbortController();const signal=controller.signal;
   try{const r=await fetch(`${API}/api/member/me/fight-reminders`,{headers:{Authorization:`Bearer ${token}`},cache:'no-store',signal});if(!r.ok)throw Error('Fight reminder unavailable');const data=await r.json();if(alive&&!signal.aborted)setEvents(Array.isArray(data.events)?data.events:[]);}
   catch(e){if(alive&&e.name!=='AbortError')setEvents([]);}
  }
  const onVisible=()=>{if(document.visibilityState!=='hidden')refresh();};
  refresh();window.addEventListener('focus',refresh);document.addEventListener('visibilitychange',onVisible);
  const timer=setInterval(onVisible,60000);
  return()=>{alive=false;controller?.abort();clearInterval(timer);window.removeEventListener('focus',refresh);document.removeEventListener('visibilitychange',onVisible);};
 },[token]);
 if(!events.length)return null;
 return <Box component="section" aria-label="Upcoming fights" sx={{color:'white',background:'linear-gradient(115deg,#8e1026,#21151b 70%,#111116)',borderBottom:'3px solid #e42845',py:{xs:2,md:2.5}}}>
 <Container maxWidth="lg"><Box sx={{display:'grid',gap:2}}>{events.map((fight,index)=><Box key={fight.id} sx={{display:'flex',flexDirection:{xs:'column',sm:'row'},alignItems:{xs:'stretch',sm:'center'},justifyContent:'space-between',gap:2,...(index?{borderTop:'1px solid rgba(255,255,255,.2)',pt:2}:{})}}>
 <Box sx={{minWidth:0}}><Typography variant="overline" sx={{fontWeight:900,letterSpacing:2,color:'#ffb9c5'}}>FIGHT REMINDER · {fight.days_until===0?'TODAY':fight.days_until===1?'TOMORROW':`IN ${fight.days_until} DAYS`}</Typography><Typography component="h2" variant={index?'h6':'h5'} fontWeight={900} sx={{overflowWrap:'anywhere'}}>{fight.title}</Typography><Typography sx={{mt:.5,fontWeight:700}}>{fight.date_label}</Typography><Typography variant="body2" sx={{opacity:.9}}>{[fight.venue,fight.doors_time&&`Doors ${timeLabel(fight.doors_time)}`,fight.first_bout_time&&`First bout ${timeLabel(fight.first_bout_time)}`].filter(Boolean).join(' · ')}</Typography></Box>
 {fight.tickets_available&&fight.ticket_url?<Button variant="contained" color="error" component="a" href={fight.ticket_url} startIcon={<ConfirmationNumberRoundedIcon/>} aria-label={`Buy tickets for ${fight.title}`} sx={{flexShrink:0,fontWeight:900,py:1.4,px:3}}>Buy tickets</Button>:<Typography sx={{fontWeight:700,color:'#ffc8d1'}}>{fight.ticket_message || 'Tickets coming soon'}</Typography>}
 </Box>)}</Box></Container></Box>;
}
