import test from'node:test';
import assert from'node:assert/strict';
import{routePoint,routeNodes,advanceRun}from'../src/rpg/storyTravel.mjs';
test('route marker follows both street legs and reaches the gym without overshoot',()=>{
 const a={x:10,y:20},b={x:30,y:50};
 assert.deepEqual(routeNodes(a,b),[a,{x:30,y:20},b]);
 assert.deepEqual(routePoint(a,b,0),a);assert.deepEqual(routePoint(a,b,.4),{x:30,y:20});assert.deepEqual(routePoint(a,b,1),b);
 assert.deepEqual(routePoint(a,b,2),b);assert.deepEqual(routePoint(a,b,-1),a);
 assert.deepEqual(routePoint(b,a,1),a);assert.deepEqual(routePoint(a,a,.5),a);
 assert.deepEqual(routePoint({x:0,y:0},{x:0,y:100},.5),{x:0,y:50});
});
test('run progress stops on release and cannot jump forward after a background frame',()=>{
 assert.equal(advanceRun(.2,1,false,8),.2);
 assert.equal(advanceRun(.2,10,true,8),.21250000000000002);
 assert.equal(advanceRun(.999,.1,true,8),1);
 assert.equal(advanceRun(.2,.1,true,0),.2);
});
