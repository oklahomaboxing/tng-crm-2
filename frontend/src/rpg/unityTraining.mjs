export const TRAINING_CHANNEL='tng-unity-training-v1';
// The practice binary is hosted on the API origin, isolated from TNGOS local storage.
export function trainingUrl(manifest,apiBase){
 try{
  if(!manifest?.available||manifest.mode!=='standalone_training'||manifest.career_sync!==false)return null;
  if(!/^[a-f0-9]{12}$/.test(manifest.build_id)||manifest.path!==`/rpg-training/${manifest.build_id}/index.html`)return null;
  const api=new URL(apiBase),url=new URL(manifest.path,api);
  if(!['https:','http:'].includes(api.protocol)||api.username||api.password)return null;
  return url.href;
 }catch{return null;}
}
export function trainingMessage(event,frame,origin){return !!frame&&event.source===frame&&event.origin===origin&&event.data?.channel===TRAINING_CHANNEL&&['ready','progress','error'].includes(event.data?.type);}
