export function routeNodes(from,to){return [from,{x:to.x,y:from.y},to];}
export function routePoint(from,to,fraction){
 const t=Number.isFinite(fraction)?Math.min(1,Math.max(0,fraction)):0;
 const x=Math.abs(to.x-from.x),y=Math.abs(to.y-from.y),distance=(x+y)*t;
 if(!x&&!y)return {...to};
 return distance<=x&&x?{x:from.x+(to.x-from.x)*distance/x,y:from.y}:{x:to.x,y:from.y+(to.y-from.y)*(y?(distance-x)/y:0)};
}
export function advanceRun(progress,deltaSeconds,held,duration){
 if(!held||!Number.isFinite(duration)||duration<=0)return progress;
 return Math.min(1,progress+Math.min(.1,Math.max(0,deltaSeconds))/duration);
}
