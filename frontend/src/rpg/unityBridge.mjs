export const UNITY_CHANNEL='tng-rpg-unity-v1';
export function unityClientUrl(value,origin){try{if(!value)return null;const u=new URL(value,origin);return u.origin===origin&&!u.username&&!u.password&&!u.search&&!u.hash&&u.pathname.startsWith('/rpg-unity/')&&u.pathname.endsWith('/index.html')?u.href:null;}catch{return null;}}
export function isUnityMessage(event,frame,origin){return !!frame&&event.source===frame&&event.origin===origin&&event.data?.channel===UNITY_CHANNEL&&['ready','state_changed'].includes(event.data?.type);}
export function unityContext(token,apiBase){if(typeof token!=='string'||!token.startsWith('rpg_'))throw Error('Only RPG session tokens may be sent to Unity');return{channel:UNITY_CHANNEL,type:'context',token,apiBase};}
