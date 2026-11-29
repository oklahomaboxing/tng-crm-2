import test from'node:test';import assert from'node:assert/strict';
import{trainingUrl,trainingMessage,TRAINING_CHANNEL}from'../src/rpg/unityTraining.mjs';
const manifest={available:true,mode:'standalone_training',career_sync:false,build_id:'c7c6990335e0',path:'/rpg-training/c7c6990335e0/index.html'};
test('standalone player resolves only the reviewed build path on the API origin',()=>{
 assert.equal(trainingUrl(manifest,'https://api.test/api/rpg'),'https://api.test'+manifest.path);
 for(const patch of[{available:false},{mode:'account_linked'},{career_sync:true},{build_id:'../foo'},{path:'https://evil.test/index.html'},{path:manifest.path+'?token=secret'}])assert.equal(trainingUrl({...manifest,...patch},'https://api.test/api/rpg'),null);
 assert.equal(trainingUrl(manifest,'javascript:alert(1)'),null);
 assert.equal(trainingUrl(manifest,'https://user:secret@api.test/api/rpg'),null);
});
test('player messages check exact frame and API origin without accepting career/account commands',()=>{
 const frame={},origin='https://api.test',e={source:frame,origin,data:{channel:TRAINING_CHANNEL,type:'ready'}};
 assert.equal(trainingMessage(e,frame,origin),true);
 assert.equal(trainingMessage({...e,source:{}},frame,origin),false);
 assert.equal(trainingMessage({...e,origin:'https://evil.test'},frame,origin),false);
 assert.equal(trainingMessage({...e,data:{channel:TRAINING_CHANNEL,type:'context'}},frame,origin),false);
 assert.equal(trainingMessage(e,null,origin),false);
});
