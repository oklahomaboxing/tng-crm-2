const API=(import.meta.env.VITE_API_URL||'http://127.0.0.1:8000').replace(/\/$/,'');
export const RPG_API_BASE=API+'/api/rpg';
export const TOKEN_KEY='tng_rpg_session_v1';
export async function rpgRequest(path,{method='GET',body,token=sessionStorage.getItem(TOKEN_KEY),admin=false}={}){
 const response=await fetch(API+(admin?'/api/rpg-admin':'/api/rpg')+path,{method,cache:'no-store',headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{})});
 const data=await response.json().catch(()=>({}));if(!response.ok){const message=typeof data.detail==='string'?data.detail:Array.isArray(data.detail)?data.detail.map(x=>x.msg).join('; '):'The game could not complete that request.';const e=new Error(message);e.status=response.status;throw e;}return data;
}
const labels={power:'Punching power',reaction:'Reaction time',distance:'Distance management',ring_iq:'Ring intelligence'};
export const title=value=>labels[value]||String(value||'').replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase());
